# SupportLens

An AI customer-support triage and reply-drafting agent for `@VerizonSupport` evaluated against a hand-labeled test set, two baselines, and a human-checked judge.

[![Live Demo](https://img.shields.io/badge/demo-live-blue)](https://supportlens-4vzrcjh9bgbw8vjkyvmbtx.streamlit.app/)
[![CI](https://github.com/wayalbhushan/SupportLens/actions/workflows/ci.yml/badge.svg)](https://github.com/wayalbhushan/SupportLens/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Try it live: [https://supportlens-4vzrcjh9bgbw8vjkyvmbtx.streamlit.app/](https://supportlens-4vzrcjh9bgbw8vjkyvmbtx.streamlit.app/) (free hosting; first load after idle can take about a minute).

## What it does

- Classifies an inbound customer tweet into one of eight empirical support intents.
- Drafts a reply grounded in top retrieved past `@VerizonSupport` replies.
- Decides `AUTO` or `ESCALATE` with an explicit reason code, combining intent policy with an independent safety and severity check.

## Results

<!-- RESULTS:START -->
Measured on Stratum A (unbiased random sample, n = 120):

| Metric | Baseline 1 (Keyword) | Baseline 2 (TF-IDF + LogReg) | SupportLens Agent |
| :--- | :---: | :---: | :---: |
| Intent accuracy | 48.3% [39.6, 57.2] | 47.5% [38.8, 56.4] | **77.5%** [69.2, 84.1] |
| Macro-F1 | 0.466 [0.351, 0.552] | 0.433 [0.33, 0.523] | **0.71** [0.568, 0.804] |
| Escalation precision | 22.5% [15.9, 30.8] | 70.6% [46.9, 86.7] | **95.0%** [76.4, 99.1] |
| Escalation recall | 100.0% [87.5, 100.0] | 44.4% [27.6, 62.7] | **70.4%** [51.5, 84.1] |

Reply quality (n = 176 evaluated replies, 1-4 scale): Actionability **2.93** (kappa_w = 0.637), Groundedness **2.82** (kappa_w = 0.252), Brand voice **2.44** (kappa_w = 0.273).

SupportLens beats both baselines on intent accuracy (77.5% vs 48.3% and 47.5%) and sends very few wrong tickets to humans (95.0% precision), but its biggest caveat is missing 29.6% of tweets that needed a human (70.4% recall) - see [What the headline number hides](#what-the-headline-number-hides).
<!-- RESULTS:END -->

## Architecture

```mermaid
flowchart LR
    M[Customer message] --> R[Retrieve top 5 past replies]
    M --> B[Independent severity check]
    R --> A[One LLM call: intent + reply draft]
    A --> G[Deterministic rule: severity or escalating intent]
    B --> G
    G --> O[AUTO or ESCALATE + reason + reply]
```

## How I know it works

- **Golden set:** Hand-labeled 200-item test set split into an unbiased natural random sample (Stratum A) and a targeted oversample of rare intents and severity cases (Stratum B) in [data/golden/golden_labeled.csv](data/golden/golden_labeled.csv), governed by [LABELING_GUIDE.md](LABELING_GUIDE.md).
- **Baselines:** Evaluated against a trivial keyword matcher and a weakly supervised TF-IDF + Logistic Regression baseline in [data/processed/baseline_results.md](data/processed/baseline_results.md) and [data/processed/agent_results.md](data/processed/agent_results.md).
- **Judge vs human agreement:** Replies are scored against [rubric/judge_rubric.md](rubric/judge_rubric.md) by a separate model family (`qwen/qwen3.8-27b`) and checked against blind human ratings in [data/golden/calibration_agreement_results_rev1.csv](data/golden/calibration_agreement_results_rev1.csv).

## What the headline number hides

- **Weak-label validation mirage:** Baseline 2 scored much higher on a weak-label validation split than on the clean human-labeled golden set because weak-label validation only measures agreement with heuristics.
- **High escalation precision masks missed escalations:** Precision is high because the agent escalates conservatively, so recall is the bottleneck where genuine customer issues slip into automated handling.
- **Groundedness scores plateau regardless of retrieval similarity:** Most top retrieved tweets have cosine similarity below half, so groundedness reflects prompt guidelines more than historical snippet copying.
- **Calibration agreement was measured on a stress-test sample:** Human-judge agreement was measured on a sample enriched with failure cases; only actionability reached substantial agreement while groundedness and brand voice reached fair agreement.
- **Wireline-only scope:** Mobile and wireless messages were filtered out upstream, so none of these numbers generalize to wireless support.

### Top 5 failure modes

1. **Escalation sink in `other` and `complaint_no_request`:** Aggressive or colloquial billing and account messages get routed to non-escalating classes, driving most under-escalations.
2. **Legal and regulatory recall shortfall:** Frozen headline legal recall is low, and auditing the golden set uncovered one annotator rule violation (`GS-199`) alongside rhetorical hyperbole (`GS-185`), kept transparently in [REPORT.md](REPORT.md).
3. **Intent-routing misses driving escalation misses:** Misclassifying an escalating intent (`account_access`, `appointment_installation`) into a technical defect drops human routing.
4. **Brand voice verbosity mismatch:** Drafted replies are formal paragraphs, while authentic `@VerizonSupport` tweets are short and conversational.
5. **Groundedness ceiling from low-similarity retrieval:** Lexical TF-IDF retrieval often returns weak matches, capping snippet grounding.

## Screenshots

<img src="docs/images/try-it.png" width="800" alt="Try it page with a result card"> <!-- SCREENSHOT: Try it page with a result card -->
Try it page with a selected example and full decision card.

<img src="docs/images/explorer.png" width="800" alt="Explorer filtered to unsafe auto-handles"> <!-- SCREENSHOT: Explorer filtered to unsafe auto-handles -->
Explorer filtered to unsafe auto-handles with side-by-side system comparison.

<img src="docs/images/tradeoff.png" width="800" alt="Trade-off slider"> <!-- SCREENSHOT: Trade-off slider -->
Trade-off slider showing auto-handle rate vs unsafe auto-handle rate on Stratum A.

<img src="docs/images/results.png" width="800" alt="Results table"> <!-- SCREENSHOT: Results table -->
Results table with confidence intervals, per-intent F1 chart, and confusion matrix.

<img src="docs/images/judge.png" width="800" alt="Judge check page"> <!-- SCREENSHOT: Judge check page -->
Judge check page comparing model scores against human ratings.

## Reproduce in under 15 minutes

All evaluation outputs and LLM caches are committed, so reproduction requires no API keys and no raw dataset download:

```bash
pip install -r requirements.txt
make test
make reproduce
make demo
```

## Repo map

- `demo/`: Streamlit public demo (`app.py`, `pages_eval.py`, `pages_info.py`, `requirements.txt`)
- `src/`: ingestion, cleaning, retrieval, dual-path agent, baselines, evaluation, and demo backend
- `scripts/`: demo data builder (`build_demo_data.py`), embedding check (`check_embed_match.py`), README sync (`sync_readme.py`)
- `data/demo/`: compact runtime bundle for the public app
- `data/golden/` & `data/processed/`: frozen golden labels, predictions, and evaluation reports
- `tests/`: unit and regression tests (`test_pipeline.py`, `test_demo_backend.py`)

<details>
<summary>Decision log</summary>

All 27 chronological engineering and evaluation decisions are recorded in [DECISIONS.md](DECISIONS.md).

</details>

<details open>
<summary>Top 5 failure modes (detail)</summary>

Full mechanisms, representative tweets, and metric reconciliations are documented in [REPORT.md](REPORT.md) Section 3.

</details>

<details>
<summary>What I chose not to build</summary>

- Wireless support (filtered upstream due to class imbalance).
- Multi-turn dialogue state (single inbound message to single routing/draft decision).
- Model fine-tuning (in-context retrieval over baked-in URLs and plans).
- Custom vector engine (off-the-shelf nearest neighbors).
- Secondary style metrics beyond groundedness, actionability, and brand voice.

</details>

<details>
<summary>Deploying your own copy</summary>

See [docs/DEPLOY.md](docs/DEPLOY.md) for Streamlit Community Cloud setup instructions.

</details>

## Credits and license

- **Dataset:** Customer Support on Twitter (Kaggle, thoughtvector) - follows the Kaggle dataset's own license.
- **Models & Libraries:** `sentence-transformers/all-MiniLM-L6-v2` (via `fastembed`), Google GenAI SDK, Groq SDK, Streamlit, scikit-learn, pandas.
- **AI assistants used:** Google Antigravity coding assistant for scaffolding and test execution, with manual audits documented in [REPORT.md](REPORT.md).
- **Code license:** MIT ([LICENSE](LICENSE)).

Built on public @VerizonSupport tweets from 2017 (Kaggle dataset). Not affiliated with Verizon. Replies are research output, not real support.
