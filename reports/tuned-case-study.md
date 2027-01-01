# Tuned Hugging Face benchmark

The tuned policy completed **600 of 600 requests**. Its total estimated inference cost was **5.7% lower** than its premium-only estimate, including the reference and judge calls.

The run reused the same prompts, classifier, model mapping, and six concurrent clients. The hosted policy sampled 5% of requests for verification and raised the default answer cap for complex requests from 256 to 768 tokens. Simple and moderate requests remained at 256 tokens. Explicit client limits still take precedence.

| Metric | Original policy | Tuned policy |
| --- | ---: | ---: |
| Routed generation | $0.03463 | $0.08802 |
| Reference and judge calls | $0.01096 | $0.00314 |
| Total estimated cost | $0.04559 | $0.09115 |
| Premium-only estimate | $0.04286 | $0.09668 |
| Total savings vs. that run's premium estimate | -6.4% | 5.7% |
| Initial answers that passed the check | 57 / 95 (60.0%) | 18 / 22 (81.8%) |
| Escalations | 17 | 3 |
| Initial response latency, p50 | 2.13 s | 3.78 s |
| Initial response latency, p95 | 7.19 s | 17.06 s |

The tuned run used longer premium answers, averaging 707 output tokens per premium route. That increased total generation cost and response time across runs. The premium-only estimate changes with the run because it uses measured premium reference tokens when available and otherwise prices the routed token counts at premium rates. All costs are estimates from usage, with actual charges recorded by Hugging Face.

| Route | Routed | Graded | Passed first check | Escalated |
| --- | ---: | ---: | ---: | ---: |
| Llama 3.1 8B | 200 | 8 | 6 | 2 |
| Gemma 3 27B | 186 | 9 | 8 | 1 |
| Qwen3 235B | 214 | 5 | 4 | 0 |

Tuned policy with a 5% verification setting and a 768-token cap for complex answers. Only 22 answers were graded, so the pass rate is based on a smaller, different sample. The premium-only estimate reflects the output limits of this run. The two sampled pass rates cannot establish workload-wide quality parity. All scheduled checks finished, with zero verification errors.

[Compare both policies on the public dashboard](https://ektav118.github.io/llm-cost-autopilot/) · [Original live benchmark](live-case-study.md)
