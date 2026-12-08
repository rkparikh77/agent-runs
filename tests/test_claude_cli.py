import os

from agent_runs.claude_cli import HOME, clean_env, is_rate_limited, parse_answer, redact


def test_parse_answer_takes_the_last_answer_line():
    assert parse_answer("I think 3.\nANSWER: 1.5\nwait\nANSWER: -0.25") == -0.25
    assert parse_answer("ANSWER: **2.13e-1**") == 0.213
    assert parse_answer("ANSWER: 7") == 7.0
    assert parse_answer("ANSWER: done") is None
    assert parse_answer("the mass is 2 kg") is None
    assert parse_answer(None) is None


def test_redact_removes_home_user_email_and_ids():
    user = os.path.basename(HOME)
    text = f'{{"cwd": "{HOME}/x", "session_id": "abc-123", "note": "{user} a.b@example.org"}}'
    out = redact(text)
    assert out == '{"cwd": "~/x", "session_id": "REDACTED", "note": "USER EMAIL"}'


def test_redact_drops_account_status_lines():
    text = ('{"type":"assistant","n":1}\n{"type":"rate_limit_event","rate_limit_info":{"utilization":0.5}}\n'
            '{"type":"result","credential_expires_at":"2001-02-03T04:05:06.000Z"}\n')
    assert redact(text) == '{"type":"assistant","n":1}\n{"type":"result","credential_expires_at": "REDACTED"}\n'


def test_clean_env_drops_parent_session_and_key_variables(monkeypatch, tmp_path):
    fake = tmp_path / "claude"                      # a stand-in CLI, so the test does not need Claude Code installed
    fake.write_text("#!/bin/sh\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("CLAUDECODE", "1")
    env = clean_env("/opt/venv/bin")
    assert set(env) == {"HOME", "USER", "PATH", "TMPDIR"}
    assert env["PATH"].startswith("/opt/venv/bin:") and env["PATH"].endswith(str(tmp_path))


def test_rate_limit_detection():
    assert is_rate_limited({"api_error_status": 429}, [])
    assert is_rate_limited({"is_error": True, "result": "Claude usage limit reached"}, [])
    assert is_rate_limited(None, [{"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}}])
    assert not is_rate_limited({"is_error": False, "result": "ok"},
                               [{"type": "rate_limit_event", "rate_limit_info": {"status": "allowed"}}])
