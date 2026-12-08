"""Experiment 1: headless Claude on mujoco-agent-bench.

  python -m agent_runs.run_bench run   --model haiku --name claude-haiku --seeds 10 11 12 --out results/bench
  python -m agent_runs.run_bench score --names claude-haiku --seeds 10 11 12 --out results/bench

`run` makes one headless invocation per (task, seed) and records the live audit log and transcript.
`score` replays the recordings through the suite's own run_suite next to the scripted and random baselines.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mujoco_agent_bench import TASKS, random_agent, run_suite, scripted_agent, to_markdown

from .bridge import audit_mismatch, build_episode, read_calls, replay_agent
from .claude_cli import parse_answer, run_claude

# Frozen before the scored runs (see PREDICTIONS.md). The prompt is the task instruction plus ANSWER_LINE.
SYSTEM_PROMPT = "You control a physics simulation through the tools you are given. You have no other tools."
ANSWER_LINE = ("\n\nWhen you are finished, end your reply with one final line: `ANSWER: <number>` if the task asks "
               "for a number, otherwise `ANSWER: done`.")
MCP_TOOLS = ["get_model_info", "get_state", "list_scenes", "load_scene", "render", "reset", "set_controls", "step"]
ALLOWED = [f"mcp__bench__{t}" for t in MCP_TOOLS]
MAX_TURNS, TIMEOUT_S, MAX_BUDGET_USD = 100, 540, 2.0   # 540 s keeps the run inside the suite's 600 s wall budget
SRC = str(Path(__file__).resolve().parents[1])


def run_one(model: str, name: str, task: str, seed: int, out: Path, work_root: str) -> dict:
    ep = f"{task}_{seed}"
    audit = (out / name / "audit_live" / f"{ep}.jsonl").resolve()
    audit.parent.mkdir(parents=True, exist_ok=True)
    (out / name / "transcripts").mkdir(exist_ok=True)
    audit.unlink(missing_ok=True)
    cwd = tempfile.mkdtemp(dir=work_root)          # empty, opaque name, outside the repository
    cfg_dir = tempfile.mkdtemp(dir=work_root)      # the MCP config names the task and seed: keep it out of cwd
    cfg = os.path.join(cfg_dir, "mcp.json")
    with open(cfg, "w") as f:
        json.dump({"mcpServers": {"bench": {"command": sys.executable, "env": {"PYTHONPATH": SRC},
                                            "args": ["-m", "agent_runs.bridge", "serve", task, str(seed), str(audit)]}}}, f)
    instruction = build_episode(task, seed)[1]
    s = run_claude(instruction + ANSWER_LINE, model=model, cwd=cwd, system_prompt=SYSTEM_PROMPT, tools="",
                   allowed=ALLOWED, mcp_config=cfg, transcript_path=str(out / name / "transcripts" / f"{ep}.jsonl"),
                   ledger_path=str(out / "invocations.jsonl"), label=f"bench/{name}/{ep}",
                   max_turns=MAX_TURNS, timeout_s=TIMEOUT_S, max_budget_usd=MAX_BUDGET_USD)
    offered = sorted(s.pop("tools_offered") or [])
    s.update(task=task, seed=seed, agent=name, answer=parse_answer(s["final_text"]),
             isolation_ok=offered == sorted(ALLOWED), tools_offered=offered,
             n_calls=len(read_calls(str(audit))) if audit.exists() else 0)
    return s


def cmd_run(a) -> int:
    out = Path(a.out)
    (out / a.name).mkdir(parents=True, exist_ok=True)
    ep_path = out / a.name / "episodes.jsonl"
    done = set()
    if ep_path.exists():
        done = {(e["task"], e["seed"]) for e in map(json.loads, ep_path.read_text().splitlines())}
    todo = [(t.name, s) for t in TASKS if not a.tasks or t.name in a.tasks for s in a.seeds if (t.name, s) not in done]
    stop = False

    def job(ts):
        nonlocal stop
        if stop:
            return
        s = run_one(a.model, a.name, ts[0], ts[1], out, a.work_root)
        if s["n_calls"] == 0 and not s["rate_limited"] and s["terminal"] != "success":
            s = run_one(a.model, a.name, ts[0], ts[1], out, a.work_root)   # infrastructure failure: one rerun
            s["rerun"] = True
        if s["rate_limited"]:
            stop = True      # do not record: the episode was not run
            return
        with open(ep_path, "a") as f:
            f.write(json.dumps(s) + "\n")
        print(f"{s['agent']} {s['task']} seed {s['seed']}: {s['n_calls']} calls, {s['num_turns']} turns, "
              f"{s['wall_s']} s, {s['terminal']}{' TIMEOUT' if s['timed_out'] else ''}, answer {s['answer']}", flush=True)

    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(job, todo))
    if stop:
        print("STOPPED: the CLI reported a rate limit", flush=True)
    return 3 if stop else 0


def load_recordings(out: Path, name: str, seeds) -> dict:
    eps = {(e["task"], e["seed"]): e for e in map(json.loads, (out / name / "episodes.jsonl").read_text().splitlines())}
    rec = {}
    for t in TASKS:
        for s in seeds:
            audit = out / name / "audit_live" / f"{t.name}_{s}.jsonl"
            rec[(t.name, s)] = (read_calls(str(audit)) if audit.exists() else [], eps[(t.name, s)]["answer"])
    return rec


def cmd_score(a) -> int:
    out = Path(a.out)
    agents = {"random": random_agent, "scripted": scripted_agent}
    agents.update({n: replay_agent(load_recordings(out, n, a.seeds)) for n in a.names})
    # a fresh directory every time: the suite opens audit files in append mode, so a reused one would double up
    replay_dir = Path(tempfile.mkdtemp(prefix="audit_replay_"))
    results = run_suite(agents, TASKS, a.seeds, audit_dir=str(replay_dir))
    mismatches = {}
    for n in a.names:
        for t in TASKS:
            for s in a.seeds:
                live = out / n / "audit_live" / f"{t.name}_{s}.jsonl"
                if live.exists():
                    m = audit_mismatch(str(live), str(replay_dir / f"{n}_{t.name}_{s}.jsonl"))
                    if m:
                        mismatches[f"{n}/{t.name}/{s}"] = m
    results["seeds"], results["replay_mismatches"] = list(a.seeds), mismatches
    tag = "_".join(map(str, a.seeds))
    with open(out / f"results_seeds_{tag}.json", "w") as f:   # infinite scores become null, as in the suite's CLI
        json.dump(json.loads(json.dumps(results), parse_constant=lambda _: None), f, indent=1, allow_nan=False)
    table = to_markdown(results)
    (out / f"results_seeds_{tag}.md").write_text(table)
    print(table)
    print("replay mismatches:", mismatches or "none")
    return 1 if mismatches else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", required=True)
    r.add_argument("--name", required=True)
    r.add_argument("--tasks", nargs="*")
    r.add_argument("--workers", type=int, default=1)
    r.add_argument("--work-root", required=True, help="directory outside the repository for the agents' empty cwds")
    s = sub.add_parser("score")
    s.add_argument("--names", nargs="+", required=True)
    for q in (r, s):
        q.add_argument("--seeds", nargs="+", type=int, required=True)
        q.add_argument("--out", default="results/bench")
    a = p.parse_args(argv)
    return cmd_run(a) if a.cmd == "run" else cmd_score(a)


if __name__ == "__main__":
    sys.exit(main())
