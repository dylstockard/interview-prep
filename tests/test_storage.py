from interview_prep.models import Debrief, Feedback, Learnings, Profile, Question, RoleSpec, Turn
from interview_prep.storage import SessionStore


def test_role_and_profile_roundtrip(tmp_path):
    store = SessionStore.create(tmp_path, "Senior Backend Engineer")
    role = RoleSpec(role="Senior Backend Engineer", company="Acme", job_description="Build APIs")
    store.save_role(role)
    assert store.load_role() == role

    assert not store.has_profile()
    profile = Profile(summary="x", skills=["Python"], strengths=["ownership"])
    store.save_profile(profile)
    assert store.has_profile()
    assert store.load_profile() == profile
    assert (store.dir / "profile.md").exists()


def test_learnings_roundtrip(tmp_path):
    store = SessionStore.create(tmp_path, "role")
    assert store.load_learnings().items == []
    store.save_learnings(Learnings(items=["a", "b"]))
    assert store.load_learnings().items == ["a", "b"]


def test_round_artifacts_and_prior_questions(tmp_path):
    store = SessionStore.create(tmp_path, "role")
    qs = [Question(id="q1", category="behavioral", text="Tell me about yourself")]
    store.save_questions(1, qs)
    transcript = [Turn("interviewer", "question", "Tell me about yourself"),
                  Turn("candidate", "answer", "I am great")]
    store.save_transcript(1, transcript)
    store.save_feedback(1, Feedback(scores={"overall": "80"}, strengths=["clear"]))
    store.save_debrief(1, Debrief(summary_md="# done"))

    assert store.completed_rounds() == [1]
    assert store.all_prior_questions() == ["Tell me about yourself"]
    assert (store.round_dir(1) / "transcript.md").exists()
    assert (store.round_dir(1) / "feedback.md").exists()
    assert (store.round_dir(1) / "summary.md").exists()


def test_open_missing_session_raises(tmp_path):
    import pytest

    with pytest.raises(FileNotFoundError):
        SessionStore.open(tmp_path, "does-not-exist")
