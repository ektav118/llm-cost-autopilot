import asyncio
import hashlib
import hmac
import json
import logging
import os
import random
import time
from contextlib import asynccontextmanager
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import storage
from .classifier import classify, fit
from .config import Tier, load_policy, mode
from .providers import send_request

logger = logging.getLogger("uvicorn.error")


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=32_000)


class Completion(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=40)
    max_tokens: int | None = Field(default=None, ge=1, le=2048)
    task: Literal["general", "classification", "extraction", "summarization"] = "general"
    expected_fields: list[str] = Field(default_factory=list, max_length=30)


@asynccontextmanager
async def lifespan(app):
    load_policy()
    storage.init()
    app.state.revision = None
    yield


app = FastAPI(title="LLM Cost Autopilot", lifespan=lifespan)
fit_lock = asyncio.Lock()


async def classifier():
    snapshot = storage.get_setting(f"training:{mode()}", {"revision": 0, "feedback": []})
    if app.state.revision != snapshot["revision"]:
        async with fit_lock:
            if app.state.revision != snapshot["revision"]:
                app.state.classifier, app.state.metrics = await asyncio.to_thread(fit, snapshot["feedback"])
                app.state.revision = snapshot["revision"]
    return app.state.classifier


def policy():
    configured = load_policy()
    override = storage.get_setting("routing")
    if override:
        configured = type(configured).model_validate({**configured.model_dump(), "routing": override})
    return configured


@app.get("/health")
def health():
    return {"status": "ok", "mode": mode()}


@app.get("/v1/models")
def models():
    current = policy()
    return {"models": current.model_dump()["models"], "routing": current.routing,
            "reference": current.reference, "pricing": "Configured estimates per million tokens"}


@app.put("/v1/routing-config")
def routing_config(routing: dict[Tier, str], x_admin_key: str = Header(default="")):
    key = os.getenv("AUTOPILOT_ADMIN_KEY")
    if not key or not hmac.compare_digest(key.encode(), x_admin_key.encode()):
        raise HTTPException(403, "Valid admin key required")
    current = load_policy()
    try:
        type(current).model_validate({**current.model_dump(), "routing": routing})
    except ValueError as exc:
        raise HTTPException(422, "Provide all three tiers with matching model quality") from exc
    storage.set_setting("routing", routing)
    return {"routing": routing}


@app.get("/v1/stats")
async def stats():
    await classifier()
    return {**storage.stats(mode()), "classifier": app.state.metrics}


@app.get("/v1/requests/{request_id}")
def request_status(request_id: str):
    with storage.db() as conn:
        row = conn.execute("""
            SELECT status, score, threshold, reason, corrected, verification_cost
            FROM requests WHERE id=? AND mode=?
        """, (request_id, mode())).fetchone()
    if row is None:
        raise HTTPException(404, "Request not found")
    result = dict(row)
    if result["corrected"]:
        result["corrected"] = json.loads(result["corrected"])
    return result


@app.post("/v1/completions")
@app.post("/v1/chat/completions")
async def complete(request: Completion):
    if not any(message.role == "user" for message in request.messages):
        raise HTTPException(422, "At least one user message is required")
    if sum(len(message.content) for message in request.messages) > 64_000:
        raise HTTPException(422, "Combined messages exceed 64000 characters")
    messages = [message.model_dump() for message in request.messages]
    current = policy()
    predicted, confidence = classify(await classifier(), messages)
    tier = predicted if confidence >= current.confidence_floor else "complex"
    alias = current.routing[tier]
    model = current.models[alias]
    request_id = uuid4().hex
    max_tokens = request.max_tokens or current.output_limits.get(tier, 256)
    try:
        result = await send_request(messages, model, max_tokens)
    except Exception as exc:
        logger.warning(json.dumps({"event": "provider_error", "model": alias, "type": type(exc).__name__}))
        raise HTTPException(502, "Model provider failed. Check access, model availability, and quota.") from exc
    sampled = random.random() < current.verification_rate
    job = {"request": {**request.model_dump(), "max_tokens": max_tokens},
           "policy": current.model_dump()} if sampled else None
    baseline = current.models[current.reference].cost(result.input_tokens, result.output_tokens)
    prompt_hash = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
    initial = result.as_dict()
    if not sampled:
        initial.pop("text")
    with storage.db() as conn:
        conn.execute("""
            INSERT INTO requests(id, created, mode, prompt_hash, tier, model, initial, job, status, baseline)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (request_id, time.time(), mode(), prompt_hash, tier, alias, json.dumps(initial),
              json.dumps(job) if sampled else None, "queued" if sampled else "skipped", baseline))
    logger.info(json.dumps({"event": "routed", "id": request_id, "tier": tier, "model": alias,
                            "cost": result.estimated_cost_usd, "latency_ms": result.latency_ms}))
    return {
        "id": request_id, "object": "chat.completion", "created": int(time.time()), "model": model.model_id,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": result.text}}],
        "usage": {"prompt_tokens": result.input_tokens, "completion_tokens": result.output_tokens,
                  "total_tokens": result.input_tokens + result.output_tokens},
        "routing": {"tier": tier, "predicted_tier": predicted, "confidence": confidence, "alias": alias,
                    "reason": "low_classifier_confidence" if tier != predicted else "configured_tier_mapping",
                    "verification": "queued" if sampled else "skipped",
                    "estimated_cost_usd": result.estimated_cost_usd, "latency_ms": result.latency_ms,
                    "estimated_tokens": result.estimated_tokens, "max_tokens": max_tokens, "mode": mode()},
    }
