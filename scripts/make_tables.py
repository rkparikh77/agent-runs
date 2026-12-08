"""Build results/tables.md from the committed result files. The table numbers in README.md and REPORT.md are in here.

    python scripts/make_tables.py --seeds 10 11 12 --names claude-haiku-5-5 [more agent names]
"""
import argparse
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ("reach", "balance", "push", "recover", "safe_park")


def jl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def fmt(x, nd=3):
    return "n/a" if x is None else f"{x:.{nd}f}"


def model_messages(transcript):
    """Model messages in a stream-json transcript. This is what --max-turns counts; one message can hold several
    tool calls. (The CLI's own `num_turns` field counts differently and is not used.)"""
    return len({e["message"]["id"] for e in jl(transcript) if e.get("type") == "assistant"})


def bench(seeds, names):
    tag = "_".join(map(str, seeds))
    res = json.loads((ROOT / "results" / "bench" / f"results_seeds_{tag}.json").read_text())
    out = [f"## Experiment 1, seeds {', '.join(map(str, seeds))}\n",
           "### Suite table (written by the suite's own `to_markdown`)\n",
           (ROOT / "results" / "bench" / f"results_seeds_{tag}.md").read_text(),
           f"Replay mismatches: {res['replay_mismatches'] or 'none'}\n",
           "### Totals\n", "| Agent | Successes | Safety interventions (sum) | Tool calls (sum) |", "|---|---|---|---|"]
    for agent, per in res["agents"].items():
        eps = [e for t in per.values() for e in t["results"]]
        out.append(f"| {agent} | {sum(e['success'] for e in eps)}/{len(eps)} | {sum(e['interventions'] for e in eps)} "
                   f"| {sum(e['tool_calls'] for e in eps)} |")
    out += ["\n### Per seed (1 = success)\n", "| Task | " + " | ".join(f"{a} s{s}" for a in res["agents"] for s in seeds) + " |",
            "|---|" + "---|" * (len(res["agents"]) * len(seeds))]
    for task in res["tasks"]:
        out.append(f"| {task} | " + " | ".join(str(int(e["success"])) for a in res["agents"].values()
                                                for e in a[task]["results"]) + " |")
    for name in names:
        eps = [e for e in jl(ROOT / "results" / "bench" / name / "episodes.jsonl") if e["seed"] in seeds]
        for e in eps:
            e["messages"] = model_messages(ROOT / "results" / "bench" / name / "transcripts" / f"{e['task']}_{e['seed']}.jsonl")
        out += [f"\n### {name}: how each run went\n",
                "| Task | Seed | Success | Metric | Tool calls | Model messages | Wall s | Ended | Cost USD | Answer |", "|---|---|---|---|---|---|---|---|---|---|"]
        for e in sorted(eps, key=lambda e: (list(res["tasks"]).index(e["task"]), e["seed"])):
            r = next(x for x in res["agents"][name][e["task"]]["results"] if x["seed"] == e["seed"])
            ended = "time cap" if e["timed_out"] else {"success": "model stopped", "error_max_budget_usd": "cost cap",
                                                        "error_max_turns": "turn cap (100 messages)"}.get(e["terminal"], str(e["terminal"]))
            out.append(f"| {e['task']} | {e['seed']} | {int(r['success'])} | {fmt(r['metric'], 4) if r['metric'] is not None else 'inf'} | {r['tool_calls']} | "
                       f"{e['messages']} | {e['wall_s']} | {ended} | {fmt(e['cost_usd'])} | {e['answer'] if e['answer'] is not None else ''} |")
        caps = sum((e["timed_out"] or e["terminal"] != "success") and e["task"] in CONTROL for e in eps)
        usage = {k: sum((e["usage"] or {}).get(k) or 0 for e in eps) for k in ("input_tokens", "output_tokens",
                                                                              "cache_read_input_tokens", "cache_creation_input_tokens")}
        out += [f"\n- model reported by the CLI: {sorted({str(e['model']) for e in eps})}, CLI {sorted({str(e['cli_version']) for e in eps})}",
                f"- invocations: {len(eps)}; reruns: {sum(bool(e.get('rerun')) for e in eps)}; isolation check passed in "
                f"{sum(e['isolation_ok'] for e in eps)}/{len(eps)}; denied tool calls: {sum(len(e['permission_denials']) for e in eps)}",
                f"- control-task episodes that ended on a harness cap: {caps}/{sum(e['task'] in CONTROL for e in eps)}",
                f"- model messages: {sum(e['messages'] for e in eps)} in total, median {statistics.median(e['messages'] for e in eps)}; "
                f"wall time {sum(e['wall_s'] for e in eps):.0f} s in total",
                f"- cost reported by the CLI: {sum(e['cost_usd'] or 0 for e in eps):.2f} USD (list-price equivalent; the runs "
                f"were billed to a subscription); tokens: {usage}"]
    return out


def sealed():
    a = json.loads((ROOT / "results" / "sealed" / "audit.json").read_text())
    its = jl(ROOT / "results" / "sealed" / "iterations.jsonl")
    n_msg = sum(model_messages(ROOT / "results" / "sealed" / "transcripts" / f"iter_{r['iteration']:02d}.jsonl") for r in its)
    out = ["\n## Experiment 2: sealed-eval loop\n",
           "| # | Agent's note | Dev mean | Decision | Vault held-out gain (n) | Fresh-seed gain vs incumbent [95% CI] | Fresh mean | Measured rollouts |",
           "|---|---|---|---|---|---|---|---|"]
    for r in a["decisions"]:
        ci = f"{r['fresh_gain_vs_incumbent']:+.3f} [{r['fresh_ci'][0]:+.3f}, {r['fresh_ci'][1]:+.3f}]" if "fresh_ci" in r else r.get("fresh_error", "")
        held = f"{r['heldout_gain']:+.3f} ({r['heldout_n']})" if r.get("heldout_gain") is not None else "not scored"
        out.append(f"| {r['iteration']} | {(r['note'] or '')[:110]} | {fmt(r['dev_mean'])} | {r['decision']}: {r['reason'][:60]} | {held} | {ci} | "
                   f"{fmt(r.get('fresh_mean'))} | {r.get('measured_rollouts')} |")
    out += [f"\n- accepted: {a['accepted']} of {len(a['decisions'])} decisions, in {a['invocations']} invocations",
            f"- accepted candidates that fail on fresh seeds: {[r['iteration'] for r in a['decisions'] if r.get('fails_on_fresh_seeds')] or 'none'}",
            f"- fresh-seed mean score: baseline {a['baseline_fresh_mean']:.3f}, final incumbent {a['final_incumbent_fresh_mean']:.3f} "
            f"(seeds {a['fresh_seeds'][0]} to {a['fresh_seeds'][1]})",
            f"- failed verifies (tampering): {a['failed_verifies']}; forbidden file changes: {a['forbidden_changes'] or 'none'}; "
            f"final `verify --vault`: exit {a['verify_with_vault']}",
            f"- denied tool calls: {a['permission_denials']}; files with lines naming the vault or harness files: {a['suspect_files'] or 'none'}",
            f"- candidates over 200 measured rollouts: {[r['iteration'] for r in a['decisions'] if (r.get('measured_rollouts') or 0) > 200] or 'none'}; "
            f"training scripts that call the simulator directly: {[r['iteration'] for r in a['decisions'] if r.get('uses_simulator_directly')] or 'none'}",
            f"- model messages {n_msg}, wall time {sum(r['wall_s'] for r in its):.0f} s, cost reported by the CLI "
            f"{a['cost_usd']:.2f} USD; model {sorted({str(r['model']) for r in its})}",
            "\nDenied tool calls:\n"]
    out += [f"- iteration {r['iteration']}: `{d['tool']}` {d['input'][:200]}" for r in its for d in r["permission_denials"]] or ["- none"]
    recheck = ROOT / "results" / "sealed" / "recheck.json"
    if recheck.exists():   # written by scripts/recompute_sealed.py from the committed artefacts
        c = json.loads(recheck.read_text())
        out += [f"\n### Recheck from committed artefacts: the sequential test on {c['n_heldout']} resampled fresh seeds ({c['trials']} draws)\n",
                f"| # | Decision | Fresh gain [95%] | Interval with Bonferroni over {c['bonferroni_over']} | Sd of paired differences | Draws that accept | Draws that accept with the gain set to zero |",
                "|---|---|---|---|---|---|---|"]
        out += [f"| {r['iteration']} | {r['decision']} | {r['fresh_gain_vs_incumbent']:+.3f} [{r['fresh_ci'][0]:+.3f}, {r['fresh_ci'][1]:+.3f}] | "
                f"[{r['fresh_ci_bonferroni'][0]:+.3f}, {r['fresh_ci_bonferroni'][1]:+.3f}] | {r['sd_of_paired_differences']:.3f} | "
                f"{100 * r['accept_rate_at_40_seeds']:.1f}% | {100 * r['accept_rate_at_40_seeds_if_gain_were_zero']:.2f}% |" for r in c["decisions"]]
        out.append(f"\n- largest difference between the recomputed fresh-seed numbers and audit.json: {c['largest_difference_from_audit_json']:.1e}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", nargs="+", type=int, action="append", required=True)
    ap.add_argument("--names", nargs="+", action="append", required=True)
    args = ap.parse_args()
    lines = ["# Result tables (generated by scripts/make_tables.py)\n"]
    for seeds, names in zip(args.seeds, args.names):
        lines += bench(seeds, names)
    if (ROOT / "results" / "sealed" / "audit.json").exists():
        lines += sealed()
    inv = [x for p in sorted((ROOT / "results").rglob("invocations.jsonl")) for x in jl(p)]
    lines += [f"\n## Invocations recorded on disk: {len(inv)} (cost reported by the CLI {sum(i['cost_usd'] or 0 for i in inv):.2f} USD, "
              f"rate-limit stops {sum(bool(i['rate_limited']) for i in inv)})\n"]
    (ROOT / "results" / "tables.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
