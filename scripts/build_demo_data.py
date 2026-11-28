"""
scripts/build_demo_data.py
--------------------------
Builds all compact runtime data artifacts under data/demo/ from committed
golden sets, predictions, baselines, calibration ratings, and retrieval corpus.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
import yaml
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import cohen_kappa_score, precision_recall_fscore_support
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.baseline_simple import (
    ESCALATION_DEFAULT_MAPPING,
    load_clean_pool_and_sample,
    weak_label_message,
)
from src.baseline_trivial import predict_trivial
from src.eval_agent import TAXONOMY_CLASSES
from src.keyword_dict import PRIORITY_ORDER

DEMO_DIR = ROOT_DIR / "data" / "demo"
GOLDEN_PATH = ROOT_DIR / "data" / "golden" / "golden_labeled.csv"
FULL_JUDGE_PATH = ROOT_DIR / "data" / "processed" / "agent_full_judge_eval.csv"
CORPUS_PATH = ROOT_DIR / "data" / "processed" / "retrieval_corpus.csv"
CALIBRATION_PATH = ROOT_DIR / "data" / "golden" / "calibration_agreement_results_rev1.csv"
CONFIG_PATH = ROOT_DIR / "config.yaml"

INTENT_DISPLAY = {
    "connectivity_issue": "Internet or Wi-Fi problem",
    "tv_content_access": "TV or channel problem",
    "billing_dispute": "Billing problem",
    "account_access": "Account or login problem",
    "appointment_installation": "Technician or installation",
    "complaint_no_request": "Complaint (no specific request)",
    "praise_thanks": "Praise or thanks",
    "other": "Out of scope / other",
}


def wilson_ci(successes: int, total: int, z: float = 1.96) -> List[float]:
    if total == 0:
        return [0.0, 0.0]
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * np.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return [round(max(0.0, center - half) * 100.0, 1), round(min(1.0, center + half) * 100.0, 1)]


def bootstrap_macro_f1_ci(y_true: np.ndarray, y_pred: np.ndarray, classes: List[str], n_boot: int = 500, seed: int = 42) -> List[float]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    scores = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        _, _, f1, _ = precision_recall_fscore_support(y_true[idx], y_pred[idx], labels=classes, zero_division=0)
        scores.append(float(np.mean(f1)))
    return [round(float(np.percentile(scores, 2.5)), 3), round(float(np.percentile(scores, 97.5)), 3)]


def compute_system_metrics(df: pd.DataFrame, intent_col: str, esc_col: str) -> Dict[str, Any]:
    y_true = df["true_intent"].astype(str).values
    y_pred = df[intent_col].astype(str).values
    e_true = df["true_escalate"].astype(bool).values
    e_pred = df[esc_col].astype(bool).values

    n = len(df)
    acc_hits = int(np.sum(y_true == y_pred))
    acc = round(acc_hits / n * 100.0, 1) if n else 0.0
    acc_ci = wilson_ci(acc_hits, n)

    p, r, f1, s = precision_recall_fscore_support(y_true, y_pred, labels=TAXONOMY_CLASSES, zero_division=0)
    macro_f1 = round(float(np.mean(f1)), 3)
    macro_f1_ci = bootstrap_macro_f1_ci(y_true, y_pred, TAXONOMY_CLASSES)

    tp = int(np.sum(e_true & e_pred))
    fp = int(np.sum(~e_true & e_pred))
    fn = int(np.sum(e_true & ~e_pred))
    prec = round(tp / (tp + fp) * 100.0, 1) if (tp + fp) else 0.0
    prec_ci = wilson_ci(tp, tp + fp)
    rec = round(tp / (tp + fn) * 100.0, 1) if (tp + fn) else 0.0
    rec_ci = wilson_ci(tp, tp + fn)
    esc_f1 = round((2 * tp) / (2 * tp + fp + fn), 3) if (2 * tp + fp + fn) else 0.0

    per_intent = {
        cls: {"f1": round(float(fv), 3), "support": int(sv)}
        for cls, fv, sv in zip(TAXONOMY_CLASSES, f1, s)
    }

    return {
        "n": int(n),
        "intent_accuracy": acc,
        "intent_accuracy_ci": acc_ci,
        "macro_f1": macro_f1,
        "macro_f1_ci": macro_f1_ci,
        "escalation_precision": prec,
        "escalation_precision_ci": prec_ci,
        "escalation_recall": rec,
        "escalation_recall_ci": rec_ci,
        "escalation_f1": esc_f1,
        "per_intent": per_intent,
    }


def resolve_evidence_list(ev_raw: Any, corpus_lookup: Dict[str, Dict[str, str]]) -> List[Dict[str, Any]]:
    import ast
    if isinstance(ev_raw, list):
        ids = ev_raw
    elif isinstance(ev_raw, str) and ev_raw.strip():
        try:
            ids = ast.literal_eval(ev_raw)
        except Exception:
            ids = []
    else:
        ids = []

    resolved = []
    for tid in ids:
        key = str(tid).strip()
        if key in corpus_lookup:
            resolved.append(corpus_lookup[key])
    return resolved


def build_baselines(golden_df: pd.DataFrame) -> Tuple[List[str], List[bool], List[str], List[bool]]:
    triv_preds = [predict_trivial(t) for t in golden_df["text_clean"]]
    triv_intents = [p[0] for p in triv_preds]
    triv_escs = [bool(p[1]) for p in triv_preds]

    weak_df, _ = load_clean_pool_and_sample(sample_size=2500, random_state=42)
    weak_df["weak_intent"] = [weak_label_message(t) for t in weak_df["text_clean"]]
    X = np.array(weak_df["text_clean"].fillna("").astype(str).tolist(), dtype=object)
    y = np.array(weak_df["weak_intent"].tolist(), dtype=object)
    X_train, _, y_train, _ = train_test_split(X, y, test_size=0.20, random_state=42, stratify=y)

    vec = TfidfVectorizer(max_features=5000, stop_words="english", ngram_range=(1, 2))
    X_train_vec = vec.fit_transform(X_train)
    clf = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)
    clf.fit(X_train_vec, y_train)

    g_vec = vec.transform(golden_df["text_clean"].fillna("").astype(str).values)
    simple_intents = list(clf.predict(g_vec))
    simple_escs = [bool(ESCALATION_DEFAULT_MAPPING.get(lbl, False)) for lbl in simple_intents]
    return triv_intents, triv_escs, simple_intents, simple_escs


def main():
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    embed_model = cfg.get("demo", {}).get("embed_model", "sentence-transformers/all-MiniLM-L6-v2")

    # 1. Load source tables
    golden_df = pd.read_csv(GOLDEN_PATH)
    pred_df = pd.read_csv(FULL_JUDGE_PATH).fillna({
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
    corpus_df = pd.read_csv(CORPUS_PATH)
    cal_df = pd.read_csv(CALIBRATION_PATH)

    # 2. Save compact index records and compute float16 MiniLM embeddings
    corpus_df["customer_tweet_id"] = corpus_df["customer_tweet_id"].astype(str)
    corpus_df["brand_tweet_id"] = corpus_df["brand_tweet_id"].astype(str)
    corpus_df.to_parquet(DEMO_DIR / "index_records.parquet", index=False)

    print(f"[build_demo_data] Embedding {len(corpus_df)} index texts with {embed_model}...")
    from fastembed import TextEmbedding

    embedder = TextEmbedding(model_name=embed_model)
    vecs = np.array(list(embedder.embed(corpus_df["customer_text"].fillna("").astype(str).tolist())), dtype=np.float32)
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    vecs = (vecs / norms).astype(np.float16)
    np.save(DEMO_DIR / "index_embeddings.npy", vecs)

    # Build corpus lookup for pre-resolving evidence on golden items
    corpus_lookup = {}
    for _, r in corpus_df.iterrows():
        entry = {
            "tweet_id": str(r["customer_tweet_id"]),
            "customer_text": str(r["customer_text"]),
            "brand_reply": str(r["brand_reply"]),
        }
        corpus_lookup[str(r["customer_tweet_id"])] = entry
        corpus_lookup[str(r["brand_tweet_id"])] = entry

    pred_df["resolved_evidence_json"] = [
        json.dumps(resolve_evidence_list(ev, corpus_lookup), ensure_ascii=False)
        for ev in pred_df["evidence_used"]
    ]

    # 3. Add baseline predictions aligned to golden_df order
    triv_int, triv_esc, simp_int, simp_esc = build_baselines(golden_df)
    base_map = pd.DataFrame({
        "tweet_id": golden_df["tweet_id"],
        "triv_pred_intent": triv_int,
        "triv_pred_escalate": triv_esc,
        "simple_pred_intent": simp_int,
        "simple_pred_escalate": simp_esc,
    })
    merged = pred_df.merge(base_map, on="tweet_id", how="left")
    merged.to_parquet(DEMO_DIR / "predictions.parquet", index=False)
    golden_df.to_parquet(DEMO_DIR / "golden.parquet", index=False)
    cal_df.to_parquet(DEMO_DIR / "calibration.parquet", index=False)

    # 4. Compute metrics.json from data
    stratum_a = merged[merged["stratum"] == "A"]
    metrics: Dict[str, Any] = {"stratum_a": {}, "blended": {}, "judge": {}}
    for label, sub in [("stratum_a", stratum_a), ("blended", merged)]:
        metrics[label] = {
            "baseline_trivial": compute_system_metrics(sub, "triv_pred_intent", "triv_pred_escalate"),
            "baseline_simple": compute_system_metrics(sub, "simple_pred_intent", "simple_pred_escalate"),
            "agent": compute_system_metrics(sub, "pred_intent", "pred_escalate"),
        }

    # Judge summary & calibration agreement
    eval_sub = merged[merged["is_evaluated"] == True]
    for dim, j_col, h_col in [
        ("groundedness", "judge_groundedness", "human_groundedness"),
        ("actionability", "judge_actionability", "human_actionability"),
        ("brand", "judge_brand", "human_brand"),
    ]:
        scores = eval_sub[j_col].astype(float)
        j_cal = cal_df[j_col].astype(int).values
        h_cal = cal_df[h_col].astype(int).values
        kw = round(float(cohen_kappa_score(h_cal, j_cal, weights="quadratic")), 3)
        exact = round(float(np.mean(h_cal == j_cal) * 100.0), 1)
        within1 = round(float(np.mean(np.abs(h_cal - j_cal) <= 1) * 100.0), 1)
        trusted = kw >= 0.40
        reason = (
            "Substantial agreement with human raters."
            if trusted
            else f"Fair agreement only (kappa_w={kw}) on the 60-item stress-test calibration set; treat as directional."
        )
        metrics["judge"][dim] = {
            "n": int(len(scores)),
            "mean": round(float(scores.mean()), 2),
            "std": round(float(scores.std(ddof=1)), 2),
            "median": round(float(scores.median()), 1),
            "ge3_pct": round(float((scores >= 3).mean() * 100.0), 1),
            "eq4_pct": round(float((scores == 4).mean() * 100.0), 1),
            "kappa_w": kw,
            "exact_pct": exact,
            "within1_pct": within1,
            "trusted": trusted,
            "trust_reason": reason,
        }

    with open(DEMO_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    # 5. Build examples.json: 1 correct Stratum A per intent + 1 wrong Stratum A (seed 42)
    rng = np.random.default_rng(42)
    examples = []
    for intent_cls in TAXONOMY_CLASSES:
        candidates = stratum_a[
            (stratum_a["true_intent"] == intent_cls)
            & (stratum_a["intent_correct"] == True)
            & (stratum_a["escalate_correct"] == True)
        ]
        if candidates.empty:
            candidates = stratum_a[stratum_a["true_intent"] == intent_cls]
        pick = candidates.iloc[int(rng.integers(0, len(candidates)))]
        examples.append({
            "label": INTENT_DISPLAY.get(intent_cls, intent_cls),
            "tweet_id": str(pick["tweet_id"]),
            "text": str(pick["text_clean"]),
            "true_intent": str(pick["true_intent"]),
            "is_wrong_case": False,
        })

    wrong_candidates = stratum_a[(stratum_a["intent_correct"] == False) | (stratum_a["escalate_correct"] == False)]
    wrong_pick = wrong_candidates.iloc[int(rng.integers(0, len(wrong_candidates)))]
    examples.append({
        "label": "A case the agent gets wrong",
        "tweet_id": str(wrong_pick["tweet_id"]),
        "text": str(wrong_pick["text_clean"]),
        "true_intent": str(wrong_pick["true_intent"]),
        "is_wrong_case": True,
    })

    with open(DEMO_DIR / "examples.json", "w", encoding="utf-8") as f:
        json.dump(examples, f, indent=2, ensure_ascii=False)

    total_bytes = sum(p.stat().st_size for p in DEMO_DIR.iterdir() if p.is_file())
    print(f"[build_demo_data] Built {len(list(DEMO_DIR.iterdir()))} files in {DEMO_DIR}")
    print(f"[build_demo_data] Total data/demo/ size: {total_bytes / (1024 * 1024):.2f} MB ({total_bytes} bytes)")


if __name__ == "__main__":
    main()
