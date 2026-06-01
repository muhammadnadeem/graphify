"""Tests for the `codex-cli` headless backend (ReviewPilot / CI use case).

Mocks subprocess.run + auth checks so the suite runs without live Codex.
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from graphify import llm

_EXTRACTION_JSON = json.dumps({
    "nodes": [
        {"id": "svc.Auth", "label": "Auth", "file_type": "code", "source_file": "auth.py"},
    ],
    "edges": [],
    "hyperedges": [],
})

_JSONL = "\n".join([
    json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": _EXTRACTION_JSON}}),
    json.dumps({
        "type": "turn.completed",
        "usage": {"input_tokens": 100, "output_tokens": 50, "cached_input_tokens": 0},
    }),
])


@pytest.fixture
def fake_codex(monkeypatch, tmp_path):
    auth = tmp_path / "auth.json"
    auth.write_text('{"tokens":{"access_token":"x"}}', encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    completed = MagicMock(returncode=0, stdout=_JSONL, stderr="")
    monkeypatch.setattr(llm, "_response_is_hollow", lambda raw, parsed: False)
    with patch("shutil.which", return_value="/fake/bin/codex"), \
         patch("subprocess.run", return_value=completed) as run:
        yield run


def test_returns_parsed_nodes(fake_codex):
    result = llm._call_codex_cli("dummy", max_tokens=8192)
    assert len(result["nodes"]) == 1
    assert result["edges"] == []


def test_token_accounting(fake_codex):
    result = llm._call_codex_cli("dummy", max_tokens=8192)
    assert result["input_tokens"] == 100
    assert result["output_tokens"] == 50
    assert result["finish_reason"] == "stop"


def test_raises_when_cli_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    (tmp_path / "auth.json").write_text("{}", encoding="utf-8")
    with patch("shutil.which", return_value=None):
        with pytest.raises(RuntimeError, match="Codex CLI not found"):
            llm._call_codex_cli("dummy", max_tokens=8192)


def test_raises_when_auth_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    with patch("shutil.which", return_value="/fake/bin/codex"):
        with pytest.raises(RuntimeError, match="Codex auth not configured"):
            llm._call_codex_cli("dummy", max_tokens=8192)


def test_raises_on_nonzero_exit(monkeypatch, tmp_path):
    auth = tmp_path / "auth.json"
    auth.write_text('{"refresh":"x"}', encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    completed = MagicMock(returncode=1, stdout="", stderr="401 refresh_token_reused")
    with patch("shutil.which", return_value="/fake/bin/codex"), \
         patch("subprocess.run", return_value=completed):
        with pytest.raises(RuntimeError, match="codex exec exited 1"):
            llm._call_codex_cli("dummy", max_tokens=8192)


def test_extract_files_direct_dispatches_to_codex_cli(tmp_path, fake_codex):
    f = tmp_path / "note.md"
    f.write_text("# Auth\n\nThe Auth service validates tokens.\n")
    result = llm.extract_files_direct(files=[f], backend="codex-cli", root=tmp_path)
    assert fake_codex.called
    assert len(result["nodes"]) == 1


def test_backend_registered_with_zero_cost():
    assert "codex-cli" in llm.BACKENDS
    pricing = llm.BACKENDS["codex-cli"]["pricing"]
    assert pricing["input"] == 0.0
    assert pricing["output"] == 0.0
    assert llm.estimate_cost("codex-cli", 1_000_000, 1_000_000) == 0.0


def test_exec_uses_json_and_read_only_sandbox(fake_codex):
    llm._call_codex_cli("dummy", max_tokens=8192)
    argv = fake_codex.call_args.args[0]
    assert "exec" in argv
    assert "--json" in argv
    assert "--sandbox" in argv
    idx = argv.index("--sandbox")
    assert argv[idx + 1] == "read-only"
    assert argv[-1] == "-"


def test_parse_codex_jsonl_extracts_agent_message():
    text, inp, out, tot, err = llm._parse_codex_exec_jsonl(_JSONL)
    assert err is None
    assert "svc.Auth" in text
    assert inp == 100
    assert out == 50
    assert tot == 150
