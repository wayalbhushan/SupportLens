# Demo inventory

Measured on branch `public` (branched from `ui-polish`).

## 1. UI framework, entry file, and existing components

- **Backend / UI server framework:** FastAPI (`app/main.py`, 20,919 bytes, 574 lines) served via Uvicorn on port 8000. No React, Next.js, database, auth, or analytics.
- **Entry file:** `app/main.py` (`serve_index()` serves `app/static/index.html` at `/`, mounts `/static` and `/fonts`).
- **Frontend files:**
  - `app/static/index.html` (28,712 bytes): Single scrolling page with 7 sections:
    1. Header (wordmark, section anchor links, GitHub source link)
    2. Intro (`h1`, lead text, 3-column facts row)
    3. Try it (`#try`): 4-example radiogroup, "Try your own message" disclosure, answer panel (`What the customer needs`, `Who handles it`, `Suggested reply`, and `See how it decided` disclosure)
    4. How it works (`#how`): static SVG pipeline diagram (desktop) / numbered list (mobile), 4 step descriptions
    5. Results (`#results`): slice switcher (`Random sample (120 tweets)` vs `All 200 tweets`), responsive SVG dot plot, benchmark comparison table, 3 reply-quality bars
    6. Limits (`#limits`): 4-item definition list covering recall vs precision, FiOS scope, low retrieval similarity, and judge reliability
    7. Explore (`#explore`): collapsible 200-item table with search, agent-vs-human disagreement filter, 10-row pagination, and native `<dialog>` row inspector
    8. Footer
  - `app/static/css/styles.css` (21,077 bytes): CSS custom properties on `:root`, light theme, self-hosted fonts.
  - `app/static/js/app.js` (27,136 bytes): Fetches `/api/health`, `/api/examples`, `/api/results`, and `/api/classify`.
  - `app/static/fonts/`: Self-hosted `Source Serif 4` and `IBM Plex Sans` `.woff2` files plus OFL license files (plus unused legacy `inter-variable.woff2`, 48,256 bytes).

## 2. Data files read by the app at runtime

At import time, `app/main.py` loads `DATASET_CACHE` via `load_full_dataset()` and `resolve_evidence_texts()` from `src/judge.py`. In live mode, `SupportLensOrchestrator` also uses `VerizonSupportRetriever` (`src/retrieval.py`) and `LLMClient` (`src/llm_client.py`).

| File path | Size (bytes) | Size (human) | When read |
| :--- | ---: | ---: | :--- |
| `data/processed/agent_full_judge_eval.csv` | 437,234 | 427.0 KB | Startup (`load_full_dataset`) |
| `data/processed/retrieval_corpus.csv` | 1,699,626 | 1.62 MB | Startup (`resolve_evidence_texts`) and live retrieval |
| `data/cache/llm_cache.json` | 450,166 | 439.6 KB | Startup (`src/llm_client.py` import) |
| `.env` (gitignored, optional) | 468 | 468 B | Startup (`load_dotenv()`) |

Note: `app/main.py` also hardcodes the `headline_comparison`, `judge_summary`, and `limits` dictionaries in `get_results()` rather than reading them from `data/processed/agent_results.md` or `data/processed/baseline_results.md` at runtime.

## 3. Offline and zero-key behavior

- Running `app.main` with `OFFLINE=1`, `DEMO_MODE=cached`, and API key environment variables unset succeeds.
- `/api/health` returns `mode: "cached"`, `live_inference_ready: false`, `cached_items_count: 200`. (Note: in local testing `load_dotenv()` still read `GROQ_API_KEYS` from the local `.env` file, setting `judge_api_ready: true` even when process env vars were cleared.)
- `/api/examples` returns all 4 curated examples and `/api/results` returns all 200 items with zero network calls.
- `/api/classify` replays matched cached examples with zero API calls; unmatched free-text input returns HTTP 422 in cached mode.

## 4. Local cold start time and peak RAM

Measured in Python on Windows (`OFFLINE=1`, `DEMO_MODE=cached`, importing `app.main` which executes `load_full_dataset()`):

- **Cold start (import `app.main`):** `19.357` seconds. Most of this time is spent calling `resolve_evidence_texts()` across all 200 rows at module import time.
- **Traced Python heap peak (`tracemalloc`):** `62.28` MB.
- **Process peak working set (`PeakWorkingSet64`):** `117.58` MB.

## 5. Laptop-specific dependencies and gaps

- **Absolute paths in app/src:** None found in `app/main.py` or `src/` runtime paths; relative paths assume the working directory is the repo root.
- **Gitignored files:**
  - `.env` (468 bytes): gitignored. Not needed for replay mode, only for live mode if env vars are not injected by the host.
  - `data/raw/twcs.csv` (516.5 MB) and `data/processed/tweets_clean.parquet` (463.8 MB): gitignored. Not read by the demo app at runtime.
  - `scratch/`: untracked local verification scripts and screenshots.
- **Branch/tag and layout differences vs the public-release spec:**
  - Existing codebase uses `src/` (not `supportlens/`), `data/processed/` (not `results/`), inline prompts (not `prompts/*.txt`), TF-IDF retrieval (not MiniLM), `Baseline 1 (Keyword)` / `Baseline 2 (Simple)` (not `B0-escalate` / `B0-auto` / `B1`), and deterministic routing without confidence scores (no 0.30-0.90 confidence threshold exists in `src/agent_orchestrator.py`).
  - `google-genai` (imported lazily in `src/llm_client.py` when `GEMINI_API_KEY` is set) is not listed in `requirements.txt`.

## 6. Proposed files to create or change in Stages 2 to 6

Adapted to the actual `src/`, `app/`, and `data/` layout (leaving `data/golden/*`, `data/processed/agent_results.md`, `data/processed/baseline_results.md`, `data/cache/*`, and `src/eval_agent.py` untouched):

- **Stage 2 (Demo backend & data bundle):**
  - `config.yaml` (new, `demo:` section for `max_chars`, `live_per_session`, `daily_live_cap`)
  - `src/demo_backend.py` (new, `run_message(text, mode, session_state)` with replay, live via `SupportLensOrchestrator`, caps, nearest-golden TF-IDF fallback, count-only logging)
  - `scripts/build_demo_data.py` (new, builds compact runtime artifacts under `data/demo/` including `examples.json`)
  - `data/demo/*` (generated read-only demo bundle)
  - `tests/test_demo_backend.py` (new, mocked LLM tests)
- **Stage 3 (App pages / UI updates):**
  - `app/main.py` (updated to read from `data/demo/` and delegate `/api/classify` to `src/demo_backend.py`)
  - `app/static/index.html`, `app/static/css/styles.css`, `app/static/js/app.js` (updated to surface all required views cleanly on desktop and phone widths, footer disclaimer on every view, and repo/tag links, reading numbers from `data/demo/` instead of hardcoded text)
- **Stage 4 (Deployment files):**
  - `deploy/space_README.md`, `scripts/build_space.sh`, `requirements-app.txt`, `Dockerfile`, `Makefile` targets (`demo`, `space`, `space-docker`)
- **Stage 5 (CI):**
  - `.github/workflows/ci.yml`
- **Stage 6 (README and repo polish):**
  - `README.md`, `scripts/sync_readme.py`, `LICENSE`, `docs/DEPLOY.md`, `docs/demo_qa.md`, `docs/images/.gitkeep`
