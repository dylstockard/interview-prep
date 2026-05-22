"""The interviewer agent: generates web-grounded questions, drives follow-ups, scores."""

from __future__ import annotations

from ..llm import AgentSpec, MockRouter, make_backend
from ..models import Feedback, Question, RoleSpec
from . import prompts as P
from .base import Agent


class Interviewer(Agent):
    def __init__(self, role: RoleSpec, model: str, mock: bool, router: MockRouter | None = None):
        spec = AgentSpec(
            name="interviewer",
            system_prompt=P.interviewer_system(role),
            allowed_tools=["WebSearch", "WebFetch"],
            model=model,
        )
        super().__init__(make_backend(spec, mock, router))
        self.role = role

    async def generate_questions(self, n: int, prior: list[str]) -> list[Question]:
        data = await self.ask_json(P.generate_questions_prompt(self.role, n, prior))
        raw = data.get("questions", data) if isinstance(data, dict) else data
        questions = [Question.from_dict(q) for q in raw]
        for i, q in enumerate(questions):
            if not q.id:
                q.id = f"q{i + 1}"
        return questions

    async def decide_followup(self, answer_text: str, remaining: int) -> str | None:
        """Returns the follow-up question text, or None to move on."""
        resp = (await self.ask_text(P.followup_prompt(answer_text, remaining))).strip()
        if not resp or resp.upper().startswith(P.DONE):
            return None
        return resp

    async def give_feedback(self) -> Feedback:
        return Feedback.from_dict(await self.ask_json(P.feedback_prompt()))
