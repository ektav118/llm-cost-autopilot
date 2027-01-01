"""Run an isolated benchmark against Autopilot or collect a direct model baseline."""
import argparse
import asyncio
import json
import random
import statistics
import time
from pathlib import Path

import httpx

from autopilot.config import ROOT, load_policy, mode
from autopilot.providers import send_request


def prompts(count):
    rows = [json.loads(line) for line in (ROOT / "data/prompts.jsonl").read_text().splitlines()]
    random.Random(42).shuffle(rows)
    return [
        row["prompt"] if idx < len(rows) else f"Scenario {idx + 1}. {row['prompt']}"
        for idx, row in ((i, rows[i % len(rows)]) for i in range(count))
    ]


async def baseline(args):
    data = []
    for alias, model in load_policy().models.items():
        for prompt in prompts(10):
            try:
                result = await send_request([{"role": "user", "content": prompt}], model)
                data.append({"alias": alias, "prompt": prompt, **result.as_dict()})
            except Exception as exc:
                data.append({"alias": alias, "prompt": prompt, "error": type(exc).__name__})
    return {"mode": mode(), "baseline_runs": data}


async def benchmark(args):
    async with httpx.AsyncClient(base_url=args.api, timeout=100) as client:
        health = (await client.get("/health")).raise_for_status().json()
        if health["mode"] == "live" and not args.allow_live:
            raise SystemExit("Live server detected. Use --allow-live only with an approved budget.")
        before = (await client.get("/v1/stats")).raise_for_status().json()
        if before["requests"]:
            raise SystemExit("Benchmark requires an empty, isolated database for accurate totals.")
        gate = asyncio.Semaphore(args.concurrency)

        async def send(prompt):
            async with gate:
                start = time.perf_counter()
                try:
                    response = await client.post("/v1/completions", json={
                        "messages": [{"role": "user", "content": prompt}],
                    })
                    response.raise_for_status()
                    return time.perf_counter() - start
                except httpx.HTTPError:
                    return None

        started = time.perf_counter()
        results = await asyncio.gather(*(send(prompt) for prompt in prompts(args.count)))
        duration = time.perf_counter() - started
        deadline = time.monotonic() + args.wait
        while True:
            stats = (await client.get("/v1/stats")).raise_for_status().json()
            pending = sum(row["status"] in {"queued", "running"} for row in stats["rows"])
            if not pending or time.monotonic() >= deadline:
                break
            await asyncio.sleep(1)
        durations = sorted(result for result in results if result is not None)
        return {
            **stats, "attempted": args.count, "successful": len(durations),
            "failed_requests": args.count - len(durations), "verification_pending": pending,
            "routing_distribution": {
                alias: sum(row["model"] == alias for row in stats["rows"])
                for alias in sorted({row["model"] for row in stats["rows"]})
            },
            "duration_s": duration, "requests_per_second": len(durations) / duration,
            "p50_ms": statistics.median(durations) * 1000 if durations else None,
            "p95_ms": durations[(95 * len(durations) - 1) // 100] * 1000 if durations else None,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--count", type=int, default=600, choices=range(1, 1001), metavar="1-1000")
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--wait", type=int, default=180)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--allow-live", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.concurrency < 1:
        parser.error("--concurrency must be positive")
    if args.baseline and mode() == "live" and not args.allow_live:
        parser.error("A live baseline requires --allow-live and an approved budget.")
    result = asyncio.run(baseline(args) if args.baseline else benchmark(args))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key not in {"rows", "baseline_runs"}}, indent=2))
    if result.get("failed_requests") or result.get("verification_pending") or result.get("verification_errors"):
        raise SystemExit(1)
    if any("error" in row for row in result.get("baseline_runs", [])):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
