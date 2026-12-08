"""Remove account, login and machine identifiers from recorded transcripts and ledgers.

    python -m agent_runs.scrub results            # rewrite files in place
    python -m agent_runs.scrub --check results    # exit 1 and list files that still need scrubbing

Kept: prompts, tool calls, tool results, model names, token and cost counts, timestamps.
Removed: the CLI's rate-limit status events, the login expiry date, session / request / account ids, the
signature blobs on thinking blocks, e-mail addresses, home directories and the per-session temporary path.
API message and tool-call ids are replaced by per-file serial numbers (`msg_0001`, `toolu_0001`), one to one, so
calls still link to their results and distinct messages can still be counted.

Every rule is a pattern; this file holds no real identifier.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

DROP_LINE = re.compile(r'"type":\s*"rate_limit_event"')
RULES = [
    (re.compile(r'"credential_expires_at":\s*"[^"]*"'), '"credential_expires_at": "REDACTED"'),
    (re.compile(r'"(session_id|uuid|request_id|account_uuid|organization_uuid|signature)":\s*"[^"]*"'),
     r'"\1": "REDACTED"'),
    (re.compile(r"(?:/private)?/tmp/claude-\d+/s/\d+/scratchpad"), "/WORK"),   # uid and session number in the path
    (re.compile(r"/(?:Users|home)/[^/\s\"'\\]+"), "~"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "EMAIL"),
]
API_ID = re.compile(r"\b(msg|toolu|req)_[0-9A-Za-z]{16,}\b")
# Must not survive scrubbing: account status fields, API keys and tokens, per-user paths.
FORBIDDEN = re.compile(r"rate_limit_info|resetsAt|overageStatus|unifiedWindows|sk-ant-[\w-]+|Bearer\s+[\w.-]{20,}"
                       r"|/tmp/claude-\d+|/Users/|/home/\w")


def scrub(text: str) -> str:
    text = "".join(line for line in text.splitlines(keepends=True) if not DROP_LINE.search(line))
    for pattern, repl in RULES:
        text = pattern.sub(repl, text)
    serial: dict[str, str] = {}

    def number(m):
        kind = m.group(1)
        return serial.setdefault(m.group(0), f"{kind}_{sum(v.startswith(kind) for v in serial.values()) + 1:04d}")

    return API_ID.sub(number, text)


def problems(text: str) -> list[str]:
    """Why a text is not clean: empty when scrubbing would change nothing and no forbidden pattern is left."""
    out = ["scrub() would change it"] if scrub(text) != text else []
    return out + sorted({f"forbidden pattern {m.group(0)[:24]!r}" for m in FORBIDDEN.finditer(text)})


def _files(paths):
    for p in map(Path, paths):
        yield from (sorted(f for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p])


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    check = "--check" in args
    bad = 0
    for f in _files(a for a in args if a != "--check"):
        try:
            text = f.read_text()
        except UnicodeDecodeError:
            continue
        if check:
            for why in problems(text):
                bad += 1
                print(f"{f}: {why}")
        elif (new := scrub(text)) != text:
            f.write_text(new)
            print(f"scrubbed {f}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
