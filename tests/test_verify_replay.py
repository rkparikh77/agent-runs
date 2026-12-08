"""The committed transcripts, audit logs and scores agree: replaying the audit log reproduces every tool result."""
import importlib.util
import json
import platform
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verify_replay", ROOT / "scripts" / "verify_replay.py")
vr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vr)


@pytest.mark.skipif((sys.platform, platform.machine()) != ("darwin", "arm64"),
                    reason="exact float equality is only expected on the platform the runs were recorded on")
def test_every_committed_episode_replays_to_the_recorded_tool_results():
    episodes = [json.loads(line) for f in sorted((ROOT / "results" / "bench").glob("*/episodes.jsonl"))
                for line in f.read_text().splitlines()]
    assert len(episodes) == 56
    assert {(e["agent"], e["task"], e["seed"]): vr.check_episode(e["agent"], e["task"], e["seed"]) for e in episodes} \
        == {(e["agent"], e["task"], e["seed"]): [] for e in episodes}


def test_a_changed_state_or_error_is_noticed():
    state = {"time": 0.1, "qpos": [0.25, -0.5]}
    assert vr.same(state, {"structuredContent": {"time": 0.1, "qpos": [0.25, -0.5]}})
    assert not vr.same(state, {"structuredContent": {"time": 0.1, "qpos": [0.25, -0.5000001]}})
    assert vr.same({"error": "'reset' is disabled"}, {"content": "Error: Error executing tool reset: 'reset' is disabled"})
    assert not vr.same({"error": "'reset' is disabled"}, {"structuredContent": state})
