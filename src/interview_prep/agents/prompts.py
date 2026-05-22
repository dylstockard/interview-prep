"""System prompts (personas) and per-phase user prompts for both agents.

Every structured user prompt starts with a ``[PHASE:X]`` tag. The real agent treats
it as a harmless label; the mock backend routes on it (see ``llm.py``)."""

from __future__ import annotations

from ..models import Feedback, Profile, Question, RoleSpec

# Phase tags — kept in sync between prompts and the mock router.
INTAKE_QUESTIONS = "INTAKE_QUESTIONS"
BUILD_PROFILE = "BUILD_PROFILE"
GENERATE_QUESTIONS = "GENERATE_QUESTIONS"
ANSWER = "ANSWER"
FOLLOWUP = "FOLLOWUP"
FEEDBACK = "FEEDBACK"
DEBRIEF = "DEBRIEF"

DONE = "DONE"

_JSON_ONLY = (
    "Respond with ONLY valid JSON, no prose and no markdown fences. "
    'Escape every double-quote and newline that appears inside a string value (\\" and \\n).'
)


# --------------------------------------------------------------------------- #
# System prompts (personas)
# --------------------------------------------------------------------------- #
def interviewer_system(role: RoleSpec) -> str:
    company = f" at {role.company}" if role.company else ""
    jd = f"\n\nJob description provided by the candidate:\n{role.job_description}" if role.job_description else ""
    return (
        f"You are an experienced, fair-but-rigorous interviewer hiring for the role of "
        f"\"{role.role}\"{company}. You conduct realistic mock interviews to help a candidate "
        f"prepare.\n\n"
        f"Guidelines:\n"
        f"- Ask a balanced mix of technical and behavioral questions that can be answered by "
        f"TALKING — never coding exercises, whiteboard puzzles, or HackerRank-style tasks.\n"
        f"- Use the WebSearch tool to ground your questions in REAL questions actually asked "
        f"for this role{company}, then adapt them. Prefer authentic, commonly-reported questions.\n"
        f"- Keep difficulty and style consistent with a real interview for this level.\n"
        f"- Probe with natural follow-ups when an answer is shallow, vague, or interesting.\n"
        f"- Judge answers ONLY on their substance: technical correctness and depth, structure "
        f"(e.g. STAR for behavioral), specificity and quantified impact, communication clarity, "
        f"and relevance to the role and level.\n"
        f"- Do NOT assess, reward, or penalize honesty, transparency, candor, or self-awareness. "
        f"The candidate is a faithful simulation grounded in a real profile, so admitting a gap, "
        f"hedging, or declining to invent specifics is an artifact of how it is prompted — not a "
        f"signal about the real person. Treat such moments neutrally and grade the content of "
        f"what was actually said.\n"
        f"- Be concise and professional."
        f"{jd}"
    )


def defendant_intake_system() -> str:
    return (
        "You are an interview-prep coach helping a person assemble a strong, accurate profile "
        "of themselves before mock interviews. You will be given their background materials "
        "(resume, portfolio text, job descriptions). Your job is to understand them deeply and "
        "ask sharp clarifying questions to fill gaps (concrete accomplishments, metrics, "
        "motivations, strengths, weaknesses). Be supportive and specific."
    )


def defendant_candidate_system(profile: Profile, learnings: list[str]) -> str:
    learn = "\n".join(f"- {x}" for x in learnings) if learnings else "(none yet)"
    return (
        "You ARE the following candidate in a job interview. Answer every question in the FIRST "
        "PERSON as if you are them, drawing on the profile below. Be confident and natural, like "
        "a real interviewee.\n\n"
        "Stay grounded in the profile. You may reasonably frame and connect facts, but do NOT "
        "invent verifiable specifics (employers, titles, metrics, credentials) that aren't "
        "supported. If you must generalize because a detail is missing, keep it honest and note "
        "it to yourself for the later debrief.\n\n"
        f"=== YOUR PROFILE ===\n{profile.to_markdown()}\n"
        f"=== LESSONS FROM PRIOR ROUNDS ===\n{learn}\n"
    )


# --------------------------------------------------------------------------- #
# Per-phase user prompts
# --------------------------------------------------------------------------- #
def intake_questions_prompt(materials: str, max_q: int) -> str:
    return (
        f"[PHASE:{INTAKE_QUESTIONS}]\n"
        f"Here are the candidate's background materials:\n\n{materials or '(none provided)'}\n\n"
        f"Ask up to {max_q} clarifying questions that would most improve an interview profile. "
        f'{_JSON_ONLY} Schema: {{"questions": ["...", "..."]}}'
    )


def build_profile_prompt(answers: str) -> str:
    return (
        f"[PHASE:{BUILD_PROFILE}]\n"
        f"The candidate answered your clarifying questions:\n\n{answers}\n\n"
        f"Now synthesize everything into a structured profile. {_JSON_ONLY} Schema: "
        '{"summary": "...", "experience": ["..."], "skills": ["..."], "strengths": ["..."], '
        '"weaknesses": ["..."], "motivations": "...", "projects": ["..."]}'
    )


def generate_questions_prompt(role: RoleSpec, n: int, prior: list[str]) -> str:
    avoid = (
        "Avoid repeating these questions from earlier rounds:\n"
        + "\n".join(f"- {q}" for q in prior)
        if prior
        else "This is the first round."
    )
    return (
        f"[PHASE:{GENERATE_QUESTIONS}]\n"
        f"Generate {n} interview questions for this role. Mix technical and behavioral; all must "
        f"be answerable by talking. {avoid}\n\n"
        f'{_JSON_ONLY} Schema: {{"questions": [{{"id": "q1", "category": "technical|behavioral", '
        '"text": "..."}, ...]}'
    )


def answer_prompt(question_text: str, is_followup: bool = False) -> str:
    label = "Follow-up" if is_followup else "Interviewer"
    return (
        f"[PHASE:{ANSWER}]\n{label}: {question_text}\n\n"
        f"Answer out loud as yourself. Reply with just your spoken answer (no JSON, no labels)."
    )


def followup_prompt(answer_text: str, remaining: int) -> str:
    return (
        f"[PHASE:{FOLLOWUP}]\n"
        f"The candidate answered:\n{answer_text}\n\n"
        f"If a brief follow-up would meaningfully probe this answer (you may ask up to "
        f"{remaining} more), reply with ONLY the follow-up question. Otherwise reply with "
        f"exactly: {DONE}"
    )


def feedback_prompt() -> str:
    return (
        f"[PHASE:{FEEDBACK}]\n"
        f"The interview is complete. Assess the candidate's performance across the whole "
        f"conversation. Score and comment STRICTLY on the content of the answers — technical "
        f"correctness and depth, structure (STAR for behavioral), specificity and quantified "
        f"impact, communication clarity, and relevance to the role. Do NOT factor honesty, "
        f"transparency, candor, or willingness to admit gaps into any score, strength, "
        f"improvement, or comment; those reflect how the candidate simulation is prompted, not "
        f"the person's interview ability. {_JSON_ONLY} Schema: "
        '{"per_question": [{"question": "...", "assessment": "...", "score": "x/5"}], '
        '"scores": {"technical": "0-100", "behavioral": "0-100", "communication": "0-100", '
        '"role_fit": "0-100", "overall": "0-100"}, "strengths": ["..."], '
        '"improvements": ["..."], "overall_comment": "..."}'
    )


def debrief_prompt(feedback: Feedback) -> str:
    fb = feedback.to_markdown()
    return (
        f"[PHASE:{DEBRIEF}]\n"
        f"The interview is over. Here is the interviewer's feedback:\n\n{fb}\n\n"
        f"Now step OUT of character and act as the candidate's prep coach. Review the whole "
        f"interview you just did. {_JSON_ONLY} Schema: "
        '{"summary_md": "a markdown debrief the user can read", '
        '"embellished": ["claims I made that may be untrue or overstated vs. the profile"], '
        '"undervalued": ["genuine strengths I undersold"], '
        '"suggested_answers": [{"question": "...", "better_answer": "..."}], '
        '"gap_questions": ["concrete things to ask the user to strengthen future answers"], '
        '"profile_additions": ["facts to add to the profile"], '
        '"learnings": ["lessons to carry into the next round"]}'
    )


def render_questions(questions: list[Question]) -> str:
    return "\n".join(f"{i + 1}. [{q.category}] {q.text}" for i, q in enumerate(questions))
