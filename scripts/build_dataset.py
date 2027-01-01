"""Expand manually tier-labeled task families across independent subject areas."""
import json
from pathlib import Path

SUBJECTS = {
    "library": "East branch loans fell 12% while West branch loans rose 8%. East closed for repairs for six weeks.",
    "warehouse": "Dock A processed 42 delayed orders. Dock B processed 67. A scanner outage affected Dock B.",
    "garden": "The north plot yielded 18 kg and the south plot yielded 27 kg. The north plot received less water.",
    "transit": "Route 61 averaged 8 minutes late. Route 52 averaged 3 minutes late despite two road closures.",
    "support": "Email received 74 tickets. Chat received 96. Median resolution times were 6 and 2 hours.",
    "museum": "Saturday attendance was 140 and Sunday attendance was 110. Tickets were half price on Saturday.",
    "school": "Math enrollment grew by 21 seats. History lost 5 seats. Both programs added an evening section.",
    "cafe": "Cold drinks sold 62 units and hot drinks sold 41. The espresso machine stopped at noon.",
    "energy": "The west building used 230 kWh and the east used 340 kWh. The east building hosted an event.",
    "fitness": "Morning classes filled 29 of 34 slots. Evening classes filled 31 of 44 slots.",
    "delivery": "The north zone recorded 7 delays and the south zone 11. Traffic was heavier in the north.",
    "park": "The blue trail had 89 visitors and the red trail 53. The blue trail reopened this week.",
}
FAMILIES = {
    "simple": {
        "numbers": "Extract the numbers in order as comma-separated values.",
        "uppercase": "Convert the first sentence to uppercase.",
        "first_sentence": "Copy only the first sentence.",
        "word_count": "Count the words in the first sentence.",
        "first_number": "What is the first number mentioned? Return only the number.",
        "lowercase": "Convert the first sentence to lowercase.",
        "second_value": "Return the second numeric value as plain text.",
        "first_word": "Give the first word of the note.",
    },
    "moderate": {
        "summary": "Summarize the note in two bullet points that preserve the key figures.",
        "classify": "Classify the note as reporting performance, announcing a policy, or asking a question. Give one supporting clue.",
        "table": "Organize the observations in a Markdown table with columns for subject, measure, value, and units.",
        "brief": "Summarize the observations for a new teammate in a short paragraph using plain language.",
        "key_facts": "Group the observations into quantitative and contextual facts. Return a JSON object with both groups.",
        "headline": "Write a one-line headline and a short factual summary preserving the most important numbers.",
        "compare": "Compare the two reported observations and describe the main difference without adding any new facts.",
        "timeline": "Create a structured summary of what happened and identify when timing is unspecified.",
    },
    "complex": {
        "causal": "Analyze competing explanations for the difference. Identify possible confounders, propose a test for each explanation, and say what would change your conclusion.",
        "decision": "Recommend an action with a fixed budget of 100 units. Explain your assumptions, compare two alternatives, and give a measurable rollback criterion.",
        "forecast": "Build a three-scenario forecast. State assumptions and uncertainty, and explain how an outlier would change the estimates and recommendation.",
        "research": "Design an experiment that isolates the effect of the contextual factor. Specify the control group, success metric, confounders, and limits on causal interpretation.",
        "critique": "Critique a manager's claim that the contextual factor caused the outcome. Provide a plausible counterexample and the minimum evidence needed to distinguish explanations.",
        "story": "Write a creative dialogue in which two fictional stakeholders disagree about what the data implies. Give each a credible argument and resolve the disagreement without overstating certainty.",
        "plan": "Develop a two-stage intervention based on the note. Include dependencies, trade-offs, failure modes, and criteria for moving from the pilot to rollout.",
        "sensitivity": "Analyze how undercounting or missing data could reverse the interpretation. Give a numerical example, assess which assumptions matter most, and propose a validation strategy.",
    },
}

if __name__ == "__main__":
    rows = [
        {"prompt": f"{instruction}\n\nContext: {context}", "tier": tier,
         "family": family, "subject": subject}
        for tier, families in FAMILIES.items()
        for family, instruction in families.items()
        for subject, context in SUBJECTS.items()
    ]
    path = Path(__file__).resolve().parents[1] / "data" / "prompts.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
