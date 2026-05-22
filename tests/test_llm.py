import json

import pytest

from interview_prep.llm import extract_json


@pytest.mark.parametrize(
    "raw,expected",
    [
        ('{"a": 1}', {"a": 1}),
        ('```json\n{"a": 1}\n```', {"a": 1}),
        ("Here you go: {\"a\": [1, 2]} thanks", {"a": [1, 2]}),
        ("[1, 2, 3]", [1, 2, 3]),
        ('{"a": "}"}', {"a": "}"}),  # brace inside a string must not close early
    ],
)
def test_extract_json_variants(raw, expected):
    assert extract_json(raw) == expected


def test_extract_json_no_json_raises():
    with pytest.raises(ValueError):
        extract_json("no json here")


def test_extract_json_handles_nested():
    payload = {"questions": [{"id": "q1", "text": "hi"}], "scores": {"x": "1"}}
    assert extract_json("prefix " + json.dumps(payload) + " suffix") == payload


def test_extract_json_repairs_unescaped_inner_quotes():
    raw = '{"summary_md": "You said "I built X" which was great", "score": 5}'
    assert extract_json(raw) == {
        "summary_md": 'You said "I built X" which was great',
        "score": 5,
    }


def test_extract_json_repairs_literal_newlines_in_string():
    raw = '{"summary_md": "# Debrief\nLine two\nLine three"}'
    assert extract_json(raw) == {"summary_md": "# Debrief\nLine two\nLine three"}


def test_extract_json_strips_trailing_commas():
    raw = '{"a": [1, 2, 3,], "b": 4,}'
    assert extract_json(raw) == {"a": [1, 2, 3], "b": 4}
