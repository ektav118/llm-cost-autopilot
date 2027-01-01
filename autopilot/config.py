import os
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, Field, model_validator

Tier = Literal["simple", "moderate", "complex"]
TIERS = ("simple", "moderate", "complex")
ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class ModelConfig:
    provider: Literal["hf", "ollama"]
    model_id: str
    input_rate: float = Field(ge=0)
    output_rate: float = Field(ge=0)
    average_latency_ms: int = Field(gt=0)
    quality: Literal["low", "medium", "high"] = "medium"

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (self.input_rate * input_tokens + self.output_rate * output_tokens) / 1_000_000


OutputLimit = Annotated[int, Field(ge=1, le=2048)]


class Policy(BaseModel):
    models: dict[str, ModelConfig]
    routing: dict[Tier, str]
    reference: str
    judge: str
    verification_rate: float = Field(ge=0, le=1)
    confidence_floor: float = Field(ge=0, le=1)
    output_limits: dict[Tier, OutputLimit] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_models(self):
        if set(self.routing) != set(TIERS):
            raise ValueError("Routing must define simple, moderate, and complex")
        if {self.reference, self.judge, *self.routing.values()} - self.models.keys():
            raise ValueError("Unknown model alias")
        for tier, model in self.routing.items():
            if self.models[model].quality != ("low", "medium", "high")[TIERS.index(tier)]:
                raise ValueError(f"Model quality must match the {tier} tier")
        if self.models[self.reference].quality != "high":
            raise ValueError("Reference model must be high quality")
        return self


def load_policy() -> Policy:
    return Policy.model_validate(yaml.safe_load(
        Path(os.getenv("AUTOPILOT_CONFIG", ROOT / "config.yaml")).read_text()
    ))


def mode() -> str:
    value = os.getenv("AUTOPILOT_MODE", "demo")
    if value not in {"demo", "live"}:
        raise ValueError("AUTOPILOT_MODE must be demo or live")
    return value
