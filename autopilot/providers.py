import json
import os
import re
import time
from dataclasses import asdict, dataclass

import httpx
from huggingface_hub import AsyncInferenceClient

from .config import ModelConfig, mode


@dataclass(frozen=True)
class Response:
    text: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    estimated_cost_usd: float
    model_id: str
    estimated_tokens: bool

    def as_dict(self):
        return asdict(self)


def estimate(text: str) -> int:
    return max(1, (len(text.encode()) + 3) // 4)


async def send_request(messages: list[dict], model: ModelConfig, max_tokens: int = 256) -> Response:
    started = time.perf_counter()
    prompt = "\n".join(message["content"] for message in messages)
    input_tokens = output_tokens = None
    if mode() == "demo":
        if messages[0]["role"] == "system" and messages[0]["content"].startswith("Grade the candidate"):
            text = json.dumps({"score": 5, "reason": "Demo fixture"})
        else:
            match = re.search(r'Return exactly the label "([^"]+)"', prompt)
            text = match.group(1) if match else f"Demo answer for: {prompt[:80]}"
    elif model.provider == "hf":
        async with AsyncInferenceClient(provider="auto", timeout=45) as client:
            response = await client.chat_completion(
                messages, model=model.model_id, max_tokens=max_tokens, temperature=0.1
            )
        text = response.choices[0].message.content
        if response.usage:
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens
    else:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(f"{os.getenv('OLLAMA_URL', 'http://localhost:11434')}/api/chat", json={
                "model": model.model_id, "messages": messages, "stream": False,
                "options": {"num_predict": max_tokens, "temperature": 0.1},
            })
            response.raise_for_status()
        result = response.json()
        text = result["message"]["content"]
        input_tokens, output_tokens = result.get("prompt_eval_count"), result.get("eval_count")
    if not text or not text.strip():
        raise ValueError("Provider returned empty completion")
    estimated = input_tokens is None or output_tokens is None
    input_tokens = estimate(prompt) if input_tokens is None else input_tokens
    output_tokens = estimate(text) if output_tokens is None else output_tokens
    return Response(text, input_tokens, output_tokens, round((time.perf_counter() - started) * 1000),
                    model.cost(input_tokens, output_tokens), model.model_id, estimated)
