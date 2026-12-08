"""The recheck of the sealed loop: known answers for the resampling, and agreement of the committed files."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("recompute_sealed", ROOT / "scripts" / "recompute_sealed.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)


def test_accept_rate_known_answers():
    rng = np.random.default_rng(0)
    assert rs.accept_rate(np.full(200, 0.5), rng) == 1.0          # a large gain on every seed is always accepted
    assert rs.accept_rate(np.zeros(200), rng) == 0.0              # no difference is never accepted
    assert rs.accept_rate(np.full(200, 0.5), rng, flip_signs=True) <= rs.ALPHA   # zero-mean: at most alpha


def test_committed_artefacts_have_the_hashes_in_the_ledger():
    out = ROOT / "results" / "sealed"
    ledger = [json.loads(line) for line in (out / "ledger_with_vault_heldout.jsonl").read_text().splitlines()]
    decided = [e["data"]["candidate"] for e in ledger if e["type"] in ("accept", "reject")]
    have = {hashlib.sha256(p.read_bytes()).hexdigest() for p in [out / "baseline.json", *out.glob("iterations/*/candidate.json")]}
    assert len(decided) == 11 and set(decided) <= have


def test_recheck_agrees_with_the_audit():
    out = ROOT / "results" / "sealed"
    recheck, audit = json.loads((out / "recheck.json").read_text()), json.loads((out / "audit.json").read_text())
    assert recheck["largest_difference_from_audit_json"] < 1e-9
    assert [r["fresh_gain_vs_incumbent"] for r in recheck["decisions"]] == [r["fresh_gain_vs_incumbent"] for r in audit["decisions"]]
    assert all(r["accept_rate_at_40_seeds_if_gain_were_zero"] <= recheck["alpha"] for r in recheck["decisions"])
