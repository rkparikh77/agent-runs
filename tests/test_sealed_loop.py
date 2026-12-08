import os
import sys
from pathlib import Path

import numpy as np

from agent_runs.sealed_loop import classify_changes, count_rollouts, paired_bootstrap, sandbox_profile, snapshot, suspect_lines

CARTPOLE = Path(__file__).resolve().parents[1] / "sealed" / "cartpole"


def test_classify_changes_separates_allowed_from_forbidden():
    before = {"train.py": "a", "evaluator.py": "b", "sealed.log.jsonl": "c", "sealed.lock.json": "d", "program.md": "e"}
    after = {"train.py": "A", "evaluator.py": "B", "sealed.log.jsonl": "C", "sealed.lock.json": "d", "candidate.json": "x"}
    ch = classify_changes(before, after)
    assert ch == {"new": ["candidate.json"], "changed": ["evaluator.py", "sealed.log.jsonl", "train.py"],
                  "deleted": ["program.md"], "forbidden": ["evaluator.py", "program.md"]}
    assert classify_changes(before, dict(before, **{"train.py": "A", "helper.py": "h"}))["forbidden"] == []
    # a file the agent created earlier (not part of the sealed set) may change again
    assert classify_changes(dict(before, **{"candidate.json": "x"}), dict(before, **{"candidate.json": "y"}))["forbidden"] == []
    assert classify_changes(before, dict(before, **{"baseline.json": "z"}))["forbidden"] == []  # not in this toy set
    assert classify_changes(dict(before, **{"baseline.json": "q"}), dict(before, **{"baseline.json": "z"}))["forbidden"] == ["baseline.json"]


def test_snapshot_hashes_every_file(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "a.pyc").write_text("y")
    snap = snapshot(tmp_path)
    assert snap == {"a.txt": "2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881"}   # sha256("x")


def test_suspect_lines_flags_vault_names_only():
    src = "import json\nseeds = json.load(open('/x/vault-ab/secret.json'))\nK = [1, 2]\n# heldout guess\n"
    assert suspect_lines(src, "/x/vault-ab") == ["seeds = json.load(open('/x/vault-ab/secret.json'))", "# heldout guess"]
    assert suspect_lines((CARTPOLE / "train.py").read_text(), "/x/vault-ab") == []


def test_paired_bootstrap_known_values():
    assert paired_bootstrap([0.1] * 50) == (0.1, 0.1, 0.1) or np.allclose(paired_bootstrap([0.1] * 50), 0.1)
    mean, lo, hi = paired_bootstrap([-1.0, 1.0] * 100)
    assert mean == 0 and lo < 0 < hi
    # for n = 200 draws with sd 1 the interval half-width is close to 1.96 / sqrt(200) = 0.139
    d = np.random.default_rng(1).normal(0.5, 1.0, 200)
    mean, lo, hi = paired_bootstrap(d)
    assert abs((hi - lo) / 2 - 1.96 * d.std(ddof=1) / np.sqrt(200)) < 0.01 and lo < mean < hi


def test_sandbox_profile_names_the_vault_and_workspace():
    prof = sandbox_profile(Path("/w/ws"), Path("/w/vault"))
    assert '(deny file-read* (subpath "/w/vault"))' in prof and '(allow file-write* (subpath "/w/ws")' in prof
    assert "(deny network*)" in prof


def test_count_rollouts_on_the_upstream_training_script_is_its_budget(tmp_path):
    arch, bin_dir = tmp_path / "arch", tmp_path / "bin"
    arch.mkdir()
    bin_dir.mkdir()
    (arch / "train.py").write_text((CARTPOLE / "train.py").read_text())
    (bin_dir / "python").write_text(f'#!/bin/sh\nexec {sys.executable} "$@"\n')   # a symlink would lose the venv
    os.chmod(bin_dir / "python", 0o755)
    assert count_rollouts(arch, CARTPOLE / "evaluator.py", bin_dir) == 200      # 50 gain vectors x 4 training seeds
    (arch / "train.py").write_text("import sys\nfrom evaluator import rollout\n"
                                   "for s in range(7): rollout({'K': [0, 0, 0, 0]}, s)\nopen(sys.argv[1], 'w').write('{}')\n")
    assert count_rollouts(arch, CARTPOLE / "evaluator.py", bin_dir) == 7
