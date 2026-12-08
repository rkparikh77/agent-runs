"""Bridge between an external MCP client (an LLM) and mujoco-agent-bench's in-process runner.

The suite's `run_episode` builds the task, hands an in-process tool handle to a Python agent function and
scores. An LLM driving the server over stdio is a separate process, so the bridge works in two steps:

  1. live:   `python -m agent_runs.bridge serve TASK SEED AUDIT` is a stdio MCP server whose session is set up
             with the same lines as `run_episode` (same limits, same `task.setup`, same lock). The suite's audit
             log records every tool call the LLM makes.
  2. replay: `replay_agent` feeds the recorded calls, in order, to the unmodified `run_episode` / `run_suite`,
             which scores with the suite's own scorers. `audit_mismatch` then checks that the replayed audit log
             equals the live one (everything except wall-clock time), so a replay that diverged is never scored.

The LLM is given the instruction text only. The brief's `seed` (a public hash of the setup seed) is not passed on.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from mujoco_agent_bench import TASKS, Limits, SimSession, build_server

TASK_BY_NAME = {t.name: t for t in TASKS}


def build_episode(task_name: str, seed: int, audit_path: str | None = None):
    """Session and instruction for one episode. Mirrors the setup lines of mujoco_agent_bench.runner.run_episode;
    tests/test_bridge.py checks that the instruction and the initial state are the same as the runner's."""
    task = TASK_BY_NAME[task_name]
    session = SimSession("sandbox", limits=Limits(max_steps_per_session=task.step_budget, max_wall_seconds=600.0),
                         audit_path=audit_path)
    ctx = task.setup(session, np.random.default_rng(seed))
    ctx.setdefault("max_interventions", task.max_interventions)
    session.locked, session.trace = True, []
    return session, task.instruction.format(**ctx)


def brief_seed(seed: int) -> int:
    """The per-episode integer the runner puts in the brief (same expression as in run_episode). Used only to
    tell the replay agent which recording belongs to the episode; it is never shown to the LLM."""
    return int(np.random.SeedSequence([seed, 0xA6E27]).generate_state(1)[0])


def read_calls(audit_path: str) -> list[dict]:
    """Tool calls from a suite audit log, in the order the server ran them."""
    with open(audit_path) as f:
        records = [json.loads(line) for line in f if line.strip()]
    return [{"tool": r["tool"], "args": r["args"] or {}} for r in records if r["event"] == "tool_call"]


def replay_agent(recordings: dict):
    """Agent function for run_suite. recordings maps (task name, setup seed) -> (calls, answer)."""
    by_brief = {(task, brief_seed(seed)): rec for (task, seed), rec in recordings.items()}

    def agent(brief: dict, tools):
        calls, answer = by_brief[(brief["name"], brief["seed"])]
        for c in calls:
            try:
                tools.call(c["tool"], **c["args"])
            except Exception:   # a call the server refused live is refused again; keep replaying
                pass
        return answer

    return agent


def _comparable(path: str) -> list[dict]:
    out = []
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            r.pop("wall_time", None)
            if r.get("event") == "tool_call":
                r["args"] = r["args"] or {}
            out.append(r)
    return out


def audit_mismatch(live_path: str, replay_path: str) -> str | None:
    """None when the two audit logs are the same apart from wall-clock time, else a description of the first
    difference."""
    live, replay = _comparable(live_path), _comparable(replay_path)
    for i, (a, b) in enumerate(zip(live, replay)):
        if a != b:
            keys = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            return f"record {i + 1} differs in {keys}"
    if len(live) != len(replay):
        return f"live log has {len(live)} records, replay has {len(replay)}"
    return None


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] != "serve":
        sys.exit("usage: python -m agent_runs.bridge serve TASK SEED AUDIT_PATH")
    build_server(build_episode(sys.argv[2], int(sys.argv[3]), sys.argv[4])[0]).run("stdio")
