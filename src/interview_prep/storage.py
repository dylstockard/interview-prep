"""Local-disk persistence for a session: config, profile, cumulative learnings, and
per-round artifacts (questions, transcript, feedback, summary)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .models import Debrief, Feedback, Learnings, Profile, Question, RoleSpec, Turn


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "session"


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class SessionStore:
    """Owns one session directory under ``data/sessions/<slug>/``."""

    def __init__(self, root: Path, slug: str):
        self.root = Path(root)
        self.slug = slug
        self.dir = self.root / slug

    @classmethod
    def create(cls, root: Path, role: str) -> "SessionStore":
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        store = cls(root, f"{_slugify(role)}-{stamp}")
        store.dir.mkdir(parents=True, exist_ok=True)
        return store

    @classmethod
    def open(cls, root: Path, slug: str) -> "SessionStore":
        store = cls(root, slug)
        if not store.dir.exists():
            raise FileNotFoundError(f"No session at {store.dir}")
        return store

    # --- session-level artifacts ---
    def save_role(self, role: RoleSpec) -> None:
        _write_json(self.dir / "config.json", role.to_dict())

    def load_role(self) -> RoleSpec:
        return RoleSpec.from_dict(_read_json(self.dir / "config.json"))

    def save_profile(self, profile: Profile) -> None:
        _write_json(self.dir / "profile.json", profile.to_dict())
        (self.dir / "profile.md").write_text(profile.to_markdown(), encoding="utf-8")

    def load_profile(self) -> Profile:
        return Profile.from_dict(_read_json(self.dir / "profile.json"))

    def has_profile(self) -> bool:
        return (self.dir / "profile.json").exists()

    def save_learnings(self, learnings: Learnings) -> None:
        _write_json(self.dir / "learnings.json", learnings.to_dict())

    def load_learnings(self) -> Learnings:
        path = self.dir / "learnings.json"
        return Learnings.from_dict(_read_json(path)) if path.exists() else Learnings()

    # --- per-round artifacts ---
    def round_dir(self, round_no: int) -> Path:
        d = self.dir / f"round-{round_no:02d}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def completed_rounds(self) -> list[int]:
        return sorted(
            int(p.name.split("-")[1])
            for p in self.dir.glob("round-*")
            if (p / "feedback.json").exists()
        )

    def all_prior_questions(self) -> list[str]:
        out: list[str] = []
        for p in sorted(self.dir.glob("round-*/questions.json")):
            for q in _read_json(p):
                out.append(q.get("text", ""))
        return out

    def save_questions(self, round_no: int, questions: list[Question]) -> None:
        _write_json(self.round_dir(round_no) / "questions.json", [q.to_dict() for q in questions])

    def save_transcript(self, round_no: int, transcript: list[Turn]) -> None:
        d = self.round_dir(round_no)
        _write_json(d / "transcript.json", [t.to_dict() for t in transcript])
        (d / "transcript.md").write_text(_transcript_md(transcript), encoding="utf-8")

    def save_feedback(self, round_no: int, feedback: Feedback) -> None:
        d = self.round_dir(round_no)
        _write_json(d / "feedback.json", feedback.to_dict())
        (d / "feedback.md").write_text(feedback.to_markdown(), encoding="utf-8")

    def save_debrief(self, round_no: int, debrief: Debrief) -> None:
        d = self.round_dir(round_no)
        _write_json(d / "debrief.json", debrief.to_dict())
        (d / "summary.md").write_text(debrief.summary_md or "_no summary_\n", encoding="utf-8")


def _transcript_md(transcript: list[Turn]) -> str:
    lines = ["# Interview Transcript\n"]
    for t in transcript:
        who = "Interviewer" if t.speaker == "interviewer" else "Candidate"
        tag = f" ({t.kind})" if t.kind == "followup" else ""
        lines.append(f"**{who}{tag}:** {t.text}\n")
    return "\n".join(lines) + "\n"
