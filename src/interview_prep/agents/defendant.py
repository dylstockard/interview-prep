"""The defendant agent. Two session personas:

- *intake* (round 1): reads background materials, asks clarifying questions, builds the
  profile.
- *candidate* (every round): answers as the user during the interview, then steps out of
  character to debrief. The interview and debrief share one session so the debrief has
  full context of what was said.
"""

from __future__ import annotations

from ..llm import AgentSpec, MockRouter, extract_json, make_backend
from ..models import Debrief, Feedback, Profile
from . import prompts as P
from .base import Agent


class DefendantIntake(Agent):
    def __init__(self, model: str, mock: bool, router: MockRouter | None = None):
        spec = AgentSpec(name="defendant", system_prompt=P.defendant_intake_system(), model=model)
        super().__init__(make_backend(spec, mock, router))

    async def clarifying_questions(self, materials: str, max_q: int) -> list[str]:
        data = await self.ask_json(P.intake_questions_prompt(materials, max_q))
        qs = data.get("questions", []) if isinstance(data, dict) else data
        return [str(q) for q in qs]

    async def build_profile(self, answers: str) -> Profile:
        return Profile.from_dict(await self.ask_json(P.build_profile_prompt(answers)))


class DefendantCandidate(Agent):
    def __init__(self, profile: Profile, learnings: list[str], model: str, mock: bool,
                 router: MockRouter | None = None):
        spec = AgentSpec(
            name="defendant",
            system_prompt=P.defendant_candidate_system(profile, learnings),
            model=model,
        )
        super().__init__(make_backend(spec, mock, router))

    async def answer(self, question_text: str, is_followup: bool = False) -> str:
        return (await self.ask_text(P.answer_prompt(question_text, is_followup))).strip()

    async def debrief(self, feedback: Feedback) -> Debrief:
        raw = await self.ask_text(P.debrief_prompt(feedback))
        try:
            data = extract_json(raw)
        except ValueError:
            data = None
        if isinstance(data, dict):
            return Debrief.from_dict(data)
        # Malformed JSON must not cost the user the whole round — the coaching text is
        # still useful, so surface it as the summary instead of crashing.
        return Debrief(summary_md=raw)
