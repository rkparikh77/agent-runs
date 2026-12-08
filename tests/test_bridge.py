"""The bridge must not change what the suite does: same episode setup, same score after record-and-replay."""
import json
import sys
from pathlib import Path

import pytest
from anyio.from_thread import start_blocking_portal
from mcp import Client, StdioServerParameters
from mujoco_agent_bench import TASKS, Tools, run_episode, scripted_agent

from agent_runs.bridge import TASK_BY_NAME, audit_mismatch, brief_seed, build_episode, read_calls, replay_agent

SRC = str(Path(__file__).resolve().parents[1] / "src")


def drive_over_stdio(agent, task, seed, audit, brief):
    """Run a Python agent against the live bridge server in a subprocess (what the LLM does, without the LLM)."""
    params = StdioServerParameters(command=sys.executable, env={"PYTHONPATH": SRC},
                                   args=["-m", "agent_runs.bridge", "serve", task, str(seed), str(audit)])
    with start_blocking_portal() as portal:
        with portal.wrap_async_context_manager(Client(params)) as client:
            return agent(brief, Tools(portal, client))


@pytest.mark.parametrize("task", [t.name for t in TASKS])
def test_build_episode_gives_the_runner_s_instruction_and_start_state(task):
    seen = {}

    def capture(brief, tools):
        seen.update(brief=brief, state=tools.call("get_state"))

    run_episode(TASK_BY_NAME[task], 3, capture)
    session, instruction = build_episode(task, 3)
    assert instruction == seen["brief"]["instruction"]
    assert brief_seed(3) == seen["brief"]["seed"]
    assert session.get_state() == seen["state"]
    assert session.locked and session.limits.max_steps_per_session == TASK_BY_NAME[task].step_budget


@pytest.mark.parametrize("task", ["read_sensor", "sysid_mass", "reach", "recover"])
def test_recorded_over_stdio_then_replayed_scores_like_a_direct_run(task, tmp_path):
    seed, t = 11, TASK_BY_NAME[task]
    direct = run_episode(t, seed, scripted_agent)
    live = tmp_path / "live.jsonl"
    brief = {"name": task, "instruction": build_episode(task, seed)[1], "step_budget": t.step_budget, "seed": brief_seed(seed)}
    answer = drive_over_stdio(scripted_agent, task, seed, live, brief)
    replayed = run_episode(t, seed, replay_agent({(task, seed): (read_calls(str(live)), answer)}), str(tmp_path / "replay.jsonl"))
    assert replayed == direct                      # success, metric, steps, tool calls, interventions, final qpos
    assert direct["success"] and direct["tool_calls"] > 0
    assert audit_mismatch(str(live), str(tmp_path / "replay.jsonl")) is None


def test_refused_calls_are_replayed_and_the_logs_still_match(tmp_path):
    def agent(brief, tools):
        tools.call("reset")                        # denied while a task runs
        tools.call("no_such_tool")                 # answered by the SDK, logged by the server middleware
        tools.call("set_controls", ctrl=[99.0])    # clipped: one safety intervention
        tools.call("step", n=3)

    live = tmp_path / "live.jsonl"
    drive_over_stdio(agent, "balance", 5, live, {})
    calls = read_calls(str(live))
    assert [c["tool"] for c in calls] == ["reset", "no_such_tool", "set_controls", "step"]
    r = run_episode(TASK_BY_NAME["balance"], 5, replay_agent({("balance", 5): (calls, None)}), str(tmp_path / "replay.jsonl"))
    assert (r["tool_calls"], r["steps"], r["interventions"], r["agent_error"]) == (4, 3, 1, None)
    assert audit_mismatch(str(live), str(tmp_path / "replay.jsonl")) is None


def test_audit_mismatch_reports_a_changed_or_missing_record(tmp_path):
    rec = [{"seq": 1, "wall_time": 1.0, "event": "tool_call", "tool": "step", "args": {"n": 1}, "outcome": "ok"},
           {"seq": 2, "wall_time": 2.0, "event": "tool_call", "tool": "get_state", "args": None, "outcome": "ok"}]
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text("\n".join(map(json.dumps, rec)) + "\n")
    later = [dict(rec[0], wall_time=9.0), dict(rec[1], wall_time=9.5, args={})]
    b.write_text("\n".join(map(json.dumps, later)) + "\n")
    assert audit_mismatch(str(a), str(b)) is None             # wall time and None-vs-{} args are not differences
    b.write_text(json.dumps(dict(rec[0], outcome="rejected")) + "\n" + json.dumps(rec[1]) + "\n")
    assert audit_mismatch(str(a), str(b)) == "record 1 differs in ['outcome']"
    b.write_text(json.dumps(rec[0]) + "\n")
    assert audit_mismatch(str(a), str(b)) == "live log has 2 records, replay has 1"
