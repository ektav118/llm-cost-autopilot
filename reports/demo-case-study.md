# LLM Cost Autopilot demo benchmark

Autopilot handled 600 of 600 simulated chat requests and reduced modeled token costs by 17.2% against the premium-only baseline, including the cost of the simulated verification calls.

| Metric | Demo result |
| --- | ---: |
| Successful requests | 600 / 600 |
| Small / medium / premium routes | 200 / 186 / 214 |
| Graded requests | 78 |
| Verification errors or pending jobs | 0 |
| Modeled routed cost including verification | $0.02274 |
| Modeled all-premium cost | $0.02746 |
| Modeled savings | $0.00472 |
| Local p50 / p95 request latency | 39 ms / 52 ms |
| Classifier holdout accuracy | 36 / 36 |

The workload shuffled 288 seed prompts, then repeated the task distribution with scenario prefixes to bring the total to 600. The API and worker ran with eight concurrent client requests and a configured 15% verification rate. The run exercised request classification, model selection, durable verification, and cost aggregation. A separate regression test forces a disagreement and checks premium escalation, corrected-answer retrieval, and verification cost accounting.

The graded requests used a deterministic passing judge fixture. The quality results therefore describe the demo workflow. The classifier holdout also shares its subject contexts with training, so its accuracy describes generalization to three held-out task families within this seed dataset. A live report needs provider-specific pricing, live model outputs, independent prompts, and a reviewed sample of quality judgments.

[Dashboard screenshot](demo-dashboard.png)
