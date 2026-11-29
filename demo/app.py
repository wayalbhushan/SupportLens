"""
demo/app.py
-----------
Streamlit entry point for the SupportLens public evaluation demo.
Top-bar layout with horizontal navigation; reads only from data/demo/,
REPORT.md, and DECISIONS.md at runtime.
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
    initial_sidebar_state="collapsed",
)

APP_CSS = """
<style>
[data-testid="stSidebar"],
[data-testid="collapsedControl"] {
    display: none !important;
}
[data-testid="stAppViewContainer"] {
    background-color: #F8FAFC;
}
[data-testid="stHeader"] {
    background: transparent;
}
.block-container {
    padding-top: 1.25rem;
    padding-bottom: 3rem;
    max-width: 1200px;
}
.sl-topbar {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 14px 20px;
    margin-bottom: 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    box-shadow: 0 1px 3px rgba(15, 27, 45, 0.04);
}
.sl-brand-wrap {
    display: flex;
    align-items: baseline;
    gap: 12px;
    flex-wrap: wrap;
}
.sl-brand {
    font-size: 1.35rem;
    font-weight: 700;
    color: #0F1B2D;
    letter-spacing: -0.025em;
}
.sl-sub {
    font-size: 0.9rem;
    color: #5C6779;
}
.sl-top-meta {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
}
.sl-meta-chip {
    background: #F1F5F9;
    color: #334155;
    border: 1px solid #E2E8F0;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 0.8rem;
    font-weight: 500;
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
}
.sl-repo-link {
    font-size: 0.82rem;
    font-weight: 600;
    color: #1D3FBB !important;
    text-decoration: none;
    border: 1px solid #CBD5E1;
    padding: 4px 10px;
    border-radius: 6px;
    background: #FFFFFF;
}
.sl-repo-link:hover {
    background: #EDF1FC;
    border-color: #1D3FBB;
}
div[data-testid="stRadio"] > label {
    display: none;
}
div[data-testid="stRadio"] div[role="radiogroup"] {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 5px 8px;
    gap: 6px;
    flex-wrap: wrap;
    box-shadow: 0 1px 2px rgba(15, 27, 45, 0.03);
    margin-bottom: 10px;
}
div[data-testid="stRadio"] div[role="radiogroup"] label {
    background: transparent;
    padding: 7px 14px;
    border-radius: 7px;
    border-bottom: 2px solid transparent;
    transition: background-color 120ms ease, color 120ms ease;
    margin: 0;
}
div[data-testid="stRadio"] div[role="radiogroup"] label:hover {
    background-color: #F1F5F9;
}
div[data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) {
    background-color: #EDF1FC;
    color: #1D3FBB;
    font-weight: 600;
}
div[data-testid="stRadio"] div[role="radiogroup"] label > div:first-child {
    display: none;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF;
    border-color: #E2E8F0 !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 3px rgba(15, 27, 45, 0.04);
}
[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 14px 16px;
    font-variant-numeric: tabular-nums;
    box-shadow: 0 1px 2px rgba(15, 27, 45, 0.03);
}
.sl-badge-auto {
    display: inline-block;
    background: #E9F6F0;
    color: #1B7F5C;
    border: 1px solid #A7F3D0;
    padding: 5px 12px;
    border-radius: 6px;
    font-size: 0.85rem;
    font-weight: 600;
}
.sl-badge-esc {
    display: inline-block;
    background: #FFF4E8;
    color: #B54708;
    border: 1px solid #FDBA74;
    padding: 5px 12px;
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
    gap: 14px;
    margin: 12px 0 20px 0;
}
.sl-pipe-node {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-top: 3px solid #1D3FBB;
    border-radius: 10px;
    padding: 14px 16px;
    font-size: 0.88rem;
    color: #334155;
    box-shadow: 0 1px 2px rgba(15, 27, 45, 0.03);
}
.sl-pipe-step {
    font-size: 0.72rem;
    font-weight: 700;
    color: #1D3FBB;
    margin-bottom: 4px;
}
.sl-pipe-node strong {
    display: block;
    color: #0F1B2D;
    margin-bottom: 6px;
    font-size: 0.95rem;
}
@media (max-width: 768px) {
    .sl-pipe-grid {
        grid-template-columns: 1fr;
    }
    .sl-topbar {
        padding: 12px 14px;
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
    status_pill = (
        '<span class="sl-pill-live">Live mode on</span>'
        if live_ready
        else '<span class="sl-pill-replay">Live mode off: replay only</span>'
    )

    st.markdown(
        f'<div class="sl-topbar">'
        f'  <div class="sl-brand-wrap">'
        f'    <span class="sl-brand">SupportLens</span>'
        f'    <span class="sl-sub">Evaluation-first customer support triage</span>'
        f'  </div>'
        f'  <div class="sl-top-meta">'
        f'    <span class="sl-meta-chip">{n_total} golden tweets ({n_stratum_a} Stratum A)</span>'
        f'    {status_pill}'
        f'    <a class="sl-repo-link" href="https://github.com/wayalbhushan/SupportLens" target="_blank" rel="noopener">Source</a>'
        f'  </div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    page = st.radio(
        "Navigation",
        [
            "Try it",
            "Results",
            "Trade-off",
            "Explorer",
            "Judge check",
            "How it works",
        ],
        horizontal=True,
        label_visibility="collapsed",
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
