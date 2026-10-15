"""
app/main.py
-----------
SupportLens Demo UI Backend (FastAPI).
Serves read-only results from committed evaluation datasets, provides pre-cached
example replays, and executes live inference via the existing SupportLensOrchestrator.
"""

import ast
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import pandas as pd

# Ensure repository root is on sys.path so src modules import cleanly
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv()

from src.agent_orchestrator import SupportLensOrchestrator
from src.judge import resolve_evidence_texts

app = FastAPI(
    title="SupportLens Demo API",
    description="Customer Support Inbound Routing and Grounded Evaluation Demo",
    version="1.0.0",
)

# Security headers middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self';"
    )
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiter for live inference: 5 requests per minute per IP
RATE_LIMIT_MAX_REQUESTS = 5
RATE_LIMIT_WINDOW_SECONDS = 60
_rate_limit_records = defaultdict(list)


def check_rate_limit(client_ip: str) -> bool:
    """Return True if request is within rate limit, False otherwise."""
    now = time.time()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    _rate_limit_records[client_ip] = [t for t in _rate_limit_records[client_ip] if t > cutoff]
    if len(_rate_limit_records[client_ip]) >= RATE_LIMIT_MAX_REQUESTS:
        return False
    _rate_limit_records[client_ip].append(now)
    return True


def get_client_ip(request: Request) -> str:
    """Extract client IP from request headers or socket."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def get_demo_mode() -> str:
    """
    Return effective demo mode: 'live' only when DEMO_MODE=live and keys exist, else 'cached'.
    Default mode is 'cached'.
    """
    configured_mode = os.environ.get("DEMO_MODE", "cached").strip().lower()
    has_gemini = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    if configured_mode == "live" and has_gemini:
        return "live"
    return "cached"


# Paths to committed evaluation data
DATA_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
DATA_GOLDEN_DIR = ROOT_DIR / "data" / "golden"
FULL_JUDGE_CSV = DATA_PROCESSED_DIR / "agent_full_judge_eval.csv"
STATIC_DIR = Path(__file__).resolve().parent / "static"

# Pre-selected cached examples representing key operational strata
CURATED_EXAMPLES = [
    {
        "id": "connectivity",
        "tweet_id": 1259459,
        "label": "Connectivity issue",
        "outcome": "Handled automatically",
        "outcome_type": "ok",
        "description": "DSL internet outage query. Routes to public troubleshooting diagnostics; no human escalation required.",
    },
    {
        "id": "billing_escalate",
        "tweet_id": 1629230,
        "label": "Billing dispute",
        "outcome": "Escalates",
        "outcome_type": "danger",
        "description": "Unauthorized fee dispute. Escalated to billing tier via default intent policy.",
    },
    {
        "id": "legal_override",
        "tweet_id": 2614567,
        "label": "Legal threat",
        "outcome": "Escalates, urgent risk",
        "outcome_type": "danger",
        "description": "Unfulfilled promo with BBB and FTC filing hashtags. Zero-gated severity override.",
    },
    {
        "id": "praise_autohandle",
        "tweet_id": 169106,
        "label": "Customer praise",
        "outcome": "Handled automatically",
        "outcome_type": "ok",
        "description": "Customer gratitude tweet. Auto-handled with brand acknowledgment; zero human escalation.",
    },
]


def load_full_dataset() -> List[Dict[str, Any]]:
    """Load the full 200-item golden evaluation set with judge ratings and evidence."""
    if not FULL_JUDGE_CSV.exists():
        return []
    df = pd.read_csv(FULL_JUDGE_CSV)
    
    # Fill NaN values cleanly
    df = df.fillna({
        "notes": "",
        "reply_draft": "",
        "evidence_used": "[]",
        "path_a_reasoning": "",
        "judge_groundedness": 0,
        "judge_groundedness_reason": "",
        "judge_actionability": 0,
        "judge_actionability_reason": "",
        "judge_brand": 0,
        "judge_brand_reason": "",
        "reply_word_count": 0,
        "retrieval_similarity": 0.0,
        "sim_band": "low (<0.50)",
    })
    
    records = []
    for _, row in df.iterrows():
        rec = row.to_dict()
        # Resolve evidence snippets for detail inspection
        ev_raw = rec.get("evidence_used", "[]")
        resolved = resolve_evidence_texts(ev_raw)
        rec["resolved_evidence"] = resolved
        records.append(rec)
    return records


# Cached dataset in memory
DATASET_CACHE = load_full_dataset()


class ClassifyRequest(BaseModel):
    text: str
    force_cached_id: Optional[int] = None


@app.get("/api/health")
def get_health():
    """Check API keys, demo mode, and server operational status."""
    mode = get_demo_mode()
    has_gemini = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    has_groq = bool(os.environ.get("GROQ_API_KEYS") or os.environ.get("GROQ_API_KEY"))
    return {
        "status": "healthy",
        "mode": mode,
        "live_inference_ready": mode == "live",
        "judge_api_ready": has_groq,
        "cached_items_count": len(DATASET_CACHE),
    }


@app.get("/api/examples")
def get_examples():
    """Return pre-selected cached examples for zero-key cold replay."""
    examples = []
    for ex in CURATED_EXAMPLES:
        item = next((d for d in DATASET_CACHE if d.get("tweet_id") == ex["tweet_id"]), None)
        if item:
            examples.append({
                **ex,
                "text": item["text_clean"],
                "cached_result": {
                    "tweet_id": item["tweet_id"],
                    "stratum": item["stratum"],
                    "intent": item["pred_intent"],
                    "reasoning": item["path_a_reasoning"],
                    "severity": item["pred_severity"],
                    "severity_reason": extract_severity_detail(item) if item["pred_severity"] != "none" else "No urgent risk found.",
                    "escalate": bool(item["pred_escalate"]),
                    "escalation_reason": item["escalation_reason"],
                    "reply_draft": item["reply_draft"],
                    "evidence_used": item.get("resolved_evidence", []),
                    "retrieval_similarity": item["retrieval_similarity"],
                    "judge_scores": {
                        "groundedness": item["judge_groundedness"],
                        "groundedness_reason": item["judge_groundedness_reason"],
                        "actionability": item["judge_actionability"],
                        "actionability_reason": item["judge_actionability_reason"],
                        "brand": item["judge_brand"],
                        "brand_reason": item["judge_brand_reason"],
                    } if item.get("judge_groundedness", 0) > 0 else None,
                }
            })
    return examples


@app.get("/api/results")
def get_results():
    """Serve headline metrics, comparison benchmarks, judge distributions, and dataset items."""
    # Source figures strictly from baseline_results.md, agent_results.md, and REPORT.md
    headline_comparison = {
        "stratum_a": [
            {
                "system": "Baseline 1 (Keyword)",
                "intent_accuracy": 48.3,
                "macro_f1": 0.466,
                "escalation_precision": 22.5,
                "escalation_recall": 100.0,
                "escalation_f1": 0.367,
            },
            {
                "system": "Baseline 2 (Simple)",
                "intent_accuracy": 47.5,
                "macro_f1": 0.433,
                "escalation_precision": 70.6,
                "escalation_recall": 44.4,
                "escalation_f1": 0.545,
            },
            {
                "system": "SupportLens Agent (Dual-Path)",
                "intent_accuracy": 77.5,
                "macro_f1": 0.710,
                "escalation_precision": 95.0,
                "escalation_recall": 70.4,
                "escalation_f1": 0.809,
            },
        ],
        "blended": [
            {
                "system": "Baseline 1 (Keyword)",
                "intent_accuracy": 58.0,
                "macro_f1": 0.558,
                "escalation_precision": 40.5,
                "escalation_recall": 100.0,
                "escalation_f1": 0.577,
            },
            {
                "system": "Baseline 2 (Simple)",
                "intent_accuracy": 52.5,
                "macro_f1": 0.509,
                "escalation_precision": 76.8,
                "escalation_recall": 53.1,
                "escalation_f1": 0.628,
            },
            {
                "system": "SupportLens Agent (Dual-Path)",
                "intent_accuracy": 78.0,
                "macro_f1": 0.732,
                "escalation_precision": 92.8,
                "escalation_recall": 79.0,
                "escalation_f1": 0.853,
            },
        ]
    }

    judge_summary = {
        "groundedness": {
            "mean": 2.82,
            "std": 0.78,
            "median": 3.0,
            "ge3_pct": 79.5,
            "eq4_pct": 12.5,
            "kappa": 0.252,
            "reliability_label": "Fair agreement",
            "distribution": [
                {"score": 1, "count": 18, "pct": 10.2},
                {"score": 2, "count": 18, "pct": 10.2},
                {"score": 3, "count": 118, "pct": 67.0},
                {"score": 4, "count": 22, "pct": 12.5},
            ]
        },
        "actionability": {
            "mean": 2.93,
            "std": 0.87,
            "median": 3.0,
            "ge3_pct": 69.3,
            "eq4_pct": 29.0,
            "kappa": 0.637,
            "reliability_label": "Substantial agreement",
            "distribution": [
                {"score": 1, "count": 9, "pct": 5.1},
                {"score": 2, "count": 45, "pct": 25.6},
                {"score": 3, "count": 71, "pct": 40.3},
                {"score": 4, "count": 51, "pct": 29.0},
            ]
        },
        "brand": {
            "mean": 2.44,
            "std": 0.61,
            "median": 2.0,
            "ge3_pct": 39.8,
            "eq4_pct": 5.1,
            "kappa": 0.273,
            "reliability_label": "Fair agreement",
            "distribution": [
                {"score": 1, "count": 2, "pct": 1.1},
                {"score": 2, "count": 104, "pct": 59.1},
                {"score": 3, "count": 61, "pct": 34.7},
                {"score": 4, "count": 9, "pct": 5.1},
            ]
        },
    }

    # Summary per-class accuracy and support counts
    classes = [
        "account_access", "appointment_installation", "billing_dispute",
        "tv_content_access", "connectivity_issue", "praise_thanks",
        "complaint_no_request", "other"
    ]

    limits = {
        "precision_stratum_a": 95.0,
        "recall_stratum_a": 70.4,
        "precision_blended": 92.8,
        "recall_blended": 79.0,
        "wireless_dropped_pct": 4.8,
        "low_similarity_pct": 87.0,
        "low_similarity_count": 174,
        "total_replies": 200,
        "judge_test_set_size": 60,
        "judge_fair_dimensions_count": 2,
        "judge_total_dimensions": 3,
    }

    return {
        "headline_comparison": headline_comparison,
        "judge_summary": judge_summary,
        "classes": classes,
        "limits": limits,
        "items_total": len(DATASET_CACHE),
        "items": DATASET_CACHE,
    }


def extract_severity_detail(item: dict) -> str:
    severity = item.get("pred_severity") or item.get("severity_label") or item.get("severity") or "none"
    if severity == "none":
        return "No acute severity override detected"
    esc_reason = item.get("escalation_reason", "")
    if "(" in esc_reason and esc_reason.endswith(")"):
        return esc_reason.split("(", 1)[1][:-1].strip()
    notes = item.get("notes", "")
    if notes:
        return str(notes).strip()
    return f"Explicit {severity} trigger detected in inbound message."


@app.post("/api/classify")
def classify_message(req: ClassifyRequest, request: Request):
    """
    Run message classification. Supports:
    1. Forced or matched cached example replay (guaranteed zero API keys).
    2. Live inference via SupportLensOrchestrator when DEMO_MODE=live and GEMINI_API_KEY is configured.
    """
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text input cannot be empty.")
    if len(text) > 1000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Input text exceeds maximum length of 1000 characters.",
        )

    # 1. Check if user selected a pre-cached example
    if req.force_cached_id:
        item = next((d for d in DATASET_CACHE if d.get("tweet_id") == req.force_cached_id), None)
        if item:
            return {
                "execution_mode": "cached_replay",
                "badge_label": "Cached Example Replay",
                "badge_description": "Pre-evaluated golden-set item replayed from committed cache.",
                "tweet_id": item["tweet_id"],
                "input_text": item["text_clean"],
                "path_a": {
                    "intent": item["pred_intent"],
                    "reasoning": item["path_a_reasoning"],
                },
                "path_b": {
                    "severity": item["pred_severity"],
                    "reason": extract_severity_detail(item),
                },
                "orchestrator": {
                    "escalate": bool(item["pred_escalate"]),
                    "reason": item["escalation_reason"],
                    "attribution": item.get("attribution", "Correct"),
                },
                "reply": {
                    "draft": item["reply_draft"],
                    "evidence_used": item.get("resolved_evidence", []),
                    "retrieval_similarity": item["retrieval_similarity"],
                },
                "judge_scores": {
                    "groundedness": item["judge_groundedness"],
                    "actionability": item["judge_actionability"],
                    "brand": item["judge_brand"],
                } if item.get("judge_groundedness", 0) > 0 else None,
            }

    # 2. Check if text matches any golden item exactly
    matched_item = next(
        (d for d in DATASET_CACHE if d.get("text_clean", "").strip().lower() == text.lower()),
        None
    )

    mode = get_demo_mode()

    # When in cached mode, never call an LLM
    if mode == "cached":
        if matched_item:
            return {
                "execution_mode": "cached_replay",
                "badge_label": "Cached Example Replay",
                "badge_description": "Matched committed golden set record (zero API keys required).",
                "tweet_id": matched_item["tweet_id"],
                "input_text": matched_item["text_clean"],
                "path_a": {
                    "intent": matched_item["pred_intent"],
                    "reasoning": matched_item["path_a_reasoning"],
                },
                "path_b": {
                    "severity": matched_item["pred_severity"],
                    "reason": extract_severity_detail(matched_item),
                },
                "orchestrator": {
                    "escalate": bool(matched_item["pred_escalate"]),
                    "reason": matched_item["escalation_reason"],
                    "attribution": matched_item.get("attribution", "Correct"),
                },
                "reply": {
                    "draft": matched_item["reply_draft"],
                    "evidence_used": matched_item.get("resolved_evidence", []),
                    "retrieval_similarity": matched_item["retrieval_similarity"],
                },
            }

        # Return clean 422 with pre-cached fallback options
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "cached_mode_only",
                "message": "Demo is running in cached mode. Unseen messages require DEMO_MODE=live and GEMINI_API_KEY.",
                "mode": "cached",
                "fallback_available": True,
                "suggestion": "Please select one of the pre-cached examples above to test the visual pipeline with zero API keys.",
                "curated_examples": CURATED_EXAMPLES,
            }
        )

    # 3. Live mode: enforce per-IP rate limit (5 requests per minute)
    client_ip = get_client_ip(request)
    if not check_rate_limit(client_ip):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                "error": "rate_limit_exceeded",
                "message": "Rate limit exceeded. Live inference is capped at 5 requests per minute per IP.",
            },
            headers={"Retry-After": "60"},
        )

    # 4. Execute live inference via SupportLensOrchestrator
    try:
        orchestrator = SupportLensOrchestrator()
        result = orchestrator.process_message(text)
        
        # Resolve evidence snippets for display
        evidence_ids = result.get("evidence_used", [])
        resolved_ev = resolve_evidence_texts(evidence_ids)

        return {
            "execution_mode": "live_inference",
            "badge_label": "Live Inference",
            "badge_description": "Fresh live execution through Decoupled Dual-Path Orchestrator.",
            "input_text": text,
            "path_a": {
                "intent": result["intent"],
                "reasoning": result.get("reasoning", "Path A reasoning"),
            },
            "path_b": {
                "severity": result.get("severity_label") or result.get("severity", "none"),
                "reason": extract_severity_detail(result),
            },
            "orchestrator": {
                "escalate": result["escalate"],
                "reason": result["escalation_reason"],
                "attribution": "Live Inference",
            },
            "reply": {
                "draft": result["reply_draft"],
                "evidence_used": resolved_ev,
                "retrieval_similarity": result.get("retrieval_similarity", 0.0),
            },
        }
    except ValueError as ve:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "api_key_missing",
                "message": str(ve),
                "fallback_available": True,
                "curated_examples": CURATED_EXAMPLES,
            }
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "pipeline_error",
                "message": f"Inference pipeline encountered an error: {str(e)}",
            }
        )


# Serve single-page frontend static files
STATIC_DIR.mkdir(parents=True, exist_ok=True)
if (STATIC_DIR / "fonts").exists():
    app.mount("/fonts", StaticFiles(directory=str(STATIC_DIR / "fonts")), name="fonts")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "SupportLens Demo API running. Frontend index.html not yet placed."}


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=False)
