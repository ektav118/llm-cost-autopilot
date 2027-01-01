# LLM Cost Autopilot

[Open the public benchmark dashboard](https://ektav118.github.io/llm-cost-autopilot/)

Route each chat request to a Hugging Face model based on prompt complexity, sample answers for quality verification, and measure the cost of the entire routing policy against a premium-only baseline.

The tuned Hugging Face benchmark completed **600 of 600 requests** at **5.7% lower estimated cost** than its premium-only baseline, including verification. The policy reduced the verification sample and gave complex prompts more room to answer. See the [tuned benchmark](reports/tuned-case-study.md), [original live benchmark](reports/live-case-study.md), and [simulation report](reports/demo-case-study.md).

## Architecture

```mermaid
flowchart LR
    Client --> API[FastAPI]
    API --> Classifier[Three-tier logistic regression]
    Classifier --> Policy[YAML model registry and routing]
    Policy --> Models[Hugging Face or Ollama]
    API --> Store[(SQLite)]
    Store --> Worker[Verification worker]
    Worker --> Models
    Worker --> Store
    Client -->|Poll for corrected output| API
    Store -->|Stats API| Dashboard[Streamlit dashboard]
    Store -->|Escalation features| Training[Weekly retraining]
    Training --> Classifier
```

## Run the demo

Run `docker compose up --build` from the checkout. The API is at <http://localhost:8000/docs> and the dashboard is at <http://localhost:8501>. Compose shares a SQLite volume between the API and the worker.

To run directly with Python 3.11 or newer, install the dependencies in a virtual environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Run these commands in three terminals from the repository root, with the virtual environment active in each.

```bash
uvicorn autopilot.api:app
python -m autopilot.worker
streamlit run dashboard.py
```

Send a request.

```bash
curl -s http://localhost:8000/v1/completions \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Extract the first number. Context: We received 74 tickets today."}]}'
```

## Use Hugging Face

1. Provide an Inference Providers token through the local environment or a gitignored `.env` file for Compose. A token saved through the Hugging Face CLI is also usable by the Python client when running locally.
2. Set `AUTOPILOT_MODE=live` and use the [hosted model registry](config.hf.yaml). Set `AUTOPILOT_CONFIG=config.hf.yaml` for Python or `AUTOPILOT_CONFIG_FILE=config.hf.yaml` for Compose.
3. Validate the three DeepInfra routes against your account. The hosted registry uses published input and output rates from a catalog snapshot, with a fixed provider for consistent pricing. Recheck rates and availability before running a new benchmark. [Hugging Face model catalog](https://router.huggingface.co/v1/models)
4. Run the 10-prompt baseline before collecting a full workload. For a hosted run, confirm any available credits or spending limit first. [Hugging Face routing](https://huggingface.co/docs/inference-providers/index) · [Hugging Face pricing](https://huggingface.co/docs/inference-providers/en/pricing)

Copy `.env.example` to `.env` for Compose. When running directly with Python, export the settings in each service terminal. For real local inference, run Ollama, pull the three model IDs in [config.ollama.yaml](config.ollama.yaml), and export `AUTOPILOT_CONFIG=config.ollama.yaml` and `AUTOPILOT_MODE=live`. For Compose, set `AUTOPILOT_CONFIG_FILE=config.ollama.yaml` and start Ollama where the containers can reach it. The Ollama configuration sets hosted API rates to zero.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/v1/completions` or `/v1/chat/completions` | Accept text chat messages, pick a model, and return the answer with usage and routing metadata |
| GET | `/v1/requests/{id}` | Track verification and retrieve the revised answer if escalated |
| GET | `/v1/models` | Inspect model rates and active tier mappings |
| GET | `/v1/stats` | Read costs, quality, routing, and classifier metrics |
| PUT | `/v1/routing-config` | Replace all three tier-to-model mappings without restarting |
| GET | `/health` | Check service health and operating mode |

Set `AUTOPILOT_ADMIN_KEY` to enable configuration updates and pass it as `X-Admin-Key`. The completion endpoint supports text messages and `max_tokens`. Set `task` to `classification`, `summarization`, or `extraction` for task-specific evaluation. For JSON extraction, supply `expected_fields` for a field coverage check. The default task uses the judge rubric.

The classifier uses word and structure features, including prompt length, constraint words, context markers, and output format. Low-confidence requests go to the complex tier. The dataset includes 288 examples generated from 24 manually labeled task families and 12 contexts. Three entire task families are held out. The worker records escalation features as suggested complex-tier labels, reevaluates weekly, and promotes a refit when held-out accuracy stays at or above the seed model's score.

The worker samples requests at the rate in the YAML policy. Set `verification_rate: 1.0` to verify every request. The hosted policy samples 5% and gives complex requests a 768-token default through `output_limits`. A client-supplied `max_tokens` takes precedence, and verification uses the same effective cap as the initial answer. Its SQLite queue supports leases and crash recovery. A failed lower-tier answer uses the already-generated reference as the revised result, avoiding a duplicate premium call. Completed jobs remove the queued messages and the stored initial answer. Corrected answers and the audit log are retained locally. Serve the API and dashboard in a private environment since request and stats endpoints are intended for local use.

## Benchmark and tests

Use a fresh SQLite path for each run. Start the API and worker with that same path.

```bash
python -m pytest -q
python -m scripts.benchmark --baseline --output reports/local/baseline.json
python -m scripts.benchmark --count 600 --output reports/local/load-test.json
```

The baseline compares the same 10 prompts on each model. The load test runs the router and waits for the sampled verification jobs. It exits unsuccessfully if provider calls fail, verification errors occur, or jobs remain pending. Hosted runs require `--allow-live`. Cost estimates include completed routing, reference, and judge calls at configured rates. The all-premium estimate uses reference usage when observed and the routed token counts otherwise. Provider billing is the source for actual spend.

## Repository

[ektav118/llm-cost-autopilot](https://github.com/ektav118/llm-cost-autopilot)
