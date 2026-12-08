"""The scrubber, on synthetic values only, and a guard that the committed results are clean."""
import json
from pathlib import Path

from agent_runs.scrub import main, problems, scrub

ROOT = Path(__file__).resolve().parents[1]
MSG_A, MSG_B, TOOL = "msg_" + "A1b2" * 5, "msg_" + "Zz99" * 5, "toolu_" + "Q7q7" * 5
DIRTY = "\n".join([
    json.dumps({"type": "system", "subtype": "init", "cwd": "/private/tmp/claude-999/s/123456/scratchpad/work/tmpabc",
                "session_id": "0000-1111", "uuid": "2222-3333", "model": "some-model", "credential_expires_at": "2001-02-03T04:05:06.000Z"},
               separators=(",", ":")),
    json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "resetsAt": 1, "overageStatus": "x"}},
               separators=(",", ":")),
    json.dumps({"type": "assistant", "request_id": "req_" + "k" * 20, "message": {"id": MSG_A, "content": [
        {"type": "thinking", "thinking": "", "signature": "QUJDREVGRw=="},
        {"type": "tool_use", "id": TOOL, "name": "step", "input": {"n": 20}}], "usage": {"output_tokens": 25}}},
        separators=(",", ":")),
    json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": TOOL,
                                                           "content": "read /Users/someone/x by a.b@example.org"}]}},
               separators=(",", ":")),
    json.dumps({"type": "assistant", "message": {"id": MSG_B, "content": [{"type": "text", "text": "ANSWER: 2.5"}]}},
               separators=(",", ":")),
]) + "\n"


def test_scrub_removes_identifiers_and_keeps_the_science():
    out = scrub(DIRTY)
    events = [json.loads(line) for line in out.splitlines()]
    assert [e["type"] for e in events] == ["system", "assistant", "user", "assistant"]   # status event dropped
    init, call, result, final = events
    assert init["cwd"] == "/WORK/work/tmpabc" and init["model"] == "some-model"
    assert init["session_id"] == init["uuid"] == init["credential_expires_at"] == "REDACTED"
    assert call["request_id"] == "REDACTED" and call["message"]["content"][0]["signature"] == "REDACTED"
    assert call["message"]["content"][1]["input"] == {"n": 20} and call["message"]["usage"] == {"output_tokens": 25}
    assert result["message"]["content"][0]["content"] == "read ~/x by EMAIL"
    assert final["message"]["content"][0]["text"] == "ANSWER: 2.5"
    for secret in ("claude-999", "123456", "0000-1111", "2222-3333", "2001-02-03", "QUJDREVGRw", "someone",
                   "example.org", "resetsAt", MSG_A, MSG_B, TOOL):
        assert secret not in out


def test_api_ids_are_renumbered_one_to_one():
    events = [json.loads(line) for line in scrub(DIRTY).splitlines()]
    assert events[1]["message"]["id"] == "msg_0001" and events[3]["message"]["id"] == "msg_0002"
    assert events[1]["message"]["content"][1]["id"] == events[2]["message"]["content"][0]["tool_use_id"] == "toolu_0001"


def test_scrub_is_idempotent_and_check_reports_dirty_text():
    clean = scrub(DIRTY)
    assert scrub(clean) == clean and problems(clean) == []
    assert "scrub() would change it" in problems(DIRTY)
    assert problems('{"note": "token sk-ant-' + "x" * 12 + '"}') != []
    assert problems("path /tmp/claude-7/x") != []


def test_main_check_then_rewrite(tmp_path, capsys):
    f = tmp_path / "t.jsonl"
    f.write_text(DIRTY)
    assert main(["--check", str(tmp_path)]) == 1
    assert main([str(tmp_path)]) == 0
    assert main(["--check", str(tmp_path)]) == 0 and f.read_text() == scrub(DIRTY)


def test_committed_results_are_scrubbed():
    assert main(["--check", str(ROOT / "results")]) == 0
