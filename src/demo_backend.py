"""
src/demo_backend.py
-------------------
Demo backend for SupportLens with replay, live, and fallback modes.
Never logs or stores visitor input text. Never raises errors to the UI.
"""

import datetime
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import yaml

logger = logging.getLogger("supportlens.demo")

CONFIG_PATH = Path("config.yaml")
DEMO_DIR = Path("data/demo")
PREDICTIONS_PATH = DEMO_DIR / "predictions.parquet"

_DAILY_COUNTS: Dict[str, int] = {}
_PREDICTIONS_CACHE: Optional[pd.DataFrame] = None
_ORCHESTRATOR_CACHE: Optional[Any] = None


def _get_fast_orchestrator(orchestrator_cls: Any) -> Any:
    """Create and cache a fast live orchestrator (12s timeout, no disk writes)."""
    global _ORCHESTRATOR_CACHE
    if _ORCHESTRATOR_CACHE is not None:
        return _ORCHESTRATOR_CACHE

    from google import genai
    from src.agent_path_a import PathAAgent
    from src.agent_path_b import PathBAgent
    from src.llm_client import LLMClient

    class _DemoLLMClient(LLMClient):
        def __init__(self) -> None:
            self.default_provider = "gemini"
            self.gemini_key = _get_api_key()
            self.groq_key = None
            self.gemini_client = genai.Client(
                api_key=self.gemini_key,
                http_options={"timeout": 12000},
            )
            self.groq_client = None

        def generate(self, system_prompt, user_prompt, model=None, temperature=0.0, provider=None) -> str:
            target_model = "gemini-3.5-flash-lite"
            full_prompt = f"{system_prompt}\n\nUser Input:\n{user_prompt}"
            resp = self.gemini_client.models.generate_content(
                model=target_model,
                contents=full_prompt,
                config={"temperature": temperature},
            )
            return resp.text

    client = _DemoLLMClient()
    _ORCHESTRATOR_CACHE = orchestrator_cls(
        path_a=PathAAgent(client=client),
        path_b=PathBAgent(client=client),
    )
    return _ORCHESTRATOR_CACHE


def load_demo_config() -> Dict[str, Any]:
    """Load demo settings from config.yaml."""
    defaults = {
        "max_chars": 500,
        "live_per_session": 5,
        "daily_live_cap": 200,
        "embed_model": "sentence-transformers/all-MiniLM-L6-v2",
        "top_k": 5,
    }
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        defaults.update(data.get("demo", {}))
    return defaults


def _load_predictions() -> pd.DataFrame:
    """Load precomputed golden predictions from data/demo/predictions.parquet."""
    global _PREDICTIONS_CACHE
    if _PREDICTIONS_CACHE is None:
        if PREDICTIONS_PATH.exists():
            _PREDICTIONS_CACHE = pd.read_parquet(PREDICTIONS_PATH)
        else:
            _PREDICTIONS_CACHE = pd.DataFrame()
    return _PREDICTIONS_CACHE


def _parse_evidence(raw: Any) -> List[Dict[str, Any]]:
    """Parse stored evidence JSON or list into normalized dicts."""
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass
    return []


def _row_to_result(row: pd.Series, source: str, notice: Optional[str] = None) -> Dict[str, Any]:
    """Format a predictions row into the unified demo output schema."""
    return {
        "tweet_id": str(row.get("tweet_id", "")),
        "intent": str(row.get("pred_intent", "other")),
        "severity_label": str(row.get("pred_severity", "none")),
        "reply_draft": str(row.get("reply_draft", "")),
        "escalate": bool(row.get("pred_escalate", False)),
        "escalation_reason": str(row.get("escalation_reason", "")),
        "evidence_used": _parse_evidence(row.get("resolved_evidence_json", "[]")),
        "path_a_reasoning": str(row.get("path_a_reasoning", "")),
        "source": source,
        "notice": notice,
    }


def _tokenize(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", str(text).lower()))


def find_nearest_golden(text: str) -> Optional[pd.Series]:
    """Find the closest golden example by token overlap (zero model loading)."""
    df = _load_predictions()
    if df.empty:
        return None
    query_str = str(text).strip()
    exact_id = df[df["tweet_id"].astype(str) == query_str]
    if not exact_id.empty:
        return exact_id.iloc[0]
    exact_text = df[df["text_clean"].astype(str).str.strip() == query_str]
    if not exact_text.empty:
        return exact_text.iloc[0]

    q_tokens = _tokenize(query_str)
    if not q_tokens:
        return df.iloc[0]

    best_idx = 0
    best_score = -1.0
    for idx, row in df.iterrows():
        r_tokens = _tokenize(row.get("text_clean", ""))
        if not r_tokens:
            continue
        inter = len(q_tokens & r_tokens)
        union = len(q_tokens | r_tokens)
        score = inter / union if union else 0.0
        if score > best_score:
            best_score = score
            best_idx = idx
    return df.loc[best_idx]


def _get_api_key() -> str:
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


def _fallback_result(text: str, notice: str) -> Dict[str, Any]:
    row = find_nearest_golden(text)
    if row is not None:
        return _row_to_result(row, source="fallback", notice=notice)
    return {
        "tweet_id": "",
        "intent": "other",
        "severity_label": "none",
        "reply_draft": "Thanks for reaching out. Please contact Verizon support directly for assistance.",
        "escalate": False,
        "escalation_reason": "Fallback: demo data unavailable",
        "evidence_used": [],
        "path_a_reasoning": "",
        "source": "fallback",
        "notice": notice,
    }


def run_message(
    text: str,
    mode: str = "replay",
    session_state: Optional[Dict[str, Any]] = None,
    orchestrator: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Execute a single message through replay or live mode.
    Returns prediction dict with source ('replay' | 'live' | 'fallback') and notice.
    """
    cfg = load_demo_config()
    state = session_state if session_state is not None else {}
    today = datetime.date.today().isoformat()

    if mode != "live":
        row = find_nearest_golden(text)
        logger.info("demo_call mode=replay source=replay daily_count=%d", _DAILY_COUNTS.get(today, 0))
        if row is not None:
            return _row_to_result(row, source="replay", notice=None)
        return _fallback_result(text, notice="No matching cached example found.")

    clean_text = str(text or "").strip()
    if not clean_text:
        return _fallback_result(clean_text, notice="Empty message; showing a cached example.")

    max_chars = int(cfg.get("max_chars", 500))
    if len(clean_text) > max_chars:
        logger.info("demo_call mode=live source=fallback reason=max_chars daily_count=%d", _DAILY_COUNTS.get(today, 0))
        return _fallback_result(clean_text, notice=f"Message exceeds {max_chars} characters; showing nearest cached example.")

    live_per_session = int(cfg.get("live_per_session", 5))
    session_used = int(state.get("live_count", 0))
    if session_used >= live_per_session:
        logger.info("demo_call mode=live source=fallback reason=session_cap daily_count=%d", _DAILY_COUNTS.get(today, 0))
        return _fallback_result(clean_text, notice=f"Session limit of {live_per_session} live calls reached; showing nearest cached example.")

    daily_cap = int(cfg.get("daily_live_cap", 200))
    daily_used = _DAILY_COUNTS.get(today, 0)
    if daily_used >= daily_cap:
        logger.info("demo_call mode=live source=fallback reason=daily_cap daily_count=%d", daily_used)
        return _fallback_result(clean_text, notice="Daily live call limit reached; showing nearest cached example.")

    if not _get_api_key():
        logger.info("demo_call mode=live source=fallback reason=missing_key daily_count=%d", daily_used)
        return _fallback_result(clean_text, notice="Live mode unavailable (missing API key); showing nearest cached example.")

    try:
        if orchestrator is None:
            from src.agent_orchestrator import SupportLensOrchestrator
            if isinstance(SupportLensOrchestrator, type):
                orchestrator = _get_fast_orchestrator(SupportLensOrchestrator)
            else:
                orchestrator = SupportLensOrchestrator()
        res = orchestrator.process(clean_text, tweet_id="live")
        state["live_count"] = session_used + 1
        _DAILY_COUNTS[today] = daily_used + 1
        logger.info("demo_call mode=live source=live daily_count=%d", _DAILY_COUNTS[today])
        return {
            "tweet_id": str(res.get("tweet_id", "live")),
            "intent": str(res.get("intent", "other")),
            "severity_label": str(res.get("severity_label", "none")),
            "reply_draft": str(res.get("reply_draft", "")),
            "escalate": bool(res.get("escalate", False)),
            "escalation_reason": str(res.get("escalation_reason", "")),
            "evidence_used": res.get("evidence_used", []),
            "path_a_reasoning": str(res.get("path_a_reasoning", "")),
            "source": "live",
            "notice": None,
        }
    except Exception:
        logger.info("demo_call mode=live source=fallback reason=api_error daily_count=%d", daily_used)
        return _fallback_result(clean_text, notice="Live inference failed; showing nearest cached example.")
