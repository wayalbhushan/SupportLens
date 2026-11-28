"""
demo/pages_info.py
------------------
Try it, Judge check, and How it works pages for the SupportLens Streamlit demo.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from src.demo_backend import load_demo_config, run_message

ROOT_DIR = Path(__file__).resolve().parent.parent

INTENT_LABELS = {
    "connectivity_issue": "Internet or Wi-Fi problem",
    "tv_content_access": "TV or channel problem",
    "billing_dispute": "Billing problem",
    "account_access": "Account or login problem",
    "appointment_installation": "Technician or installation",
    "complaint_no_request": "Complaint (no specific request)",
    "praise_thanks": "Praise or thanks",
    "other": "Out of scope / other",
}


def _extract_markdown_section(path: Path, heading_prefix: str) -> str:
    """Pull a section from a markdown file by heading at runtime."""
    if not path.exists():
        return f"File not found: {path.name}"
    lines = path.read_text(encoding="utf-8").splitlines()
    start_idx = None
    start_level = 0
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", line.strip())
        if m and heading_prefix.lower() in m.group(2).lower():
            start_idx = i + 1
            start_level = len(m.group(1))
            break
    if start_idx is None:
        return f"Section '{heading_prefix}' not found in {path.name}."
    collected = []
    for line in lines[start_idx:]:
        m = re.match(r"^(#{1,6})\s+", line.strip())
        if m and len(m.group(1)) <= start_level:
            break
        collected.append(line.replace("\u2014", "-"))
    return "\n".join(collected).strip()


def _render_result_card(res: Dict[str, Any]) -> None:
    """Render a single prediction result card."""
    if res.get("notice"):
        st.info(res["notice"])

    intent = res.get("intent", "other")
    escalate = bool(res.get("escalate", False))
    sev = res.get("severity_label", "none")
    reply = res.get("reply_draft", "")
    evidence = res.get("evidence_used", []) or []

    c1, c2 = st.columns([2, 1])
    with c1:
        st.subheader(INTENT_LABELS.get(intent, intent))
        st.caption(f"Intent code: `{intent}` | Confidence: deterministic routing (not scored)")
    with c2:
        if escalate:
            st.error("ESCALATE (Human queue)")
        else:
            st.success("AUTO (Handled automatically)")

    st.markdown(f"**Reason code:** `{sev if sev != 'none' else 'default_intent_policy'}`")
    st.write(f"**Reason:** {res.get('escalation_reason', '')}")

    if sev != "none":
        st.warning(f"Guardrail / severity override triggered: `{sev}`")
    else:
        st.caption("Guardrail / severity check: no acute override triggered.")

    st.markdown("**Drafted reply**")
    st.text_area("Reply preview", value=reply, height=110, disabled=True, label_visibility="collapsed")
    st.caption(f"Character count: {len(reply)} chars | source: {res.get('source', 'replay')}")

    with st.expander(f"Evidence used ({len(evidence)} historical replies)"):
        if not evidence:
            st.write("No close earlier reply was referenced; drafted from general support guidelines.")
        for i, ev in enumerate(evidence[:5], 1):
            if isinstance(ev, dict):
                sim_txt = f" (similarity: {ev['similarity']:.2f})" if "similarity" in ev else ""
                st.markdown(f"**E{i} - Tweet {ev.get('tweet_id', '')}{sim_txt}**")
                st.write(f"Customer: {ev.get('customer_text', '')}")
                st.write(f"VerizonSupport: {ev.get('brand_reply', '')}")
                st.divider()
            else:
                st.write(f"E{i}: {ev}")

    if res.get("path_a_reasoning"):
        with st.expander("Model reasoning"):
            st.write(res["path_a_reasoning"])


def render_try_it(examples: List[Dict[str, Any]], live_ready: bool) -> None:
    st.header("Try it on a real customer tweet")
    st.write("Pick a real test-set tweet to replay the saved evaluation output, or enter your own message when live mode is active.")

    if "selected_example_idx" not in st.session_state:
        st.session_state["selected_example_idx"] = 0
    if "live_count" not in st.session_state:
        st.session_state["live_count"] = 0
    if "last_result" not in st.session_state and examples:
        st.session_state["last_result"] = run_message(examples[0]["tweet_id"], mode="replay", session_state=st.session_state)
        st.session_state["last_input_text"] = examples[0]["text"]

    cols = st.columns(3)
    for idx, ex in enumerate(examples):
        with cols[idx % 3]:
            btn_label = ex["label"]
            if st.button(btn_label, key=f"ex_btn_{idx}", use_container_width=True):
                st.session_state["selected_example_idx"] = idx
                st.session_state["last_input_text"] = ex["text"]
                st.session_state["last_result"] = run_message(ex["tweet_id"], mode="replay", session_state=st.session_state)

    st.divider()
    cfg = load_demo_config()
    max_chars = int(cfg.get("max_chars", 500))
    custom_text = st.text_area(
        "Customer message (live mode or nearest cached replay)",
        value=st.session_state.get("last_input_text", ""),
        max_chars=max_chars,
        height=90,
    )
    run_mode = "live" if live_ready else "replay"
    btn_text = "Run live agent" if live_ready else "Match nearest cached example"
    if st.button(btn_text, type="primary"):
        st.session_state["last_input_text"] = custom_text
        if run_mode == "live":
            from demo.app import load_embedder
            embedder = load_embedder()
            list(embedder.embed([custom_text[:500]]))
        st.session_state["last_result"] = run_message(custom_text, mode=run_mode, session_state=st.session_state)

    if "last_result" in st.session_state:
        st.divider()
        _render_result_card(st.session_state["last_result"])


def render_judge_check(metrics: Dict[str, Any]) -> None:
    st.header("Judge check: LLM-as-a-judge vs human ratings")
    st.write("Calibrated on 60 replies scored blind by a human rater and the Qwen judge model.")

    judge_data = metrics.get("judge", {})
    rows = []
    for dim, title in [
        ("actionability", "Actionability"),
        ("groundedness", "Groundedness"),
        ("brand", "Brand voice"),
    ]:
        d = judge_data.get(dim, {})
        trusted = bool(d.get("trusted", False))
        rows.append({
            "Dimension": title,
            "Trusted": "Yes" if trusted else "No (directional only)",
            "Mean (out of 4)": d.get("mean", 0.0),
            "Weighted kappa": d.get("kappa_w", 0.0),
            "Exact match %": f"{d.get('exact_pct', 0.0)}%",
            "Within-1 %": f"{d.get('within1_pct', 0.0)}%",
            "Notes": d.get("trust_reason", ""),
        })

    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    for dim, title in [("actionability", "Actionability"), ("groundedness", "Groundedness"), ("brand", "Brand voice")]:
        d = judge_data.get(dim, {})
        if not d.get("trusted", False):
            st.caption(f"Greyed out / not trusted - {title}: {d.get('trust_reason', '')}")


def render_how_it_works() -> None:
    st.header("How it works")
    st.markdown(
        """
```text
Customer message
   |
   +--> [Path A] Retrieve top 5 VerizonSupport replies + classify intent + draft reply
   |
   +--> [Path B] Independent severity check (hazards, medical, >=48h outage, legal, business)
   |
   v
Deterministic rule: ESCALATE if severity != none OR intent in {billing, account, appointment}
```
"""
    )

    report_path = ROOT_DIR / "REPORT.md"
    decisions_path = ROOT_DIR / "DECISIONS.md"

    st.subheader("Top 5 failure modes")
    st.markdown(_extract_markdown_section(report_path, "Top 5 Failure Modes"))

    st.subheader("What is misleading about the headline numbers")
    st.markdown(_extract_markdown_section(report_path, "What Is Misleading About My Headline Numbers"))

    with st.expander("Decision log (DECISIONS.md)"):
        if decisions_path.exists():
            st.markdown(decisions_path.read_text(encoding="utf-8").replace("\u2014", "-"))
        else:
            st.write("DECISIONS.md not found.")

    st.markdown(
        "Links: [Full evaluation report (REPORT.md)](https://github.com/wayalbhushan/SupportLens/blob/main/REPORT.md)"
    )
