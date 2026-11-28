"""
scripts/check_embed_match.py
----------------------------
Embed 20 index texts with fastembed and compare against stored float16 vectors
in data/demo/index_embeddings.npy. Prints mean cosine similarity.
"""

from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from fastembed import TextEmbedding

ROOT_DIR = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT_DIR / "data" / "demo"
CONFIG_PATH = ROOT_DIR / "config.yaml"


def main() -> None:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    model_name = cfg.get("demo", {}).get("embed_model", "sentence-transformers/all-MiniLM-L6-v2")

    records = pd.read_parquet(DEMO_DIR / "index_records.parquet")
    stored = np.load(DEMO_DIR / "index_embeddings.npy").astype(np.float32)

    n = min(20, len(records))
    texts = records["customer_text"].iloc[:n].fillna("").astype(str).tolist()
    embedder = TextEmbedding(model_name=model_name)
    fresh = np.array(list(embedder.embed(texts)), dtype=np.float32)
    norms = np.linalg.norm(fresh, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    fresh = fresh / norms

    cos_sims = np.sum(fresh * stored[:n], axis=1)
    mean_cos = float(np.mean(cos_sims))
    min_cos = float(np.min(cos_sims))
    print(f"Checked {n} index texts with {model_name}")
    print(f"Mean cosine similarity: {mean_cos:.6f} (min: {min_cos:.6f})")


if __name__ == "__main__":
    main()
