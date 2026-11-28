"""
scripts/sync_readme.py
----------------------
Populates the <!-- RESULTS:START --> ... <!-- RESULTS:END --> block in README.md
directly from data/demo/metrics.json (never typed by hand).
"""

import json
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT_DIR / "data" / "demo" / "metrics.json"
README_PATH = ROOT_DIR / "README.md"

START_MARKER = "<!-- RESULTS:START -->"
END_MARKER = "<!-- RESULTS:END -->"


def build_results_block(metrics: dict) -> str:
    sa = metrics["stratum_a"]
    kw = sa["baseline_trivial"]
    ml = sa["baseline_simple"]
    ag = sa["agent"]
    jg = metrics["judge"]

    lines = [
        f"Measured on Stratum A (unbiased random sample, n = {ag['n']}):",
        "",
        "| Metric | Baseline 1 (Keyword) | Baseline 2 (TF-IDF + LogReg) | SupportLens Agent |",
        "| :--- | :---: | :---: | :---: |",
        f"| Intent accuracy | {kw['intent_accuracy']}% {kw['intent_accuracy_ci']} | {ml['intent_accuracy']}% {ml['intent_accuracy_ci']} | **{ag['intent_accuracy']}%** {ag['intent_accuracy_ci']} |",
        f"| Macro-F1 | {kw['macro_f1']} {kw['macro_f1_ci']} | {ml['macro_f1']} {ml['macro_f1_ci']} | **{ag['macro_f1']}** {ag['macro_f1_ci']} |",
        f"| Escalation precision | {kw['escalation_precision']}% {kw['escalation_precision_ci']} | {ml['escalation_precision']}% {ml['escalation_precision_ci']} | **{ag['escalation_precision']}%** {ag['escalation_precision_ci']} |",
        f"| Escalation recall | {kw['escalation_recall']}% {kw['escalation_recall_ci']} | {ml['escalation_recall']}% {ml['escalation_recall_ci']} | **{ag['escalation_recall']}%** {ag['escalation_recall_ci']} |",
        "",
        f"Reply quality (n = {jg['groundedness']['n']} evaluated replies, 1-4 scale): "
        f"Actionability **{jg['actionability']['mean']}** (kappa_w = {jg['actionability']['kappa_w']}), "
        f"Groundedness **{jg['groundedness']['mean']}** (kappa_w = {jg['groundedness']['kappa_w']}), "
        f"Brand voice **{jg['brand']['mean']}** (kappa_w = {jg['brand']['kappa_w']}).",
        "",
        f"SupportLens beats both baselines on intent accuracy ({ag['intent_accuracy']}% vs {kw['intent_accuracy']}% and {ml['intent_accuracy']}%) "
        f"and sends very few wrong tickets to humans ({ag['escalation_precision']}% precision), "
        f"but its biggest caveat is missing {round(100.0 - ag['escalation_recall'], 1)}% of tweets that needed a human ({ag['escalation_recall']}% recall) "
        f"- see [What the headline number hides](#what-the-headline-number-hides).",
    ]
    return "\n".join(lines)


def main() -> None:
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    readme = README_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        flags=re.DOTALL,
    )
    if not pattern.search(readme):
        raise RuntimeError("RESULTS markers not found in README.md")
    block = f"{START_MARKER}\n{build_results_block(metrics)}\n{END_MARKER}"
    updated = pattern.sub(block, readme, count=1)
    README_PATH.write_text(updated, encoding="utf-8")
    print("Updated README.md RESULTS block from data/demo/metrics.json.")


if __name__ == "__main__":
    main()
