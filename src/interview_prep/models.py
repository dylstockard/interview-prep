"""In-memory data models. Nested fields stay JSON-native (lists of str/dict) so
serialization is a plain ``dataclasses.asdict`` and loading is ``Cls(**data)``."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RoleSpec:
    role: str
    company: str = ""
    job_description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RoleSpec":
        return cls(**data)


@dataclass
class Profile:
    """The grounded record of the candidate, built during intake and refined later."""

    summary: str = ""
    experience: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    motivations: str = ""
    projects: list[str] = field(default_factory=list)
    raw_background: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Profile":
        known = {f: data[f] for f in cls.__dataclass_fields__ if f in data}
        return cls(**known)

    def to_markdown(self) -> str:
        def bullets(items: list[str]) -> str:
            return "\n".join(f"- {i}" for i in items) if items else "_none recorded_"

        return (
            f"# Candidate Profile\n\n"
            f"## Summary\n{self.summary or '_none_'}\n\n"
            f"## Experience\n{bullets(self.experience)}\n\n"
            f"## Skills\n{bullets(self.skills)}\n\n"
            f"## Strengths\n{bullets(self.strengths)}\n\n"
            f"## Weaknesses\n{bullets(self.weaknesses)}\n\n"
            f"## Motivations\n{self.motivations or '_none_'}\n\n"
            f"## Notable projects\n{bullets(self.projects)}\n"
        )


@dataclass
class Question:
    id: str
    category: str  # "technical" | "behavioral" | other
    text: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Question":
        return cls(id=str(data.get("id", "")), category=data.get("category", "general"), text=data.get("text", ""))


@dataclass
class Turn:
    speaker: str  # "interviewer" | "candidate"
    kind: str  # "question" | "followup" | "answer"
    text: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Turn":
        return cls(**data)


@dataclass
class Feedback:
    per_question: list[dict[str, Any]] = field(default_factory=list)
    scores: dict[str, Any] = field(default_factory=dict)
    strengths: list[str] = field(default_factory=list)
    improvements: list[str] = field(default_factory=list)
    overall_comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Feedback":
        known = {f: data[f] for f in cls.__dataclass_fields__ if f in data}
        return cls(**known)

    def to_markdown(self) -> str:
        lines = ["# Interviewer Feedback\n", "## Scores"]
        if self.scores:
            for k, v in self.scores.items():
                lines.append(f"- **{k}**: {v}")
        else:
            lines.append("_none_")
        lines.append("\n## What went well")
        lines += [f"- {s}" for s in self.strengths] or ["_none_"]
        lines.append("\n## What to improve")
        lines += [f"- {s}" for s in self.improvements] or ["_none_"]
        if self.per_question:
            lines.append("\n## Per-question notes")
            for pq in self.per_question:
                q = pq.get("question", "")
                a = pq.get("assessment", "")
                sc = pq.get("score", "")
                lines.append(f"- **Q:** {q}\n  - _{sc}_ — {a}")
        if self.overall_comment:
            lines.append(f"\n## Overall\n{self.overall_comment}")
        return "\n".join(lines) + "\n"


@dataclass
class Debrief:
    """The defendant's coach-voice summary back to the real user."""

    summary_md: str = ""
    embellished: list[str] = field(default_factory=list)  # claims that may be untrue/overstated
    undervalued: list[str] = field(default_factory=list)  # things sold short
    suggested_answers: list[dict[str, str]] = field(default_factory=list)  # [{question, better_answer}]
    gap_questions: list[str] = field(default_factory=list)  # asks to the user to fill gaps
    profile_additions: list[str] = field(default_factory=list)
    learnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Debrief":
        known = {f: data[f] for f in cls.__dataclass_fields__ if f in data}
        return cls(**known)


@dataclass
class Learnings:
    """Cumulative defendant memory carried across rounds."""

    items: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Learnings":
        return cls(items=list(data.get("items", [])))
