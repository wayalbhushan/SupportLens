# Deploying SupportLens on Streamlit Community Cloud

Follow these steps to deploy your own copy of the SupportLens demo on Streamlit Community Cloud (free tier, 1 GB RAM limit).

## 1. Fork or push the repository

1. Push the `public` branch to your GitHub account.
2. Confirm that `data/demo/` is present in the repository (built via `python scripts/build_demo_data.py`, ~6.8 MB total).

## 2. Create the Streamlit app

1. Sign in at [share.streamlit.io](https://share.streamlit.io/) with your GitHub account.
2. Click **New app** and select your repository and branch (`public`).
3. Set **Main file path** to `demo/app.py`.
4. Streamlit Community Cloud automatically detects `demo/requirements.txt`? If not, point Python dependencies to `demo/requirements.txt` (or copy it to `requirements.txt` in your fork if your root `requirements.txt` differs). Note: `demo/requirements.txt` excludes PyTorch and `sentence-transformers` so the app stays under the 1 GB memory cap.

## 3. Configure secrets (optional, for live mode)

By default, with no API key set, the app runs in **replay-only mode** using committed golden-set outputs and costs nothing.

To enable live single-message inference:
1. Open **App settings** -> **Secrets** in Streamlit Community Cloud.
2. Add your Gemini API key:
   ```toml
   GEMINI_API_KEY = "your-gemini-api-key"
   ```
3. Save and reboot the app. Live requests are capped at 5 per visitor session and 200 per day in memory (configured in `config.yaml`).

## 4. Local verification before deploying

```bash
make demo
```
Or with a fresh virtual environment from `demo/requirements.txt`:

```bash
python -m venv .venv-demo
.venv-demo\Scripts\activate  # On Linux/macOS: source .venv-demo/bin/activate
pip install -r demo/requirements.txt
streamlit run demo/app.py
```
