from interview_prep.config import Config
from interview_prep.models import RoleSpec
from interview_prep.orchestrator import Orchestrator
from interview_prep.storage import SessionStore
from interview_prep.ui import ScriptedIO


async def test_full_single_round(tmp_path):
    store = SessionStore.create(tmp_path, "Backend Engineer")
    io = ScriptedIO(confirms=[], verbose=False)  # no extra rounds
    cfg = Config(mock=True, questions_per_round=3, max_followups=2)
    orch = Orchestrator(cfg, store, io)

    await orch.run(RoleSpec(role="Backend Engineer", company="Acme"), [])

    assert store.has_profile()
    assert store.completed_rounds() == [1]
    assert (store.round_dir(1) / "questions.json").exists()
    assert (store.round_dir(1) / "transcript.json").exists()
    assert (store.round_dir(1) / "feedback.json").exists()
    assert (store.round_dir(1) / "summary.md").exists()
    # memory was persisted from the debrief
    assert store.load_learnings().items


async def test_two_rounds_and_prior_questions(tmp_path):
    store = SessionStore.create(tmp_path, "role")
    io = ScriptedIO(confirms=[True], verbose=False)  # run a 2nd round, then stop
    cfg = Config(mock=True, questions_per_round=3)
    orch = Orchestrator(cfg, store, io)

    await orch.run(RoleSpec(role="role"), [])

    assert store.completed_rounds() == [1, 2]
    # prior questions accumulate across rounds
    assert len(store.all_prior_questions()) == 6


async def test_resume_reuses_profile(tmp_path):
    store = SessionStore.create(tmp_path, "role")
    cfg = Config(mock=True, questions_per_round=2)
    await Orchestrator(cfg, store, ScriptedIO(confirms=[], verbose=False)).run(RoleSpec(role="role"), [])

    # Re-open the same session: profile should be reused, not rebuilt.
    reopened = SessionStore.open(tmp_path, store.slug)
    io = ScriptedIO(confirms=[], verbose=False)
    await Orchestrator(cfg, reopened, io).run(RoleSpec(role="role"), [])
    assert "Loaded existing profile" in "\n".join(io.log)
    assert reopened.completed_rounds() == [1, 2]
