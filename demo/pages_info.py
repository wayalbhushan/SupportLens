"""
demo/pages_info.py
------------------
Try it, Judge check, and How it works pages for the SupportLens Streamlit demo.
"""

import html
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
    """Render a structured decision card."""
    with st.container(border=True):
        if res.get("notice"):
            st.info(res["notice"])

        intent = res.get("intent", "other")
        escalate = bool(res.get("escalate", False))
        sev = res.get("severity_label", "none")
        reply = res.get("reply_draft", "")
        evidence = res.get("evidence_used", []) or []

        c1, c2 = st.columns([3, 2])
        with c1:
            st.markdown(f"### {INTENT_LABELS.get(intent, intent)}")
            st.caption(f"Intent code: `{intent}` | Confidence: deterministic routing (not scored)")
        with c2:
            if escalate:
                st.markdown('<div style="text-align:right;margin-top:8px;"><span class="sl-badge-esc">ESCALATE to human</span></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div style="text-align:right;margin-top:8px;"><span class="sl-badge-auto">AUTO handled</span></div>', unsafe_allow_html=True)

        st.divider()
        m1, m2 = st.columns(2)
        with m1:
            st.caption("Reason code")
            st.markdown(f"`{sev if sev != 'none' else 'default_intent_policy'}`")
        with m2:
            st.caption("Guardrail / severity check")
            if sev != "none":
                st.markdown(f"**Triggered:** `{sev}`")
            else:
                st.write("No acute override triggered")

        st.caption("Escalation reason")
        st.write(res.get("escalation_reason", ""))

        st.caption("Drafted reply")
        st.markdown(f'<div class="sl-reply-box">{html.escape(reply)}</div>', unsafe_allow_html=True)
        st.caption(f"Length: {len(reply)} chars | source: {res.get('source', 'replay')}")

        with st.expander(f"Evidence used ({len(evidence)} historical replies)"):
            if not evidence:
                st.write("No close earlier reply was referenced; drafted from general support guidelines.")
            for i, ev in enumerate(evidence[:5], 1):
                if isinstance(ev, dict):
                    sim_txt = f" (similarity: {ev['similarity']:.2f})" if "similarity" in ev else ""
                    st.markdown(f"**E{i} - Tweet {ev.get('tweet_id', '')}{sim_txt}**")
                    ec1, ec2 = st.columns(2)
                    with ec1:
                        st.caption("Customer tweet")
                        st.write(ev.get("customer_text", ""))
                    with ec2:
                        st.caption("VerizonSupport reply")
                        st.write(ev.get("brand_reply", ""))
                    if i < min(len(evidence), 5):
                        st.divider()
                else:
                    st.write(f"E{i}: {ev}")

        if res.get("path_a_reasoning"):
            with st.expander("Model reasoning"):
                st.write(res["path_a_reasoning"])


def render_try_it(examples: List[Dict[str, Any]], live_ready: bool) -> None:
    st.title("Triage for customer support tweets")
    st.write("Pick a real test-set tweet to replay the saved evaluation output, or enter your own message when live mode is active.")

    if "selected_example_idx" not in st.session_state:
        st.session_state["selected_example_idx"] = 0
    if "live_count" not in st.session_state:
        st.session_state["live_count"] = 0
    if "last_result" not in st.session_state and examples:
        st.session_state["last_result"] = run_message(examples[0]["tweet_id"], mode="replay", session_state=st.session_state)
        st.session_state["last_input_text"] = examples[0]["text"]

    left, right = st.columns([5, 7], gap="large")

    with left:
        with st.container(border=True):
            st.subheader("Test-set examples")
            cols = st.columns(2)
            for idx, ex in enumerate(examples):
                is_sel = st.session_state.get("selected_example_idx") == idx
                with cols[idx % 2]:
                    if st.button(
                        ex["label"],
                        key=f"ex_btn_{idx}",
                        type="primary" if is_sel else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["selected_example_idx"] = idx
                        st.session_state["last_input_text"] = ex["text"]
                        st.session_state["last_result"] = run_message(ex["tweet_id"], mode="replay", session_state=st.session_state)
                        st.rerun()

        with st.container(border=True):
            st.subheader("Message input")
            cfg = load_demo_config()
            max_chars = int(cfg.get("max_chars", 500))
            custom_text = st.text_area(
                "Customer message",
                value=st.session_state.get("last_input_text", ""),
                max_chars=max_chars,
                height=110,
                label_visibility="collapsed",
            )
            c_cnt, c_btn = st.columns([1, 2])
            with c_cnt:
                st.caption(f"{len(custom_text)} / {max_chars}")
            run_mode = "live" if live_ready else "replay"
            btn_text = "Run live agent" if live_ready else "Match nearest cached example"
            with c_btn:
                if st.button(btn_text, type="primary", use_container_width=True):
                    st.session_state["last_input_text"] = custom_text
                    if run_mode == "live":
                        from demo.app import load_embedder
                        with st.status("Running live agent...", expanded=True) as status:
                            st.write("Loading embedding model and embedding query...")
                            embedder = load_embedder()
                            list(embedder.embed([custom_text[:500]]))
                            st.write("Running intent, severity, and reply generation...")
                            st.session_state["last_result"] = run_message(
                                custom_text,
                                mode="live",
                                session_state=st.session_state,
                            )
                            status.update(label="Analysis complete", state="complete", expanded=False)
                    else:
                        st.session_state["last_result"] = run_message(
                            custom_text,
                            mode="replay",
                            session_state=st.session_state,
                        )

    with right:
        if "last_result" in st.session_state:
            _render_result_card(st.session_state["last_result"])


def render_judge_check(metrics: Dict[str, Any]) -> None:
    st.title("Judge check: LLM-as-a-judge vs human ratings")
    st.write("Calibrated on 60 replies scored blind by a human rater and the Qwen judge model.")

    judge_data = metrics.get("judge", {})
    c1, c2, c3 = st.columns(3)
    for col, (dim, title) in zip([c1, c2, c3], [("actionability", "Actionability"), ("groundedness", "Groundedness"), ("brand", "Brand voice")]):
        d = judge_data.get(dim, {})
        trusted = bool(d.get("trusted", False))
        with col:
            with st.container(border=True):
                st.subheader(title)
                if trusted:
                    st.markdown('<span class="sl-pill-live">Trusted</span>', unsafe_allow_html=True)
                else:
                    st.markdown('<span class="sl-pill-replay">Not trusted (directional)</span>', unsafe_allow_html=True)
                st.metric("Weighted kappa", f"{d.get('kappa_w', 0.0):.3f}")
                st.caption(f"Mean: {d.get('mean', 0.0)} / 4 | Exact: {d.get('exact_pct', 0.0)}% | Within-1: {d.get('within1_pct', 0.0)}%")
                if not trusted:
                    st.caption(d.get("trust_reason", ""))

    rows = []
    for dim, title in [
        ("actionability", "Actionability"),
        ("groundedness", "Groundedness"),
        ("brand", "Brand voice"),
    ]:
        d = judge_data.get(dim, {})
        rows.append({
            "Dimension": title,
            "Trusted": "Yes" if d.get("trusted", False) else "No (directional only)",
            "Mean (out of 4)": d.get("mean", 0.0),
            "Weighted kappa": d.get("kappa_w", 0.0),
            "Exact match %": f"{d.get('exact_pct', 0.0)}%",
            "Within-1 %": f"{d.get('within1_pct', 0.0)}%",
            "Notes": d.get("trust_reason", ""),
        })

    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_how_it_works() -> None:
    st.title("How it works")
    st.markdown(
        '<div class="sl-pipe-grid">'
        '<div class="sl-pipe-node"><div class="sl-pipe-step">STEP 01</div><strong>Customer message</strong>Inbound Verizon FiOS support tweet enters both analysis paths simultaneously.</div>'
        '<div class="sl-pipe-node"><div class="sl-pipe-step">STEP 02</div><strong>Path A: Intent + reply</strong>Retrieves top 5 historical replies, classifies intent, and drafts a grounded reply.</div>'
        '<div class="sl-pipe-node"><div class="sl-pipe-step">STEP 03</div><strong>Path B: Severity check</strong>Screens raw text independently for hazards, medical, 48h+ outage, legal, or business stoppage.</div>'
        '<div class="sl-pipe-node"><div class="sl-pipe-step">STEP 04</div><strong>Deterministic routing</strong>Escalate if severity trigger exists or intent requires a human queue; otherwise auto-handle.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    report_path = ROOT_DIR / "REPORT.md"
    decisions_path = ROOT_DIR / "DECISIONS.md"

    with st.container(border=True):
        st.subheader("Top 5 failure modes")
        st.markdown(_extract_markdown_section(report_path, "Top 5 Failure Modes"))

    with st.container(border=True):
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
