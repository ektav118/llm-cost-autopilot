I built LLM Cost Autopilot to explore how much a model router can save once quality checks are included in the cost.

It scores each prompt for complexity and routes it to one of three Hugging Face model tiers. A background worker samples responses, checks them against a stronger model, and makes a corrected answer available when an inexpensive route falls short. Escalations feed back into weekly classifier retraining.

In a 600-request simulation, the router modeled a 17.2% reduction in token costs against a premium-only policy, including verification. The dashboard shows where the savings came from and how much the quality checks cost. The figure uses simulated model responses and illustrative prices.

https://github.com/ektav118/llm-cost-autopilot
