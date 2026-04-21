"""
Embedding uretimi.

Iki mod destekler (.env ile secilir):

1) Semantic (varsayilan, onerilen):
     EMBEDDING_PROVIDER=local_model
     LOCAL_EMBEDDING_MODE=semantic
     LOCAL_EMBEDDING_MODEL=intfloat/multilingual-e5-small
   sentence-transformers ile model yuklenir. E5 modeli bekledigi "query: ..."
   prefix'ini otomatik ekleriz. Vektor normalize.

2) Hash fallback (model indirmeden calisir ama kalite dusuk):
     EMBEDDING_PROVIDER=local
     LOCAL_EMBEDDING_MODE=hash
   SHA256 tabanli projection.

Dis api:
    embed_text(text) -> (provider, model, vector)   # pipeline bunu cagirir
    embed_text_local(text) -> vector                # retrieval.py bunu cagirir
    get_local_embedding_signature() -> str          # cache key icin

Not: Model @lru_cache ile tek sefer yuklenir, sonraki cagrilar ayni nesneyi kullanir.
"""

import hashlib
import os
from functools import lru_cache
from typing import List, Tuple


def _local_embedding(text: str, dimensions: int = 256) -> List[float]:
    vector = [0.0] * dimensions
    tokens = text.split()
    if not tokens:
        return vector
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dimensions
        sign = 1.0 if digest[2] % 2 == 0 else -1.0
        weight = 1.0 + (digest[3] / 255.0)
        vector[idx] += sign * weight
    norm = sum(v * v for v in vector) ** 0.5
    if norm > 0:
        vector = [v / norm for v in vector]
    return vector


def embed_text_local(text: str) -> List[float]:
    mode = os.getenv("LOCAL_EMBEDDING_MODE", "hash").strip().lower()
    if mode in {"semantic", "model"}:
        _, _, vector = _local_semantic_embedding(text)
        return vector
    dims = int(os.getenv("LOCAL_EMBEDDING_DIMENSIONS", "256"))
    return _local_embedding(text, dims)


def get_local_embedding_signature() -> str:
    provider = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
    mode = os.getenv("LOCAL_EMBEDDING_MODE", "hash").strip().lower()
    model = os.getenv("LOCAL_EMBEDDING_MODEL", "intfloat/multilingual-e5-small").strip()
    dims = os.getenv("LOCAL_EMBEDDING_DIMENSIONS", "256").strip()
    if provider in {"local_model", "local-semantic", "localsemantic"} or mode in {"semantic", "model"}:
        return "local_model|" + model
    return "local_hash|" + dims


@lru_cache(maxsize=1)
def _load_sentence_transformer():
    model_name = os.getenv("LOCAL_EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(model_name)
    except Exception:
        return None


def _local_semantic_embedding(text: str) -> Tuple[str, str, List[float]]:
    model_name = os.getenv("LOCAL_EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
    model = _load_sentence_transformer()
    if model is None:
        dims = int(os.getenv("LOCAL_EMBEDDING_DIMENSIONS", "256"))
        return "local", "hash-v1-fallback", _local_embedding(text, dims)
    prepared = text
    if "e5" in model_name.lower() and not prepared.startswith("query:"):
        prepared = "query: " + text
    vector = model.encode([prepared], normalize_embeddings=True)[0]
    return "local_model", model_name, [float(x) for x in vector.tolist()]


def embed_text(text: str) -> Tuple[str, str, List[float]]:
    provider = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
    if provider in {"local_model", "local-semantic", "localsemantic"}:
        return _local_semantic_embedding(text)
    dims = int(os.getenv("LOCAL_EMBEDDING_DIMENSIONS", "256"))
    return "local", "hash-v1", _local_embedding(text, dims)
