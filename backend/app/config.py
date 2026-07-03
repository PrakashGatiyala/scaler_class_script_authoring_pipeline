"""Application settings and validation configuration.

Settings come from the environment / ``backend/.env`` (never committed). ``ValidationConfig``
holds the calibratable floors and tolerances used by the brief validator (Feature 001). Every
value is config-driven so it can be tuned and unit-tested (spec 001 FR-051); starting values
were accepted in Decision Q10 and are meant to be recalibrated against the golden set.
"""

from functools import lru_cache

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings. Reads ``backend/.env`` when present."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    anthropic_api_key: str = ""
    generation_model: str = "claude-sonnet-4-5"
    generation_temperature: float = 0.7
    judge_model: str = "claude-sonnet-4-5"
    judge_temperature: float = 0.0
    database_url: str = "sqlite:///./class_script.db"
    # Offline/dev mode: when true, get_llm() returns a canned stub instead of calling Anthropic.
    use_fake_llm: bool = False
    # Skip the per-segment self-refine pass (halves LLM calls) for responsive interactive use.
    generation_self_refine: bool = True
    # Single-call mode: generate the whole script in ONE LLM call (fastest; interactive/demo).
    generation_single_call: bool = False


class ValidationConfig(BaseModel):
    """Calibratable knobs for brief validation (spec 001 plan §4)."""

    opening_min: int = 4
    closing_min: int = 3
    content_floor_min: int = 5
    code_floor_min: int = 8
    mixed_floor_min: int = 6
    duration_tolerance_pct: int = 10
    ratio_tolerance: float = 0.10
    words_per_minute: int = 130


class EvalConfig(BaseModel):
    """Judge and go/no-go gate settings (spec 004; Decisions Q8/Q9)."""

    judge_samples: int = 3  # self-consistency (Q8)
    overall_threshold: float = 4.3  # gate: judge overall must be >= this (Q9)
    dimension_floor: float = 3.5  # gate: no dimension may fall below this (Q9)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_validation_config() -> ValidationConfig:
    return ValidationConfig()


def get_eval_config() -> EvalConfig:
    return EvalConfig()
