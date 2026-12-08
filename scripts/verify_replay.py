"""Check the record-and-replay scoring against the CLI's own transcripts. Needs no LLM.

    PYTHONPATH=src python scripts/verify_replay.py            # every committed episode

For each episode the calls in the suite's live audit log are replayed through the suite's unmodified
`run_episode`, and every value a replayed tool returns is compared with the result the model was shown in the
live run, as recorded by the CLI in `transcripts/`. The audit comparison in `run_bench score` checks outcomes and
simulated time only; this checks the returned states themselves, exactly (floats included).
It also checks that the transcript lists the same calls in the same order as the audit log, that only the 8
suite tools were offered and used, and that the scored answer is the one in the model's final message.
"""
import base64
import json
import sys
from pathlib import Path

from mujoco_agent_bench import run_episode

from agent_runs.bridge import TASK_BY_NAME, read_calls
from agent_runs.claude_cli import parse_answer
from agent_runs.run_bench import ALLOWED

ROOT = Path(__file__).resolve().parents[1]


def transcript_calls(path):
    """(tools offered, [(tool name, input, result shown to the model)] in the order results came back, final text)."""
    events = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    offered = next(e["tools"] for e in events if e.get("subtype") == "init")
    uses, calls, texts = {}, [], []
    for e in events:
        for b in (e.get("message") or {}).get("content") or []:
            if b.get("type") == "tool_use":
                uses[b["id"]] = (b["name"], b["input"])
            elif b.get("type") == "text":
                texts.append(b["text"])
            elif b.get("type") == "tool_result":
                calls.append((*uses[b["tool_use_id"]], e["tool_use_result"]))
    final = next((e["result"] for e in reversed(events) if e.get("type") == "result" and isinstance(e.get("result"), str)),
                 texts[-1] if texts else None)
    return offered, calls, final


def same(replayed: dict, shown) -> bool:
    if "error" in replayed:   # the CLI shows a refused call as text, with or without the MCP envelope
        return replayed["error"] in (shown if isinstance(shown, str) else str(shown.get("content")))
    if "image_png" in replayed:
        return base64.b64decode(shown["content"][0]["source"]["data"]) == replayed["image_png"]
    return isinstance(shown, dict) and shown.get("structuredContent") == replayed


def check_episode(agent: str, task: str, seed: int) -> list[str]:
    """Problems found in one episode (empty when everything matches)."""
    base = ROOT / "results" / "bench" / agent
    offered, shown, final = transcript_calls(base / "transcripts" / f"{task}_{seed}.jsonl")
    calls = read_calls(str(base / "audit_live" / f"{task}_{seed}.jsonl"))
    recorded = next(e for e in map(json.loads, (base / "episodes.jsonl").read_text().splitlines())
                    if (e["task"], e["seed"]) == (task, seed))
    out = []
    if sorted(offered) != sorted(ALLOWED):
        out.append(f"tools offered were {offered}")
    # the audit log also holds the defaults of arguments the model left out, so the model's input is a subset
    if len(calls) != len(shown) or any(c["tool"] != n.removeprefix("mcp__bench__") or not i.items() <= c["args"].items()
                                       for c, (n, i, _) in zip(calls, shown)):
        out.append("transcript and audit log list different calls")
    if parse_answer(final) != recorded["answer"]:
        out.append(f"answer {recorded['answer']} is not the one in the final message")
    got = []

    def agent_fn(brief, tools):
        got.extend(tools.call(c["tool"], **c["args"]) for c in calls)
        return recorded["answer"]

    run_episode(TASK_BY_NAME[task], seed, agent_fn)
    bad = [i for i, (g, (_, _, s)) in enumerate(zip(got, shown)) if not same(g, s)]
    if bad or len(got) != len(shown):
        out.append(f"{len(bad)} of {len(shown)} replayed results differ from the transcript (first: call {bad[:1]})")
    return out


def main() -> int:
    n = n_calls = failed = 0
    for ep_file in sorted((ROOT / "results" / "bench").glob("*/episodes.jsonl")):
        for e in map(json.loads, ep_file.read_text().splitlines()):
            problems = check_episode(e["agent"], e["task"], e["seed"])
            n, n_calls, failed = n + 1, n_calls + e["n_calls"], failed + bool(problems)
            for p in problems:
                print(f"{e['agent']} {e['task']} seed {e['seed']}: {p}")
    print(f"{n - failed} of {n} episodes: every replayed tool result equals the one in the transcript ({n_calls} calls)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
