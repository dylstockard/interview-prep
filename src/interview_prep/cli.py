"""Command-line entry point: ``python -m interview_prep`` or ``interview-prep``."""

from __future__ import annotations

import argparse
import asyncio
import io
import os
import sys
from pathlib import Path

from .config import Config
from .models import RoleSpec
from .orchestrator import Orchestrator
from .storage import SessionStore
from .ui import ConsoleIO, ScriptedIO


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="interview-prep",
        description="Agentic mock-interview coach: an interviewer and a defendant agent run "
                    "a back-and-forth interview, critique it, and debrief you.",
    )
    p.add_argument("--role", help="Target job title (required for a new session).")
    p.add_argument("--company", default="", help="Target company (optional).")
    p.add_argument("--job-description", default="", help="Inline job description text (optional).")
    p.add_argument("--jd-file", type=Path, help="Path to a job-description file (optional).")
    p.add_argument("-f", "--file", action="append", type=Path, default=[],
                   help="Background material file (resume/portfolio/etc). Repeatable.")
    p.add_argument("--resume", metavar="SLUG", help="Resume an existing session by directory name.")
    p.add_argument("--data-dir", type=Path, default=Path("data/sessions"))
    p.add_argument("--questions", type=int, default=5, help="Questions per round.")
    p.add_argument("--followups", type=int, default=2, help="Max follow-ups per question.")
    p.add_argument("--interviewer-model", default="sonnet")
    p.add_argument("--defendant-model", default="sonnet")
    p.add_argument("--rounds", type=int, default=1, help="(--auto only) how many rounds to run.")
    p.add_argument("--mock", action="store_true", help="Use the scripted LLM backend (no API key).")
    p.add_argument("--auto", action="store_true", help="Non-interactive: scripted user input.")
    return p


def _resolve_role(args, store: SessionStore, is_new: bool) -> RoleSpec:
    if not is_new:
        return store.load_role()
    jd = args.job_description
    if args.jd_file:
        jd = Path(args.jd_file).read_text(encoding="utf-8", errors="replace")
    return RoleSpec(role=args.role, company=args.company, job_description=jd)


def _load_env() -> None:
    """Load .env, tolerating odd encodings (e.g. Windows PowerShell writes UTF-16+BOM)
    and never crashing the program if the file is malformed."""
    from dotenv import find_dotenv, load_dotenv

    path = find_dotenv(usecwd=True)
    if not path:
        return
    try:
        raw = Path(path).read_bytes()
        text = None
        for enc in ("utf-8-sig", "utf-16", "utf-8", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        load_dotenv(stream=io.StringIO(text or raw.decode("utf-8", errors="replace")))
    except Exception as exc:  # noqa: BLE001 - a bad .env must not be fatal
        print(f"warning: could not read {path} ({exc}); relying on the shell environment.",
              file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    _load_env()  # picks up ANTHROPIC_API_KEY from a .env in the working dir
    args = _build_parser().parse_args(argv)

    if not args.resume and not args.role:
        print("error: --role is required for a new session (or use --resume SLUG).", file=sys.stderr)
        return 2

    if not args.mock and not os.environ.get("ANTHROPIC_API_KEY"):
        print("warning: ANTHROPIC_API_KEY is not set. Real agent calls need it (or use --mock).",
              file=sys.stderr)

    config = Config(
        interviewer_model=args.interviewer_model,
        defendant_model=args.defendant_model,
        questions_per_round=args.questions,
        max_followups=args.followups,
        data_dir=args.data_dir,
        mock=args.mock,
        auto=args.auto,
    )

    if args.resume:
        store = SessionStore.open(config.data_dir, args.resume)
        is_new = False
    else:
        store = SessionStore.create(config.data_dir, args.role)
        is_new = True

    role = _resolve_role(args, store, is_new)

    if args.auto:
        confirms = [True] * max(0, args.rounds - 1)
        io = ScriptedIO(confirms=confirms)
    else:
        io = ConsoleIO()

    orchestrator = Orchestrator(config, store, io)
    asyncio.run(orchestrator.run(role, list(args.file)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
