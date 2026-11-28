"""
demo/app.py
-----------
Streamlit entry point for the SupportLens public evaluation demo.
Reads only from data/demo/ and REPORT.md / DECISIONS.md at runtime.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from demo.pages_eval import render_explorer, render_results, render_tradeoff
from demo.pages_info import render_how_it_works, render_judge_check, render_try_it

DEMO_DIR = ROOT_DIR / "data" / "demo"

st.set_page_config(
    page_title="SupportLens - Customer Support Evaluation Demo",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_CSS = """
<style>
.block-container {
    padding-top: 1.75rem;
    padding-bottom: 2.5rem;
    max-width: 1180px;
}
[data-testid="stSidebar"] {
    background-color: #F8FAFC;
    border-right: 1px solid #E2E8F0;
}
[data-testid="stSidebar"] [data-testid="stRadio"] > label {
    display: none;
}
[data-testid="stSidebar"] div[role="radiogroup"] {
    gap: 4px;
}
[data-testid="stSidebar"] div[role="radiogroup"] label {
    background: transparent;
    padding: 9px 12px;
    border-radius: 8px;
    border-left: 3px solid transparent;
    transition: background-color 120ms ease;
    width: 100%;
    margin: 0;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background-color: #EEF2F6;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background-color: #EDF1FC;
    border-left: 3px solid #1D3FBB;
    font-weight: 600;
}
[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {
    display: none;
}
[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 14px 16px;
    font-variant-numeric: tabular-nums;
}
.sl-brand {
    font-size: 1.35rem;
    font-weight: 700;
    color: #0F1B2D;
    letter-spacing: -0.02em;
    margin-bottom: 2px;
}
.sl-sub {
    font-size: 0.85rem;
    color: #5C6779;
    margin-bottom: 12px;
}
.sl-pill-live {
    display: inline-block;
    background: #E9F6F0;
    color: #1B7F5C;
    border: 1px solid #A7F3D0;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 0.8rem;
    font-weight: 600;
    margin-bottom: 14px;
}
.sl-pill-replay {
    display: inline-block;
    background: #F1F5F9;
    color: #475569;
    border: 1px solid #CBD5E1;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 0.8rem;
    font-weight: 600;
    margin-bottom: 14px;
}
.sl-nav-label {
    font-size: 0.75rem;
    font-weight: 600;
    color: #64748B;
    margin: 8px 0 6px 2px;
}
.sl-sidebar-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 10px 12px;
    font-size: 0.8rem;
    color: #475569;
    margin-top: 16px;
    line-height: 1.5;
}
.sl-badge-auto {
    display: inline-block;
    background: #E9F6F0;
    color: #1B7F5C;
    border: 1px solid #A7F3D0;
    padding: 4px 12px;
    border-radius: 6px;
    font-size: 0.85rem;
    font-weight: 600;
}
.sl-badge-esc {
    display: inline-block;
    background: #FFF4E8;
    color: #B54708;
    border: 1px solid #FDBA74;
    padding: 4px 12px;
    border-radius: 6px;
    font-size: 0.85rem;
    font-weight: 600;
}
.sl-reply-box {
    background: #F8FAFC;
    border-left: 3px solid #1D3FBB;
    padding: 12px 16px;
    border-radius: 0 8px 8px 0;
    color: #0F1B2D;
    font-size: 0.98rem;
    line-height: 1.55;
    margin: 8px 0;
}
.sl-pipe-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin: 12px 0 20px 0;
}
.sl-pipe-node {
    background: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-top: 3px solid #1D3FBB;
    border-radius: 8px;
    padding: 12px 14px;
    font-size: 0.88rem;
    color: #334155;
}
.sl-pipe-node strong {
    display: block;
    color: #0F1B2D;
    margin-bottom: 4px;
}
@media (max-width: 768px) {
    .sl-pipe-grid {
        grid-template-columns: 1fr;
    }
}
</style>
"""


def _has_gemini_key() -> bool:
    key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if key:
        return True
    try:
        secret_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
        if secret_key:
            os.environ["GEMINI_API_KEY"] = secret_key
            return True
    except Exception:
        pass
    return False


@st.cache_data
def load_examples() -> List[Dict[str, Any]]:
    with open(DEMO_DIR / "examples.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_metrics() -> Dict[str, Any]:
    with open(DEMO_DIR / "metrics.json", "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_predictions() -> pd.DataFrame:
    return pd.read_parquet(DEMO_DIR / "predictions.parquet")


@st.cache_resource
def load_embedder(model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=model_name)


@st.cache_resource
def load_orchestrator():
    from src.agent_orchestrator import SupportLensOrchestrator
    return SupportLensOrchestrator()


def render_footer() -> None:
    st.divider()
    st.caption(
        "Built on public @VerizonSupport tweets from 2017 (Kaggle dataset). "
        "Not affiliated with Verizon. Replies are research output, not real support. | "
        "[GitHub repository](https://github.com/wayalbhushan/SupportLens)"
    )


def main() -> None:
    st.markdown(APP_CSS, unsafe_allow_html=True)
    live_ready = _has_gemini_key()
    examples = load_examples()
    metrics = load_metrics()
    pred_df = load_predictions()

    n_total = len(pred_df)
    n_stratum_a = int((pred_df["stratum"] == "A").sum())

    with st.sidebar:
        st.markdown('<div class="sl-brand">SupportLens</div>', unsafe_allow_html=True)
        st.markdown('<div class="sl-sub">Evaluation-first support triage</div>', unsafe_allow_html=True)
        if live_ready:
            st.markdown('<span class="sl-pill-live">Live mode on</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="sl-pill-replay">Live mode off: replay only</span>', unsafe_allow_html=True)

        st.markdown('<div class="sl-nav-label">Workspace</div>', unsafe_allow_html=True)
        page = st.radio(
            "Navigate",
            [
                "Try it",
                "Results",
                "Trade-off",
                "Explorer",
                "Judge check",
                "How it works",
            ],
            label_visibility="collapsed",
        )

        st.markdown(
            f'<div class="sl-sidebar-card">'
            f'<strong>Evaluation set:</strong> {n_total} golden tweets<br>'
            f'<strong>Headline split:</strong> {n_stratum_a} Stratum A<br>'
            f'<strong>Domain:</strong> FiOS / Home wireline'
            f'</div>',
            unsafe_allow_html=True,
        )

    if page == "Try it":
        render_try_it(examples, live_ready)
    elif page == "Results":
        render_results(metrics, pred_df)
    elif page == "Trade-off":
        render_tradeoff(pred_df)
    elif page == "Explorer":
        render_explorer(pred_df)
    elif page == "Judge check":
        render_judge_check(metrics)
    elif page == "How it works":
        render_how_it_works()

    render_footer()


if __name__ == "__main__":
    main()
