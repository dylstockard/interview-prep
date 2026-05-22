"""Quick sanity check for your ANTHROPIC_API_KEY.

Run from the repo root:   uv run python scripts/check_key.py

It loads the key the same way the app does (shell env or a .env file), surfaces
common copy-paste problems, then makes one tiny live API call. The verdict is based
on the HTTP status: a 401/403 means the key itself is bad; anything else means the
key authenticated fine (even if the test model id is off)."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

# Load the key exactly like the CLI does (tolerant .env loader). Falls back to whatever
# is already in the environment if the package can't be imported.
try:
    from interview_prep.cli import _load_env

    _load_env()
except Exception:  # noqa: BLE001
    pass

raw = os.environ.get("ANTHROPIC_API_KEY", "")
if not raw:
    print("ANTHROPIC_API_KEY is not set (no shell variable and nothing loaded from .env).")
    print("Set it in your shell or put ANTHROPIC_API_KEY=... in a .env file.")
    sys.exit(1)

key = raw.strip()
print(f"key length: {len(raw)}")
print(f"prefix: {key[:7]}...   suffix: ...{key[-4:]}")
if raw != key:
    print("WARNING: the key has leading/trailing whitespace — that alone can cause rejection.")
if any(c in raw for c in "\"'"):
    print("WARNING: the key contains quote characters — drop the quotes in .env.")
if "\r" in raw or "\n" in raw[:-1]:
    print("WARNING: the key contains a line break.")
if not key.startswith("sk-ant-"):
    print("WARNING: the key doesn't start with 'sk-ant-'. Did you copy the key *value* "
          "(the secret), not the key's name/id?")

req = urllib.request.Request(
    "https://api.anthropic.com/v1/messages",
    data=json.dumps(
        {"model": "claude-sonnet-4-6", "max_tokens": 8,
         "messages": [{"role": "user", "content": "ping"}]}
    ).encode(),
    headers={
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    },
    method="POST",
)

print("\ncalling https://api.anthropic.com/v1/messages ...")
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read())
    text = "".join(b.get("text", "") for b in body.get("content", []))
    print(f"OK — your key works. Model replied: {text or '(empty, but auth succeeded)'}")
except urllib.error.HTTPError as exc:
    detail = exc.read().decode(errors="replace")
    if exc.code in (401, 403):
        print(f"KEY REJECTED (HTTP {exc.code}). The API key is invalid or has no access.")
        print("Generate a fresh key at https://console.anthropic.com/settings/keys and "
              "make sure the workspace has credit/billing enabled.")
    else:
        print(f"Key authenticated OK — HTTP {exc.code} is NOT an auth error "
              "(likely just the test model id). Your key is fine.")
    print("\nresponse body:\n" + detail)
    sys.exit(0 if exc.code not in (401, 403) else 1)
except Exception as exc:  # noqa: BLE001
    print(f"Could not reach the API: {exc}")
    print("This is a network/proxy issue, not necessarily a key problem.")
    sys.exit(2)
