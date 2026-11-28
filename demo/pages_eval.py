"""
demo/pages_eval.py
------------------
Results, Trade-off, and Explorer pages for the SupportLens Streamlit demo.
"""

from typing import Any, Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

TAXONOMY_CLASSES = [
    "account_access",
    "appointment_installation",
    "billing_dispute",
    "tv_content_access",
    "connectivity_issue",
    "praise_thanks",
    "complaint_no_request",
    "other",
]


def render_results(metrics: Dict[str, Any], pred_df: pd.DataFrame) -> None:
    st.header("Results on Stratum A (unbiased random sample)")
    sa = metrics.get("stratum_a", {})
    n_sa = sa.get("agent", {}).get("n", 120)
    st.write(f"All headline numbers are measured on the unbiased Stratum A random sample (n = {n_sa}).")

    rows = []
    for key, label in [
        ("baseline_trivial", "Baseline 1 (Keyword)"),
        ("baseline_simple", "Baseline 2 (TF-IDF + LogReg)"),
        ("agent", "SupportLens Agent"),
    ]:
        m = sa.get(key, {})
        rows.append({
            "System": label,
            "n": m.get("n", n_sa),
            "Intent accuracy %": f"{m.get('intent_accuracy', 0.0)}% {m.get('intent_accuracy_ci', [0, 0])}",
            "Macro-F1": f"{m.get('macro_f1', 0.0)} {m.get('macro_f1_ci', [0, 0])}",
            "Escalation precision %": f"{m.get('escalation_precision', 0.0)}% {m.get('escalation_precision_ci', [0, 0])}",
            "Escalation recall %": f"{m.get('escalation_recall', 0.0)}% {m.get('escalation_recall_ci', [0, 0])}",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # Per-intent F1 bar chart
    st.subheader("Per-intent F1 score (Stratum A)")
    agent_pi = sa.get("agent", {}).get("per_intent", {})
    f1_df = pd.DataFrame([
        {
            "Intent": cls,
            "F1": agent_pi.get(cls, {}).get("f1", 0.0),
            "Support (n)": agent_pi.get(cls, {}).get("support", 0),
        }
        for cls in TAXONOMY_CLASSES
    ])
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.barh(f1_df["Intent"], f1_df["F1"], color="#1D3FBB")
    ax.set_xlim(0, 1.0)
    ax.set_xlabel("F1 score")
    ax.invert_yaxis()
    for i, (val, sup) in enumerate(zip(f1_df["F1"], f1_df["Support (n)"])):
        ax.text(val + 0.02, i, f"{val:.3f} (n={sup})", va="center", fontsize=8)
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

    # Confusion matrix image on Stratum A
    from sklearn.metrics import confusion_matrix
    st.subheader("Confusion matrix (Stratum A, n = 120)")
    sub = pred_df[pred_df["stratum"] == "A"]
    cm = confusion_matrix(sub["true_intent"].astype(str), sub["pred_intent"].astype(str), labels=TAXONOMY_CLASSES)
    short = ["acc", "appt", "bill", "tv", "conn", "praise", "compl", "other"]
    fig_cm, ax_cm = plt.subplots(figsize=(6.5, 5))
    im = ax_cm.imshow(cm, cmap="Blues")
    ax_cm.set_xticks(range(len(short)))
    ax_cm.set_yticks(range(len(short)))
    ax_cm.set_xticklabels(short, rotation=35, ha="right", fontsize=8)
    ax_cm.set_yticklabels(short, fontsize=8)
    ax_cm.set_xlabel("Predicted intent")
    ax_cm.set_ylabel("True intent")
    for i in range(len(short)):
        for j in range(len(short)):
            val = cm[i, j]
            color = "white" if val > cm.max() * 0.5 else "black"
            ax_cm.text(j, i, str(val), ha="center", va="center", color=color, fontsize=8)
    plt.colorbar(im, ax=ax_cm, fraction=0.046, pad=0.04)
    plt.tight_layout()
    st.pyplot(fig_cm)
    plt.close(fig_cm)


def render_tradeoff(pred_df: pd.DataFrame) -> None:
    st.header("Escalation trade-off analysis")
    st.write(
        "SupportLens uses deterministic dual-path routing rather than a confidence score. "
        "Below you can test gating automatic replies on retrieval similarity: if a message is not escalated "
        "by intent or severity, it only auto-handles when retrieval similarity meets the slider threshold."
    )

    from src.eval_agent import compute_binary_metrics
    sub = pred_df[pred_df["stratum"] == "A"].copy()
    threshold = st.slider(
        "Minimum retrieval similarity required to auto-handle",
        min_value=0.30,
        max_value=0.90,
        value=0.50,
        step=0.05,
    )

    y_true = sub["true_escalate"].astype(bool).tolist()
    base_pred = sub["pred_escalate"].astype(bool).tolist()
    sims = sub["retrieval_similarity"].astype(float).tolist()

    # Deterministic policy (no similarity gate)
    base_p, base_r, _ = compute_binary_metrics(y_true, base_pred)
    base_auto_rate = float(np.mean([not p for p in base_pred]) * 100.0)
    base_unsafe = float(np.mean([t and (not p) for t, p in zip(y_true, base_pred)]) * 100.0)

    # Similarity-gated policy
    gated_pred = [p or (s < threshold) for p, s in zip(base_pred, sims)]
    g_p, g_r, _ = compute_binary_metrics(y_true, gated_pred)
    g_auto_rate = float(np.mean([not p for p in gated_pred]) * 100.0)
    g_unsafe = float(np.mean([t and (not p) for t, p in zip(y_true, gated_pred)]) * 100.0)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Auto-handle rate", f"{g_auto_rate:.1f}%", delta=f"{g_auto_rate - base_auto_rate:+.1f}% vs base")
    c2.metric("Unsafe auto-handle rate", f"{g_unsafe:.1f}%", delta=f"{g_unsafe - base_unsafe:+.1f}% vs base", delta_color="inverse")
    c3.metric("Escalation recall", f"{g_r * 100:.1f}%")
    c4.metric("Escalation precision", f"{g_p * 100:.1f}%")

    st.caption(
        f"Configured deterministic baseline (no similarity gate): auto-handle {base_auto_rate:.1f}%, "
        f"unsafe auto-handle {base_unsafe:.1f}%, recall {base_r * 100:.1f}%, precision {base_p * 100:.1f}%."
    )
    st.caption("Analysis on 120 items with wide error bars. Not used to pick the threshold.")


def render_explorer(pred_df: pd.DataFrame) -> None:
    st.header("Golden set explorer (all 200 items)")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        system = st.selectbox(
            "System",
            ["SupportLens Agent", "Baseline 1 (Keyword)", "Baseline 2 (TF-IDF + LogReg)"],
        )
    with c2:
        intent_filter = st.selectbox("Gold intent", ["All"] + TAXONOMY_CLASSES)
    with c3:
        correct_filter = st.selectbox("Correctness", ["All", "Correct only", "Wrong only"])
    with c4:
        unsafe_only = st.checkbox("Unsafe auto-handle only")

    df = pred_df.copy()
    if system == "SupportLens Agent":
        intent_col, esc_col = "pred_intent", "pred_escalate"
    elif system == "Baseline 1 (Keyword)":
        intent_col, esc_col = "triv_pred_intent", "triv_pred_escalate"
    else:
        intent_col, esc_col = "simple_pred_intent", "simple_pred_escalate"

    if intent_filter != "All":
        df = df[df["true_intent"] == intent_filter]
    if correct_filter == "Correct only":
        df = df[df[intent_col] == df["true_intent"]]
    elif correct_filter == "Wrong only":
        df = df[df[intent_col] != df["true_intent"]]
    if unsafe_only:
        df = df[(df["true_escalate"] == True) & (df[esc_col] == False)]

    st.write(f"Showing {len(df)} of {len(pred_df)} items.")

    display_df = pd.DataFrame({
        "tweet_id": df["tweet_id"].astype(str),
        "stratum": df["stratum"],
        "gold_intent": df["true_intent"],
        "pred_intent": df[intent_col],
        "gold_escalate": df["true_escalate"].astype(bool),
        "pred_escalate": df[esc_col].astype(bool),
        "text_preview": df["text_clean"].astype(str).str.slice(0, 90),
    })
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    if not df.empty:
        selected_tid = st.selectbox("Inspect item by tweet_id", df["tweet_id"].astype(str).tolist())
        row = df[df["tweet_id"].astype(str) == selected_tid].iloc[0]

        st.subheader(f"Tweet {selected_tid} (Stratum {row['stratum']})")
        st.write(f"**Customer text:** {row['text_clean']}")
        st.write(f"**Gold labels:** intent `{row['true_intent']}`, escalate `{bool(row['true_escalate'])}`, severity `{row['true_severity']}`")

        comp = pd.DataFrame([
            {"System": "SupportLens Agent", "Intent": row["pred_intent"], "Escalate": bool(row["pred_escalate"])},
            {"System": "Baseline 1 (Keyword)", "Intent": row["triv_pred_intent"], "Escalate": bool(row["triv_pred_escalate"])},
            {"System": "Baseline 2 (TF-IDF + LogReg)", "Intent": row["simple_pred_intent"], "Escalate": bool(row["simple_pred_escalate"])},
        ])
        st.dataframe(comp, use_container_width=True, hide_index=True)

        st.write(f"**Agent drafted reply:** {row['reply_draft']}")
        if bool(row.get("is_evaluated", False)):
            st.write(
                f"**Judge scores:** Groundedness {int(row['judge_groundedness'])}/4, "
                f"Actionability {int(row['judge_actionability'])}/4, "
                f"Brand voice {int(row['judge_brand'])}/4"
            )
            st.caption(f"Groundedness reason: {row['judge_groundedness_reason']}")
            st.caption(f"Actionability reason: {row['judge_actionability_reason']}")
            st.caption(f"Brand reason: {row['judge_brand_reason']}")
        else:
            st.caption("Judge scores not evaluated for `other` intent predictions.")
