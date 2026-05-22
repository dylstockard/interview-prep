"""Input/output channel. The orchestrator depends only on the ``IOChannel`` protocol,
so it never touches ``rich`` or ``input()`` directly — that keeps it testable and lets
``--auto`` runs and unit tests drive it with scripted answers."""

from __future__ import annotations

from collections import deque
from typing import Protocol


class IOChannel(Protocol):
    def section(self, title: str) -> None: ...
    def info(self, text: str) -> None: ...
    def agent(self, who: str, text: str) -> None: ...
    def markdown(self, md: str) -> None: ...
    def ask(self, prompt: str) -> str: ...
    def confirm(self, prompt: str) -> bool: ...


class ConsoleIO:
    def __init__(self) -> None:
        from rich.console import Console

        self.console = Console()

    def section(self, title: str) -> None:
        self.console.rule(f"[bold cyan]{title}")

    def info(self, text: str) -> None:
        self.console.print(f"[dim]{text}[/dim]")

    def agent(self, who: str, text: str) -> None:
        color = "green" if who.lower().startswith("interviewer") else "yellow"
        self.console.print(f"[bold {color}]{who}:[/bold {color}] {text}")

    def markdown(self, md: str) -> None:
        from rich.markdown import Markdown

        self.console.print(Markdown(md))

    def ask(self, prompt: str) -> str:
        self.console.print(f"[bold magenta]?[/bold magenta] {prompt}")
        try:
            return input("> ").strip()
        except EOFError:
            return ""

    def confirm(self, prompt: str) -> bool:
        try:
            return input(f"{prompt} [y/N] ").strip().lower() in {"y", "yes"}
        except EOFError:
            return False


class ScriptedIO:
    """Non-interactive channel for ``--auto`` demos and tests.

    ``answers`` are returned in order from ``ask``; ``confirms`` from ``confirm``.
    When a queue is exhausted, ``ask`` returns a generic reply and ``confirm`` returns
    False (stop)."""

    def __init__(self, answers: list[str] | None = None, confirms: list[bool] | None = None,
                 verbose: bool = True):
        self.answers = deque(answers or [])
        self.confirms = deque(confirms or [])
        self.verbose = verbose
        self.log: list[str] = []

    def _emit(self, line: str) -> None:
        self.log.append(line)
        if self.verbose:
            print(line)

    def section(self, title: str) -> None:
        self._emit(f"\n=== {title} ===")

    def info(self, text: str) -> None:
        self._emit(f"[info] {text}")

    def agent(self, who: str, text: str) -> None:
        self._emit(f"{who}: {text}")

    def markdown(self, md: str) -> None:
        self._emit(md)

    def ask(self, prompt: str) -> str:
        self._emit(f"? {prompt}")
        ans = self.answers.popleft() if self.answers else "Yes — I have a concrete example I can share."
        self._emit(f"> {ans}")
        return ans

    def confirm(self, prompt: str) -> bool:
        result = self.confirms.popleft() if self.confirms else False
        self._emit(f"{prompt} -> {'yes' if result else 'no'}")
        return result
