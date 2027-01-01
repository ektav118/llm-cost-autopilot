I built LLM Cost Autopilot to measure how much a model router saves once quality checks are included.

It scores each prompt for complexity and routes it to one of three Hugging Face model tiers. A background worker checks sampled responses and makes a revised answer available when a lower-tier answer fails.

In a 600-request live benchmark, the original policy cost 6.4% more than the estimated premium-only baseline once verification was included. A second 600-request run reduced verification sampling and gave complex prompts a larger answer budget. That policy came in 5.7% below its premium-only estimate, including verification. The longer answers increased absolute spend and latency.

Both runs are available on the public dashboard, with the cost breakdown, quality sample sizes, and case studies.

https://ektav118.github.io/llm-cost-autopilot/
