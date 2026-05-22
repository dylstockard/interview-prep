"""Runtime configuration. Models default to CLI aliases ("sonnet"/"opus") which the
Claude Code CLI resolves, so we don't pin possibly-stale full model ids."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    interviewer_model: str = "sonnet"
    defendant_model: str = "sonnet"
    questions_per_round: int = 5
    max_followups: int = 2
    max_clarifying_questions: int = 6
    data_dir: Path = Path("data/sessions")
    mock: bool = False  # use the scripted LLM backend (no API key needed)
    auto: bool = False  # use scripted IO (no interactive prompts)

    def __post_init__(self) -> None:
        self.data_dir = Path(self.data_dir)
