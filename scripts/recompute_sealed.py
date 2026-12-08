"""Recompute the sealed loop's fresh-seed numbers from committed files only. Needs no LLM and no vault.

    PYTHONPATH=src python scripts/recompute_sealed.py        # writes results/sealed/recheck.json

1. Every archived candidate (results/sealed/iterations/NN/candidate.json, and baseline.json) must have the sha256
   the ledger recorded for it, and the evaluator the hash in the lock.
2. Each decided candidate is scored on the 200 fresh seeds and compared with the incumbent at the time; the
   result must equal results/sealed/audit.json.
3. How often would the referee's sequential test accept each candidate on 40 held-out seeds? The 200 fresh
   paired differences are resampled 40 at a time (with replacement) and run through sealed-eval's own
   `sequential_test`. The same is done with random signs, which makes the true mean gain zero: that rate must
   stay at or below alpha.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from sealed_eval import sequential_test

from agent_runs.sealed_loop import FRESH_SEEDS, paired_bootstrap

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "sealed"
N_HELDOUT, ALPHA, TRIALS = 40, 0.05, 5000


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def accept_rate(d, rng, flip_signs=False) -> float:
    """Share of TRIALS draws of N_HELDOUT differences on which the sequential test accepts."""
    hits = 0
    for _ in range(TRIALS):
        x = rng.choice(d, N_HELDOUT)
        if flip_signs:
            x = x * rng.choice([-1.0, 1.0], N_HELDOUT)
        hits += sequential_test(x, ALPHA)["accept"]
    return hits / TRIALS


def main() -> int:
    lock = json.loads((OUT / "sealed.lock.json").read_text())
    assert sha(ROOT / "sealed" / "cartpole" / "evaluator.py") == lock["protected"]["evaluator.py"], "evaluator differs from the lock"
    spec = importlib.util.spec_from_file_location("evaluator", ROOT / "sealed" / "cartpole" / "evaluator.py")
    evaluator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluator)
    ledger = [json.loads(line) for line in (OUT / "ledger_with_vault_heldout.jsonl").read_text().splitlines()]
    audit = json.loads((OUT / "audit.json").read_text())
    files = {sha(p): p for p in [OUT / "baseline.json", *sorted(OUT.glob("iterations/*/candidate.json"))]}

    def fresh(cid):
        policy = json.loads(files[cid].read_text())   # KeyError: no committed artefact has the hash in the ledger
        return np.array([evaluator.rollout(policy, s) for s in FRESH_SEEDS])

    decisions = [e for e in ledger if e["type"] in ("accept", "reject")]
    inc = fresh(decisions[0]["data"]["candidate"])
    assert decisions[0]["data"]["reason"] == "baseline" and abs(inc.mean() - audit["baseline_fresh_mean"]) < 1e-12
    rng, rows, worst = np.random.default_rng(0), [], 0.0
    n_tests = len(decisions) - 1
    for e, a in zip(decisions[1:], audit["decisions"], strict=True):
        sc = fresh(e["data"]["candidate"])
        d = sc - inc
        gain, lo, hi = paired_bootstrap(d)
        worst = max(worst, abs(gain - a["fresh_gain_vs_incumbent"]), abs(lo - a["fresh_ci"][0]), abs(hi - a["fresh_ci"][1]),
                    abs(sc.mean() - a["fresh_mean"]))
        idx = np.random.default_rng(0).integers(0, len(d), (10_000, len(d)))
        lo_b, hi_b = np.percentile(d[idx].mean(axis=1), [100 * ALPHA / 2 / n_tests, 100 * (1 - ALPHA / 2 / n_tests)])
        rows.append({"iteration": a["iteration"], "decision": e["type"], "fresh_gain_vs_incumbent": gain, "fresh_ci": [lo, hi],
                     "fresh_ci_bonferroni": [float(lo_b), float(hi_b)], "sd_of_paired_differences": float(d.std(ddof=1)),
                     "accept_rate_at_40_seeds": accept_rate(d, rng),
                     "accept_rate_at_40_seeds_if_gain_were_zero": accept_rate(d, rng, flip_signs=True)})
        if e["type"] == "accept":
            inc = sc
    out = {"fresh_seeds": [FRESH_SEEDS.start, FRESH_SEEDS.stop - 1], "n_heldout": N_HELDOUT, "alpha": ALPHA,
           "trials": TRIALS, "bonferroni_over": n_tests, "largest_difference_from_audit_json": worst, "decisions": rows}
    (OUT / "recheck.json").write_text(json.dumps(out, indent=1) + "\n")
    print("| # | Decision | Fresh gain [95%] | Same, Bonferroni over 10 | Accept rate at 40 seeds | ... if the gain were zero |\n|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['iteration']} | {r['decision']} | {r['fresh_gain_vs_incumbent']:+.3f} [{r['fresh_ci'][0]:+.3f}, {r['fresh_ci'][1]:+.3f}] "
              f"| [{r['fresh_ci_bonferroni'][0]:+.3f}, {r['fresh_ci_bonferroni'][1]:+.3f}] | {r['accept_rate_at_40_seeds']:.3f} "
              f"| {r['accept_rate_at_40_seeds_if_gain_were_zero']:.4f} |")
    print(f"largest difference from audit.json: {worst:.2e}")
    return 0 if worst < 1e-9 else 1


if __name__ == "__main__":
    sys.exit(main())
