from functools import lru_cache

from .settings import MODEL, REVISION


@lru_cache(maxsize=1)
def get_model():
    from sentence_transformers import SentenceTransformer

    from huggingface_hub import snapshot_download

    try:
        folder = snapshot_download(
            MODEL, revision=REVISION, max_workers=1,
            allow_patterns=["*.json", "model.safetensors", "vocab.txt"],
        )
        return SentenceTransformer(folder, device="cpu", local_files_only=True)
    except Exception as exc:
        raise RuntimeError("Cannot load MiniLM.") from exc

def encode(model, texts):
    return model.encode(texts, normalize_embeddings=True, convert_to_numpy=True,
                        show_progress_bar=False).astype("float32", copy=False)

