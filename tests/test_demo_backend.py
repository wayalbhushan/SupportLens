"""
tests/test_demo_backend.py
--------------------------
Unit tests for src/demo_backend.py with the LLM mocked.
Covers: replay zero API calls, char limit, per-session cap, daily cap,
fallback on API error, fallback when API key missing.
"""

import datetime
from unittest.mock import MagicMock, patch

import pytest

import src.demo_backend as demo_backend


@pytest.fixture(autouse=True)
def reset_daily_counter():
    demo_backend._DAILY_COUNTS.clear()
    yield
    demo_backend._DAILY_COUNTS.clear()


def test_replay_makes_zero_api_calls(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with patch("src.agent_orchestrator.SupportLensOrchestrator") as mock_orch:
        res = demo_backend.run_message("1259459", mode="replay", session_state={})
    mock_orch.assert_not_called()
    assert res["source"] == "replay"
    assert res["notice"] is None
    assert res["tweet_id"] == "1259459"
    assert res["intent"]
    assert isinstance(res["escalate"], bool)


def test_live_char_limit_triggers_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    long_text = "x" * 501
    with patch("src.agent_orchestrator.SupportLensOrchestrator") as mock_orch:
        res = demo_backend.run_message(long_text, mode="live", session_state={"live_count": 0})
    mock_orch.assert_not_called()
    assert res["source"] == "fallback"
    assert "500" in (res["notice"] or "")


def test_live_per_session_cap_triggers_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    state = {"live_count": 5}
    with patch("src.agent_orchestrator.SupportLensOrchestrator") as mock_orch:
        res = demo_backend.run_message("My internet is slow", mode="live", session_state=state)
    mock_orch.assert_not_called()
    assert res["source"] == "fallback"
    assert "Session limit" in (res["notice"] or "")


def test_live_daily_cap_triggers_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    today = datetime.date.today().isoformat()
    demo_backend._DAILY_COUNTS[today] = 200
    with patch("src.agent_orchestrator.SupportLensOrchestrator") as mock_orch:
        res = demo_backend.run_message("My internet is slow", mode="live", session_state={"live_count": 0})
    mock_orch.assert_not_called()
    assert res["source"] == "fallback"
    assert "Daily" in (res["notice"] or "")


def test_live_missing_key_triggers_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with patch("src.agent_orchestrator.SupportLensOrchestrator") as mock_orch:
        res = demo_backend.run_message("My internet is slow", mode="live", session_state={"live_count": 0})
    mock_orch.assert_not_called()
    assert res["source"] == "fallback"
    assert "missing API key" in (res["notice"] or "")


def test_live_api_error_triggers_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_instance = MagicMock()
    mock_instance.process.side_effect = RuntimeError("API quota exhausted")
    with patch("src.agent_orchestrator.SupportLensOrchestrator", return_value=mock_instance):
        res = demo_backend.run_message("My internet is slow", mode="live", session_state={"live_count": 0})
    assert res["source"] == "fallback"
    assert "failed" in (res["notice"] or "").lower()


def test_live_success_increments_counters(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    state = {"live_count": 0}
    mock_instance = MagicMock()
    mock_instance.process.return_value = {
        "tweet_id": "live",
        "intent": "connectivity_issue",
        "severity_label": "none",
        "reply_draft": "Please restart your router.",
        "escalate": False,
        "escalation_reason": "Auto-handled: Public troubleshooting script available",
        "evidence_used": [],
        "path_a_reasoning": "Router issue.",
    }
    with patch("src.agent_orchestrator.SupportLensOrchestrator", return_value=mock_instance):
        res = demo_backend.run_message("My wifi dropped", mode="live", session_state=state)
    assert res["source"] == "live"
    assert res["notice"] is None
    assert state["live_count"] == 1
    today = datetime.date.today().isoformat()
    assert demo_backend._DAILY_COUNTS[today] == 1
