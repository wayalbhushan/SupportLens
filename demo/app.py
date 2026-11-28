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
)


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
        "Not affiliated with Verizon. Replies are research output, not real support."
    )
    st.caption(
        "[GitHub repository](https://github.com/wayalbhushan/SupportLens)"
    )


def main() -> None:
    live_ready = _has_gemini_key()

    with st.sidebar:
        st.title("SupportLens")
        st.caption("Evaluation-first support triage")
        if live_ready:
            st.success("Live mode on")
        else:
            st.info("Live mode off: replay only")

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
        )

    examples = load_examples()
    metrics = load_metrics()
    pred_df = load_predictions()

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
