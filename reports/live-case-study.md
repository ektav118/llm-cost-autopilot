# Live Hugging Face benchmark

LLM Cost Autopilot completed **600 of 600 live requests**. Routing reduced estimated generation cost by **19.2%** against the premium-only baseline. With verification included, the full policy cost **6.4% more** than the same baseline.

| Cost component | Estimated USD |
| --- | ---: |
| Initial routed answers | $0.03463 |
| Reference and judge calls | $0.01096 |
| Total routed policy | $0.04559 |
| Premium-only baseline | $0.04286 |

Costs use provider-reported token counts and the configured DeepInfra prices through Hugging Face. Compared with running the premium model on every request, the baseline uses measured premium reference tokens where available and prices the routed token counts at premium rates elsewhere. The load test, provider baseline, and token-cap check together account for about **$0.052 in modeled usage**. Hugging Face billing is the source for the credited amount.

## Throughput and quality

The workload used six concurrent clients, a 256-token answer limit, and a 15% verification setting. It shuffled 288 seed prompts and repeated the task distribution with scenario prefixes to reach 600. Initial-answer latency was **2.13 s at p50** and **7.19 s at p95**. All 95 sampled answers were graded.

| Route | Routed | Graded | Passed first check | Escalated |
| --- | ---: | ---: | ---: | ---: |
| Llama 3.1 8B | 200 | 31 | 18 | 13 |
| Gemma 3 27B | 186 | 29 | 25 | 4 |
| Qwen3 235B | 214 | 35 | 14 | 0 |
| **Total** | **600** | **95** | **57** | **17** |

The initial pass rate was **60%** on the sampled workload. The judge frequently cited truncated answers on complex prompts. Twenty-one premium answers failed the check with no higher configured tier. Escalation made the premium reference available for 17 lower-tier answers. The benchmark recorded first-answer grades, with no separate grade of the revised answers.

## Provider baseline

The same 10 prompts ran on each hosted model. All 30 calls succeeded.

| Model | Mean latency | Estimated cost for 10 calls |
| --- | ---: | ---: |
| Llama 3.1 8B | 1.44 s | $0.000054 |
| Gemma 3 27B | 5.93 s | $0.000218 |
| Qwen3 235B | 3.01 s | $0.000649 |

For eight complex prompts, a paired follow-up regenerated premium answers with caps of 256 and 768 tokens. A judge scored both answers independently with the cap hidden and answer order alternating. The mean rose from **3.75/5 to 4.88/5**, with seven improvements and one tie. Longer answers increased generation cost, and this small sample shares its task families with the main workload.

The observed costs put break-even at roughly **12% verification coverage** if verification cost scales linearly and the request mix and output lengths stay fixed. This is a projection from one run.

[Live dashboard screenshot](live-dashboard.png)
