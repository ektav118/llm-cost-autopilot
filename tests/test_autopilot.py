import asyncio

from fastapi.testclient import TestClient

from autopilot import storage, worker
from autopilot.api import app
from autopilot.config import load_policy
from autopilot.providers import Response


def test_escalation_audits_both_calls_and_clears_job(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTOPILOT_DB", str(tmp_path / "audit.sqlite"))
    monkeypatch.setenv("AUTOPILOT_MODE", "demo")
    monkeypatch.setattr("autopilot.api.random.random", lambda: 0.0)

    async def complete(messages, model, max_tokens):
        return Response("correct label", 20, 3, 2, model.cost(20, 3), model.model_id, False)

    monkeypatch.setattr(worker, "send_request", complete)
    with TestClient(app) as client:
        response = client.post("/v1/completions", json={
            "messages": [{"role": "user", "content": 'Return exactly the label "wrong".'}],
            "task": "classification",
        })
        assert response.status_code == 200
        answer = response.json()
        request_id = answer["id"]
        assert answer["routing"]["verification"] == "queued"
        job = storage.claim("demo")
        assert storage.claim("demo") is None
        asyncio.run(worker.verify(job))
        status = client.get(f"/v1/requests/{request_id}").json()
        assert status["status"] == "escalated"
        assert status["corrected"]["text"] == "correct label"
        stats = client.get("/v1/stats").json()
        assert stats["verified"] == 1
        assert stats["quality_pass_pct"] == 0
        assert stats["estimated_cost_usd"] > stats["estimated_baseline_usd"]
        with storage.db() as conn:
            row = conn.execute("SELECT initial, job, feedback FROM requests").fetchone()
        assert "wrong" not in row["initial"]
        assert row["job"] is None
        assert row["feedback"]


def test_routing_update_requires_admin_and_rejects_mismatched_tiers(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTOPILOT_DB", str(tmp_path / "audit.sqlite"))
    monkeypatch.setenv("AUTOPILOT_ADMIN_KEY", "test-key")
    with TestClient(app) as client:
        mapping = load_policy().routing
        assert client.put("/v1/routing-config", json=mapping).status_code == 403
        headers = {"X-Admin-Key": "test-key"}
        invalid = {**mapping, "simple": mapping["complex"]}
        assert client.put("/v1/routing-config", headers=headers, json=invalid).status_code == 422
        assert client.put("/v1/routing-config", headers=headers, json=mapping).status_code == 200
        assert client.get("/v1/models").json()["routing"] == mapping


def test_complex_output_limit_preserves_explicit_client_cap(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTOPILOT_DB", str(tmp_path / "audit.sqlite"))
    monkeypatch.setenv("AUTOPILOT_MODE", "demo")
    monkeypatch.setenv("AUTOPILOT_CONFIG", "config.hf.yaml")
    monkeypatch.setattr("autopilot.api.classify", lambda *args: ("complex", 0.99))
    monkeypatch.setattr("autopilot.api.random.random", lambda: 0.0)

    async def respond(messages, model, max_tokens):
        return Response(str(max_tokens), 20, 1, 2, 0, model.model_id, False)

    monkeypatch.setattr("autopilot.api.send_request", respond)
    with TestClient(app) as client:
        payload = {"messages": [{"role": "user", "content": "Analyze two alternatives."}]}
        default = client.post("/v1/completions", json=payload).raise_for_status().json()
        assert default["routing"]["max_tokens"] == 768
        assert default["choices"][0]["message"]["content"] == "768"
        job = storage.claim("demo")
        assert '"max_tokens": 768' in job["job"]
        capped = client.post("/v1/completions", json={
            **payload, "max_tokens": 100,
        }).raise_for_status().json()
        assert capped["choices"][0]["message"]["content"] == "100"
