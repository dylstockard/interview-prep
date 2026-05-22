"""Phase controller: owns the run and relays turns between the two agents.

Flow per round: generate questions -> interview loop (with capped follow-ups) ->
feedback -> debrief -> persist memory. Round 1 also runs background intake first.
"""

from __future__ import annotations

from pathlib import Path

from .agents.defendant import DefendantCandidate, DefendantIntake
from .agents.interviewer import Interviewer
from .config import Config
from .intake import gather_materials
from .llm import MockRouter
from .models import Debrief, Profile, RoleSpec, Turn
from .storage import SessionStore
from .ui import IOChannel


class Orchestrator:
    def __init__(self, config: Config, store: SessionStore, io: IOChannel,
                 router: MockRouter | None = None):
        self.config = config
        self.store = store
        self.io = io
        self.router = router

    async def ensure_profile(self, materials_paths: list[Path]) -> Profile:
        if self.store.has_profile():
            self.io.info(f"Loaded existing profile from {self.store.dir}")
            return self.store.load_profile()

        self.io.section("Background intake")
        materials = gather_materials(materials_paths)
        if materials:
            self.io.info(f"Read {len(materials_paths)} background file(s).")

        agent = DefendantIntake(self.config.defendant_model, self.config.mock, self.router)
        await agent.start()
        try:
            questions = await agent.clarifying_questions(materials, self.config.max_clarifying_questions)
            answers: list[str] = []
            for q in questions:
                a = self.io.ask(q)
                answers.append(f"Q: {q}\nA: {a}")
            answers_blob = "\n\n".join(answers)
            if materials:
                answers_blob += f"\n\n=== Background materials ===\n{materials}"
            profile = await agent.build_profile(answers_blob)
            profile.raw_background = materials
        finally:
            await agent.aclose()

        self.store.save_profile(profile)
        self.io.info(f"Saved profile to {self.store.dir / 'profile.md'}")
        return profile

    async def run_round(self, round_no: int, role: RoleSpec, profile: Profile,
                        learnings: list[str]) -> Debrief:
        cfg = self.config
        interviewer = Interviewer(role, cfg.interviewer_model, cfg.mock, self.router)
        candidate = DefendantCandidate(profile, learnings, cfg.defendant_model, cfg.mock, self.router)
        await interviewer.start()
        await candidate.start()
        try:
            prior = self.store.all_prior_questions()
            questions = await interviewer.generate_questions(cfg.questions_per_round, prior)
            self.store.save_questions(round_no, questions)

            self.io.section(f"Round {round_no} — Interview")
            transcript: list[Turn] = []
            for q in questions:
                self.io.agent("Interviewer", q.text)
                transcript.append(Turn("interviewer", "question", q.text))

                answer = await candidate.answer(q.text)
                self.io.agent("Candidate", answer)
                transcript.append(Turn("candidate", "answer", answer))

                remaining = cfg.max_followups
                while remaining > 0:
                    followup = await interviewer.decide_followup(answer, remaining)
                    if not followup:
                        break
                    self.io.agent("Interviewer (follow-up)", followup)
                    transcript.append(Turn("interviewer", "followup", followup))
                    answer = await candidate.answer(followup, is_followup=True)
                    self.io.agent("Candidate", answer)
                    transcript.append(Turn("candidate", "answer", answer))
                    remaining -= 1
            self.store.save_transcript(round_no, transcript)

            feedback = await interviewer.give_feedback()
            self.store.save_feedback(round_no, feedback)
            self.io.section(f"Round {round_no} — Feedback")
            self.io.markdown(feedback.to_markdown())

            debrief = await candidate.debrief(feedback)
            self.store.save_debrief(round_no, debrief)
            self.io.section(f"Round {round_no} — Debrief")
            self.io.markdown(debrief.summary_md)
            self._render_debrief_extras(debrief)
            return debrief
        finally:
            await interviewer.aclose()
            await candidate.aclose()

    def _render_debrief_extras(self, debrief: Debrief) -> None:
        if debrief.embellished:
            self.io.markdown("**Possibly overstated / untrue:**\n"
                             + "\n".join(f"- {x}" for x in debrief.embellished))
        if debrief.undervalued:
            self.io.markdown("**You undersold:**\n"
                             + "\n".join(f"- {x}" for x in debrief.undervalued))
        if debrief.suggested_answers:
            self.io.markdown("**Stronger answers to consider:**\n"
                             + "\n".join(f"- *{s.get('question','')}* — {s.get('better_answer','')}"
                                         for s in debrief.suggested_answers))

    def _persist_memory(self, profile: Profile, debrief: Debrief) -> None:
        learn = self.store.load_learnings()
        learn.items.extend(debrief.learnings)
        learn.items.extend(f"Profile note: {x}" for x in debrief.profile_additions)

        if debrief.gap_questions:
            self.io.section("Filling gaps for next time")
            for gq in debrief.gap_questions:
                ans = self.io.ask(gq)
                if ans:
                    learn.items.append(f"User on '{gq}': {ans}")
        self.store.save_learnings(learn)

    async def run(self, role: RoleSpec, materials_paths: list[Path]) -> None:
        self.store.save_role(role)
        profile = await self.ensure_profile(materials_paths)

        completed = self.store.completed_rounds()
        round_no = (completed[-1] if completed else 0) + 1
        while True:
            learnings = self.store.load_learnings().items
            debrief = await self.run_round(round_no, role, profile, learnings)
            self._persist_memory(profile, debrief)

            if not self.io.confirm(f"Run round {round_no + 1}?"):
                self.io.info(f"Session saved at {self.store.dir}. Good luck!")
                break
            round_no += 1
