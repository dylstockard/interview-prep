"""Guards for issue #2: the interviewer must grade answer *content*, not the
defendant simulation's honesty/transparency guardrails. Truthfulness tracking
stays in the defendant's debrief, where it speaks to the real user."""

from interview_prep.agents import prompts as P
from interview_prep.models import Feedback, RoleSpec


def test_interviewer_system_grades_substance_not_honesty():
    sys = P.interviewer_system(RoleSpec(role="Backend Engineer")).lower()
    # Tells the interviewer not to score the simulation's honesty/transparency.
    assert "honesty" in sys or "honest" in sys
    assert "transparency" in sys or "candor" in sys
    assert "do not" in sys
    # And points it at the substance instead.
    assert "substance" in sys
    assert "star" in sys


def test_feedback_prompt_excludes_honesty_from_scoring():
    fb = P.feedback_prompt().lower()
    assert "honesty" in fb
    assert "do not factor" in fb
    # Still steers scoring toward content.
    assert "content of the answers" in fb


def test_debrief_still_tracks_embellishment():
    # Truthfulness/overstatement coaching belongs to the defendant's debrief.
    prompt = P.debrief_prompt(Feedback())
    assert "embellished" in prompt
    assert "overstated" in prompt
