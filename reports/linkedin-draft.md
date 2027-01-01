I built LLM Cost Autopilot to measure how much a model router saves once quality checks are included.

It scores each prompt for complexity and routes it to one of three Hugging Face model tiers. A background worker checks sampled responses and makes a revised answer available when a lower-tier answer fails.

The live benchmark completed 600 requests. Routing alone reduced estimated generation costs by 19.2%. At a 15% verification setting, reference and judge calls brought the full policy to 6.4% above the premium-only estimate.

The quality checks exposed a second trade-off. The 256-token limit frequently cut off complex answers. On an eight-prompt follow-up, increasing the limit to 768 raised the mean judge score from 3.75/5 to 4.88/5 and increased generation cost.

https://github.com/ektav118/llm-cost-autopilot/tree/project/hugging-face-autopilot
