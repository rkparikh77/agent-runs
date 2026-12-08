"""Run the Claude Code CLI headless (`claude -p`) as a restricted agent and keep its transcript.

Every invocation is appended to an invocation ledger so the total number of calls is counted on disk.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
from pathlib import Path

from .scrub import scrub

HOME = str(Path.home())


def clean_env(path_prefix: str = "") -> dict:
    """Environment for the child CLI: nothing inherited from a parent Claude session, and no API-key variables.
    The CLI then signs in with the subscription login it already has."""
    path = "/usr/bin:/bin:" + os.path.dirname(_claude_path())
    return {"HOME": HOME, "USER": os.environ.get("USER", ""), "PATH": (path_prefix + ":" if path_prefix else "") + path,
            "TMPDIR": os.environ.get("TMPDIR", "/tmp")}


def _claude_path() -> str:
    for d in os.environ.get("PATH", "").split(":") + [HOME + "/.local/bin"]:
        if os.access(os.path.join(d, "claude"), os.X_OK):
            return os.path.join(d, "claude")
    raise FileNotFoundError("claude CLI not found")


def redact(text: str) -> str:
    """Scrub a transcript or log before it is written: this machine's home path and user name, then every
    pattern in agent_runs.scrub (account status events, login expiry, ids, e-mail addresses, temporary paths)."""
    text = text.replace(HOME, "~")
    user = os.path.basename(HOME)
    if user:
        text = text.replace(user, "USER")
    return scrub(text)


def parse_answer(text: str | None):
    """The number on the last `ANSWER: <number>` line of the final reply, or None."""
    found = re.findall(r"ANSWER:\s*\**\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)", text or "")
    return float(found[-1]) if found else None


def is_rate_limited(result: dict | None, events: list[dict]) -> bool:
    """True when the CLI reported that the subscription limit was hit (the whole run must stop)."""
    if result and result.get("api_error_status") == 429:
        return True
    if result and result.get("is_error") and re.search(r"rate.?limit|usage limit|limit reached", str(result.get("result", "")), re.I):
        return True
    return any(e.get("type") == "rate_limit_event" and e.get("rate_limit_info", {}).get("status") == "rejected"
               for e in events)


def run_claude(prompt: str, *, model: str, cwd: str, system_prompt: str, tools: str, allowed: list[str],
               transcript_path: str, ledger_path: str, label: str, mcp_config: str | None = None,
               max_turns: int = 100, timeout_s: float = 540, max_budget_usd: float = 2.0,
               path_prefix: str = "", restricted: bool = True) -> dict:
    """One headless invocation. Returns a summary; the full stream-json transcript (redacted) goes to
    transcript_path. `tools` is the list of built-in tools ("" for none); `allowed` is what may run without a
    prompt. With --permission-prompts none everything else is denied."""
    cmd = [_claude_path(), "-p", prompt, "--model", model, "--system-prompt", system_prompt,
           "--tools", tools, "--allowedTools", ",".join(allowed), "--permission-prompts", "none",
           "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
           "--max-turns", str(max_turns), "--max-budget-usd", str(max_budget_usd),
           "--output-format", "stream-json", "--verbose"]
    if restricted:
        cmd.append("--restricted")
    if mcp_config:
        cmd += ["--mcp-config", mcp_config]
    started, t0 = time.strftime("%Y-%m-%dT%H:%M:%S"), time.monotonic()
    proc = subprocess.Popen(cmd, cwd=cwd, env=clean_env(path_prefix), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    timed_out = False
    try:
        out, err = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(proc.pid, signal.SIGTERM)   # the CLI and the MCP server it started
        try:
            out, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            out, err = proc.communicate()
    wall = time.monotonic() - t0
    events = []
    for line in out.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    Path(transcript_path).write_text(redact(out))
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    texts = [b["text"] for e in events if e.get("type") == "assistant"
             for b in e["message"].get("content", []) if b.get("type") == "text"]
    summary = {
        "label": label, "started": started, "wall_s": round(wall, 1), "model_alias": model,
        "model": init.get("model"), "cli_version": init.get("claude_code_version"),
        "tools_offered": init.get("tools"), "mcp_servers": init.get("mcp_servers"),
        "timed_out": timed_out, "exit_code": proc.returncode,
        "terminal": (result or {}).get("subtype"), "num_turns": (result or {}).get("num_turns"),
        "cost_usd": (result or {}).get("total_cost_usd"), "usage": (result or {}).get("usage") and {
            k: result["usage"].get(k) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                                "cache_creation_input_tokens")},
        "model_usage": {m: {k: u.get(k) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens",
                                                   "cacheCreationInputTokens", "costUSD")}
                        for m, u in ((result or {}).get("modelUsage") or {}).items()},
        "permission_denials": (result or {}).get("permission_denials", []),
        "rate_limited": is_rate_limited(result, events),
        "final_text": (result or {}).get("result") if result and isinstance(result.get("result"), str)
        else (texts[-1] if texts else None),
        "stderr_tail": redact(err[-300:]) if proc.returncode else "",
    }
    with open(ledger_path, "a") as f:
        f.write(json.dumps({k: v for k, v in summary.items() if k not in ("final_text", "tools_offered")}) + "\n")
    return summary
