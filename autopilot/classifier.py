import json
import re

from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.pipeline import make_pipeline

from .config import ROOT, TIERS

HOLDOUT = {"first_word", "timeline", "sensitivity"}


def features(prompt: str) -> dict:
    instruction, _, context = prompt.lower().partition("context:")
    words = re.findall(r"\b[\w-]+\b", instruction)
    result = {f"word:{word}": True for word in words}
    result.update({
        "approx_tokens": min(len(prompt.encode()) / 400, 10),
        "instruction_words": min(len(words) / 20, 10),
        "constraints": len(re.findall(r"\b(include|only|and|without|must|give|specify|state)\b", instruction)),
        "context": bool(context),
        "reasoning": bool(re.search(r"\b(assumptions|causal|explanations|scenario|confounders|intervention|reverse|alternatives|experiment|uncertainty)\b", instruction)),
        "synthesis": bool(re.search(r"\b(summary|summarize|observations|classify|headline|facts|markdown)\b", instruction)),
        "structured": bool(re.search(r"\b(json|table|columns|bullet|schema)\b", instruction)),
    })
    return result


def fit(feedback=()):
    rows = [json.loads(line) for line in (ROOT / "data/prompts.jsonl").read_text().splitlines()]
    training = [row for row in rows if row["family"] not in HOLDOUT]
    training.extend(feedback)
    model = make_pipeline(DictVectorizer(), LogisticRegression(max_iter=1000))
    model.fit([row["features"] if "features" in row else features(row["prompt"]) for row in training],
              [row["tier"] for row in training])
    holdout = [row for row in rows if row["family"] in HOLDOUT]
    expected = [row["tier"] for row in holdout]
    predicted = model.predict([features(row["prompt"]) for row in holdout])
    return model, {
        "holdout_accuracy": accuracy_score(expected, predicted),
        "confusion_matrix": confusion_matrix(expected, predicted, labels=TIERS).tolist(),
        "labels": TIERS,
        "holdout_size": len(holdout),
        "training_size": len(training),
    }


def classify(model, messages: list[dict]) -> tuple[str, float]:
    prompt = "\n".join(message["content"] for message in messages if message["role"] == "user")
    probabilities = model.predict_proba([features(prompt)])[0]
    best = probabilities.argmax()
    return str(model.classes_[best]), float(probabilities[best])
