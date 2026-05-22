"""Thin base wrapping a single agent backend session with text/JSON helpers."""

from __future__ import annotations

from ..llm import AgentBackend, extract_json


class Agent:
    def __init__(self, backend: AgentBackend):
        self._backend = backend
        self._started = False

    async def start(self) -> None:
        if not self._started:
            await self._backend.start()
            self._started = True

    async def aclose(self) -> None:
        if self._started:
            await self._backend.aclose()
            self._started = False

    async def ask_text(self, prompt: str) -> str:
        return await self._backend.send(prompt)

    async def ask_json(self, prompt: str):
        return extract_json(await self._backend.send(prompt))
