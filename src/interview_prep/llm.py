"""Agent backend abstraction.

``SdkAgentBackend`` wraps a real ``ClaudeSDKClient`` (one stateful, multi-turn session
per agent). ``MockAgentBackend`` returns scripted responses keyed on the ``[PHASE:X]``
tag in each prompt, so the whole orchestration runs and is testable without an API key.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Protocol

from . import models  # noqa: F401  (kept for type clarity / future use)
from .agents import prompts as P


@dataclass
class AgentSpec:
    name: str
    system_prompt: str
    allowed_tools: list[str] = field(default_factory=list)
    model: str = "sonnet"


class AgentBackend(Protocol):
    async def start(self) -> None: ...
    async def send(self, prompt: str) -> str: ...
    async def aclose(self) -> None: ...


# --------------------------------------------------------------------------- #
# Real Claude Agent SDK backend
# --------------------------------------------------------------------------- #
class SdkAgentBackend:
    def __init__(self, spec: AgentSpec):
        self.spec = spec
        self._client = None

    async def start(self) -> None:
        from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient

        options = ClaudeAgentOptions(
            system_prompt=self.spec.system_prompt,
            allowed_tools=self.spec.allowed_tools,
            model=self.spec.model,
            permission_mode="bypassPermissions",
            setting_sources=[],  # ignore any ambient CLAUDE.md / project settings
        )
        self._client = ClaudeSDKClient(options=options)
        await self._client.connect()

    async def send(self, prompt: str) -> str:
        from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock

        assert self._client is not None, "call start() first"
        await self._client.query(prompt)
        parts: list[str] = []
        async for msg in self._client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        parts.append(block.text)
            elif isinstance(msg, ResultMessage):
                break
        return "".join(parts).strip()

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.disconnect()
            self._client = None


# --------------------------------------------------------------------------- #
# Mock backend
# --------------------------------------------------------------------------- #
MockRouter = Callable[[str, str], str]  # (agent_name, prompt) -> response text


class MockAgentBackend:
    def __init__(self, spec: AgentSpec, router: MockRouter | None = None):
        self.spec = spec
        self.router = router or default_mock_router
        self.sent: list[str] = []

    async def start(self) -> None:  # nothing to connect
        return None

    async def send(self, prompt: str) -> str:
        self.sent.append(prompt)
        return self.router(self.spec.name, prompt)

    async def aclose(self) -> None:
        return None


def _phase_of(prompt: str) -> str:
    if prompt.startswith("[PHASE:"):
        return prompt[len("[PHASE:") : prompt.index("]")]
    return ""


def default_mock_router(agent_name: str, prompt: str) -> str:
    """Deterministic canned responses that produce a coherent end-to-end run."""
    phase = _phase_of(prompt)
    if phase == P.INTAKE_QUESTIONS:
        return json.dumps(
            {"questions": [
                "What is a project you're most proud of, and what was your specific impact?",
                "What are you hoping to find in your next role?",
            ]}
        )
    if phase == P.BUILD_PROFILE:
        return json.dumps({
            "summary": "Backend engineer with 4 years building Python services.",
            "experience": ["Built and scaled a payments API handling 2M requests/day"],
            "skills": ["Python", "PostgreSQL", "AWS", "system design"],
            "strengths": ["Owns problems end to end", "Clear written communication"],
            "weaknesses": ["Sometimes over-engineers early"],
            "motivations": "Wants higher-impact infra work on a strong team.",
            "projects": ["Payments API rewrite that cut p99 latency by 40%"],
        })
    if phase == P.GENERATE_QUESTIONS:
        return json.dumps({"questions": [
            {"id": "q1", "category": "behavioral", "text": "Tell me about yourself."},
            {"id": "q2", "category": "technical", "text": "How would you design a rate limiter?"},
            {"id": "q3", "category": "behavioral", "text": "Describe a time you disagreed with a teammate."},
        ]})
    if phase == P.ANSWER:
        return "Here is a thoughtful, first-person answer grounded in my background."
    if phase == P.FOLLOWUP:
        return P.DONE
    if phase == P.FEEDBACK:
        return json.dumps({
            "per_question": [
                {"question": "Tell me about yourself.", "assessment": "Clear and concise.", "score": "4/5"},
                {"question": "How would you design a rate limiter?", "assessment": "Solid, missed edge cases.", "score": "3/5"},
            ],
            "scores": {"technical": "72", "behavioral": "80", "communication": "78", "role_fit": "75", "overall": "76"},
            "strengths": ["Structured answers", "Good ownership stories"],
            "improvements": ["Quantify impact more", "Go deeper on tradeoffs"],
            "overall_comment": "Strong behavioral, tighten technical depth.",
        })
    if phase == P.DEBRIEF:
        return json.dumps({
            "summary_md": "# Debrief\n\nGood round overall. Behavioral answers landed well; "
                          "technical depth needs more concrete tradeoffs.\n",
            "embellished": ["Implied broader AWS ownership than the profile states."],
            "undervalued": ["Didn't mention the 40% p99 latency win on the payments rewrite."],
            "suggested_answers": [{"question": "How would you design a rate limiter?",
                                   "better_answer": "Start with requirements, then token-bucket vs sliding-window tradeoffs..."}],
            "gap_questions": ["Do you have a concrete example of resolving a production incident?"],
            "profile_additions": ["Comfortable owning on-call rotations."],
            "learnings": ["Lead with quantified impact.", "Name tradeoffs explicitly in design answers."],
        })
    return "OK"


def make_backend(spec: AgentSpec, mock: bool, router: MockRouter | None = None) -> AgentBackend:
    return MockAgentBackend(spec, router) if mock else SdkAgentBackend(spec)


# --------------------------------------------------------------------------- #
# JSON extraction
# --------------------------------------------------------------------------- #
def _strip_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # strip a leading ```json / ``` fence and trailing fence
        parts = cleaned.split("```", 2)
        cleaned = parts[1] if len(parts) >= 2 else text
        if cleaned.lstrip().startswith("json"):
            cleaned = cleaned.lstrip()[4:]
        cleaned = cleaned.rsplit("```", 1)[0]
    return cleaned.strip()


def _balanced_slice(text: str) -> str | None:
    """Return the first balanced ``{...}`` or ``[...]`` region, tracking strings/escapes."""
    start = next((i for i, c in enumerate(text) if c in "{["), -1)
    if start == -1:
        return None
    open_ch = text[start]
    close_ch = "}" if open_ch == "{" else "]"
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return None


def _repair_json(text: str) -> str:
    """Best-effort repair of the JSON mistakes models make most when a string field
    holds freeform prose/markdown: literal newlines/tabs and unescaped inner double-quotes
    inside string values, plus trailing commas before a closer.

    The inner-quote-vs-terminator call is a heuristic: a ``"`` ends the string only if the
    next non-space char is one of ``,:}]`` (or end of input); otherwise it is treated as
    content and escaped. This covers the common 'coach quotes the candidate' case; on a rare
    miss the caller still has a raw-text fallback.
    """
    out: list[str] = []
    in_str = False
    esc = False
    n = len(text)
    for i, c in enumerate(text):
        if in_str:
            if esc:
                out.append(c)
                esc = False
            elif c == "\\":
                out.append(c)
                esc = True
            elif c == '"':
                j = i + 1
                while j < n and text[j] in " \t\r\n":
                    j += 1
                nxt = text[j] if j < n else ""
                if nxt in ",:}]" or nxt == "":
                    out.append('"')
                    in_str = False
                else:
                    out.append('\\"')
            elif c == "\n":
                out.append("\\n")
            elif c == "\r":
                out.append("\\r")
            elif c == "\t":
                out.append("\\t")
            elif ord(c) < 0x20:
                out.append("\\u%04x" % ord(c))
            else:
                out.append(c)
        elif c == '"':
            in_str = True
            out.append(c)
        elif c in "}]":
            k = len(out) - 1
            while k >= 0 and out[k] in " \t\r\n":
                k -= 1
            if k >= 0 and out[k] == ",":
                del out[k]
            out.append(c)
        else:
            out.append(c)
    return "".join(out)


def extract_json(text: str):
    """Best-effort extraction of the first JSON object/array from model output.

    Tries strict parsing, then a balanced-brace slice, then a repair pass (handling the
    common unescaped-quote / literal-newline / trailing-comma mistakes) before giving up.
    """
    cleaned = _strip_fences(text)
    for candidate in (cleaned, _balanced_slice(cleaned)):
        if candidate is None:
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
    repaired = _repair_json(cleaned)
    for candidate in (repaired, _balanced_slice(repaired)):
        if candidate is None:
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
    raise ValueError(f"No parseable JSON in response: {text[:200]!r}")
