"""
Semantic retrieval + embedding + sorgu boru hatti (tek modul).

Onceki ayri dosyalar burada birlestirildi:
  - embedding.py   : embed_text, embed_text_local, get_local_embedding_signature
  - geo_tr.py      : il/ilce tokenlari ve query_touches_geo_name
  - sorgu_hatti.py : run_query_pipeline (normalize -> embed -> skor -> gate)

Asil API:
  - run_query_pipeline(user_query) -> NormalizeAndEmbedResponse
  - score_tables / score_columns / warm_schema_index / load_schema_terms
  - embed_text (sorgu vektoru + provider bilgisi)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Set, Tuple

from app.models import NormalizeAndEmbedResponse, ScoredColumn


# ---------------------------------------------------------------------------
# Embedding (eski app/services/embedding.py)
# ---------------------------------------------------------------------------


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


TR_ASCII_MAP = str.maketrans(
    {
        "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
        "Ç": "c", "Ğ": "g", "İ": "i", "I": "i", "Ö": "o", "Ş": "s", "Ü": "u",
    }
)


def to_ascii_lower(text: str) -> str:
    return text.lower().translate(TR_ASCII_MAP)


# ---------------------------------------------------------------------------
# Il / ilce geo yardimcilari (eski app/services/geo_tr.py)
# ---------------------------------------------------------------------------


def _il_ilce_json_path() -> str:
    base = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    return os.path.join(base, "data", "tr_il_ilce_source.json")


@lru_cache(maxsize=1)
def load_il_ilce_tokens() -> frozenset:
    path = _il_ilce_json_path()
    tokens: set[str] = set()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            data = None
        if isinstance(data, list):
            for prov in data:
                if not isinstance(prov, dict):
                    continue
                name = prov.get("name")
                if isinstance(name, str) and len(name) >= 2:
                    tokens.add(to_ascii_lower(name))
                for d in prov.get("districts") or []:
                    if isinstance(d, dict):
                        dn = d.get("name")
                        if isinstance(dn, str) and len(dn) >= 2:
                            tokens.add(to_ascii_lower(dn))
    return frozenset(tokens)


@lru_cache(maxsize=1)
def load_il_ilce_name_types() -> Dict[str, str]:
    path = _il_ilce_json_path()
    il_names: set[str] = set()
    ilce_names: set[str] = set()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            data = None
        if isinstance(data, list):
            for prov in data:
                if not isinstance(prov, dict):
                    continue
                name = prov.get("name")
                if isinstance(name, str) and len(name) >= 2:
                    il_names.add(to_ascii_lower(name))
                for d in prov.get("districts") or []:
                    if isinstance(d, dict):
                        dn = d.get("name")
                        if isinstance(dn, str) and len(dn) >= 2:
                            ilce_names.add(to_ascii_lower(dn))
    out: Dict[str, str] = {n: "il" for n in il_names}
    for n in ilce_names:
        out.setdefault(n, "ilce")
    return out


_LOCATIVE_SUFFIXES = (
    "dan", "den", "tan", "ten", "da", "de", "ta", "te",
    "daki", "dakiler", "deki", "dekiler", "taki", "takiler",
)


def token_variants_for_geo_match(token: str) -> Set[str]:
    t = str(token).strip().lower()
    out: Set[str] = {t}
    if len(t) < 4:
        return out
    for suf in _LOCATIVE_SUFFIXES:
        if len(t) > len(suf) + 2 and t.endswith(suf):
            out.add(t[: -len(suf)])
    return out


def query_touches_geo_name(query_tokens: List[str]) -> bool:
    geo = load_il_ilce_tokens()
    if not geo:
        return False
    for tok in query_tokens:
        for v in token_variants_for_geo_match(tok):
            if v in geo:
                return True
    return False


def split_identifier(value: str) -> Iterable[str]:
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value).split()
    for part in parts:
        normalized = to_ascii_lower(part.strip())
        if normalized:
            yield normalized


def schema_path() -> str:
    base_dir = os.path.dirname(os.path.dirname(__file__))
    return os.path.join(base_dir, "schema.json")


def cache_path() -> str:
    base_dir = os.path.dirname(os.path.dirname(__file__))
    cache_dir = os.path.join(base_dir, "cache")
    if not os.path.exists(cache_dir):
        os.makedirs(cache_dir)
    return os.path.join(cache_dir, "schema_index_cache.json")


@dataclass(frozen=True)
class EmbeddingMapEntry:
    """
    Retrieval vektoru icin takma ad / dogal dil ifadesi.

    hide_physical_id=False (varsayilan): phrase, mevcut tablo+kolon+tip+desc
    metninin ONUNE eklenir (PascalCase hala vektorde).

    hide_physical_id=True: vektor ve lex icin fiziksel kolon adinin parcalari
    kullanilmaz; sadece phrase + tip + description (+ tablo adi lex'te).
    API ciktisi ve SQL uretimi yine schema.json'daki gercek isimlerle kalir.
    """

    phrase: str
    hide_physical_id: bool = False


def _parse_embedding_map_entry(raw: object) -> Optional[EmbeddingMapEntry]:
    if isinstance(raw, str):
        s = raw.strip()
        return EmbeddingMapEntry(phrase=s) if s else None
    if isinstance(raw, dict):
        p = str(raw.get("phrase", "")).strip()
        if not p:
            return None
        hide = bool(raw.get("hide_physical_id"))
        return EmbeddingMapEntry(phrase=p, hide_physical_id=hide)
    return None


@lru_cache(maxsize=1)
def load_embedding_map() -> Tuple[Dict[str, EmbeddingMapEntry], Dict[Tuple[str, str], EmbeddingMapEntry]]:
    """
    app/embedding_map.json:

    - Tablo/kolon anahtarlari fiziksel isimler (SQL ile ayni).
    - Deger: string -> sadece phrase, prepend modu.
    - Deger: {"phrase": "...", "hide_physical_id": true} -> alias modu.
    """
    base_dir = os.path.dirname(os.path.dirname(__file__))
    path = os.path.join(base_dir, "embedding_map.json")
    if not os.path.exists(path):
        return {}, {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}, {}
    if not isinstance(data, dict):
        return {}, {}
    tables: Dict[str, EmbeddingMapEntry] = {}
    cols: Dict[Tuple[str, str], EmbeddingMapEntry] = {}
    for k, v in (data.get("tables") or {}).items():
        if not isinstance(k, str) or k.startswith("_"):
            continue
        entry = _parse_embedding_map_entry(v)
        if entry:
            tables[k.strip()] = entry
    for k, v in (data.get("columns") or {}).items():
        if not isinstance(k, str) or "." not in k or k.startswith("_"):
            continue
        t, c = k.split(".", 1)
        t, c = t.strip(), c.strip()
        if not t or not c:
            continue
        entry = _parse_embedding_map_entry(v)
        if entry:
            cols[(t, c)] = entry
    return tables, cols


@lru_cache(maxsize=1)
def load_schema_dict() -> Dict[str, object]:
    path = schema_path()
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_schema_terms() -> Set[str]:
    schema = load_schema_dict()
    if not schema:
        return set()
    terms: Set[str] = set()
    for table_name, table_meta in schema.items():
        terms.update(split_identifier(table_name))
        terms.add(to_ascii_lower(table_name))
        for column in table_meta.get("columns", []):
            column_name = column["name"] if isinstance(column, dict) else str(column)
            terms.update(split_identifier(column_name))
            terms.add(to_ascii_lower(column_name))
    return {t for t in terms if len(t) >= 2}


STOPWORDS = {
    "ve", "ile", "icin", "gore", "olan", "olanlar", "getir", "listele", "listesi",
    "mi", "mu", "mı", "mü", "ne", "kadar", "en", "son",
}


def tokenize(text: str) -> List[str]:
    parts = re.split(r"\s+", to_ascii_lower(text).strip())
    return [p for p in parts if p and p not in STOPWORDS and len(p) > 1]


def table_lex_text(table: str, column_names: List[str]) -> str:
    """Lexical eslemede kullanilacak temel metin (description HARIC)."""
    split_tokens: List[str] = []
    for name in [table] + column_names:
        split_tokens.extend(split_identifier(name))
    parts: List[str] = [to_ascii_lower(table)]
    parts.extend(to_ascii_lower(c) for c in column_names)
    parts.extend(split_tokens)
    return " ".join(parts)


def table_text(table: str, description: str, column_names: List[str]) -> str:
    """Embedding icin tam metin (description dahil)."""
    base = table_lex_text(table, column_names)
    if description:
        return base + " " + to_ascii_lower(description)
    return base


def column_lex_text(table: str, column_name: str, column_type: str) -> str:
    """Lexical eslemede kullanilacak temel metin (description HARIC)."""
    return " ".join(
        [to_ascii_lower(table), to_ascii_lower(column_name), to_ascii_lower(column_type), *list(split_identifier(column_name))]
    )


def column_text(table: str, column_name: str, column_type: str, description: str = "") -> str:
    """Embedding icin tam metin (description dahil)."""
    base = column_lex_text(table, column_name, column_type)
    if description:
        return base + " " + to_ascii_lower(description)
    return base


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _schema_cache_key() -> str:
    """
    Cache anahtari schema.json'in tam icerigine baglidir. Tek bir byte
    degisse (sinonim eklemek dahil) farkli bir anahtar uretir -> cache
    guvenli bir sekilde invalidate olur. Saniye hassasiyetli mtime
    yetersizdi, dosyayi acip sha256 hashi alıyoruz (~1ms, schema
    boyutu ~30KB).
    """
    import hashlib

    path = schema_path()
    if not os.path.exists(path):
        return "missing-schema"
    with open(path, "rb") as f:
        content_hash = hashlib.sha256(f.read()).hexdigest()[:16]
    base_dir = os.path.dirname(os.path.dirname(__file__))
    map_path = os.path.join(base_dir, "embedding_map.json")
    map_hash = "nomap"
    if os.path.exists(map_path):
        with open(map_path, "rb") as f:
            map_hash = hashlib.sha256(f.read()).hexdigest()[:16]
    embedding_sig = get_local_embedding_signature()
    return "|".join(["v7", embedding_sig, content_hash, map_hash])


def _read_index_cache(cache_key: str):
    path = cache_path()
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        if payload.get("cache_key") != cache_key:
            return None
        data = payload.get("index")
        if not isinstance(data, dict):
            return None
        if "tables" not in data or "columns" not in data:
            return None
        return data
    except Exception:
        return None


def _write_index_cache(cache_key: str, index: Dict[str, List[Dict[str, object]]]) -> None:
    with open(cache_path(), "w", encoding="utf-8") as f:
        json.dump({"cache_key": cache_key, "index": index}, f, ensure_ascii=False)


@lru_cache(maxsize=1)
def load_schema_index() -> Dict[str, List[Dict[str, object]]]:
    schema = load_schema_dict()
    if not schema:
        return {"tables": [], "columns": []}
    cache_key = _schema_cache_key()
    cached = _read_index_cache(cache_key)
    if cached is not None:
        return cached

    tbl_extra, col_extra = load_embedding_map()
    table_items: List[Dict[str, object]] = []
    column_items: List[Dict[str, object]] = []
    for table_name, table_meta in schema.items():
        columns = table_meta.get("columns", [])
        table_desc = str(table_meta.get("description", "")) if isinstance(table_meta, dict) else ""
        col_names = [c["name"] if isinstance(c, dict) and "name" in c else str(c) for c in columns]
        tbl_emb_text = table_text(table_name, table_desc, col_names)
        tbl_lex_text = table_lex_text(table_name, col_names)
        te = tbl_extra.get(table_name)
        if te:
            te_norm = to_ascii_lower(te.phrase)
            if te.hide_physical_id:
                tbl_emb_text = te_norm
                if table_desc:
                    tbl_emb_text += " " + to_ascii_lower(table_desc)
                tbl_lex_text = te_norm + " " + to_ascii_lower(table_name)
            else:
                tbl_emb_text = te_norm + " " + tbl_emb_text
                tbl_lex_text = tbl_lex_text + " " + te_norm
        table_items.append(
            {
                "name": table_name,
                "embedding": embed_text_local(tbl_emb_text),
                "tokens": tokenize(tbl_lex_text),
            }
        )
        for column in columns:
            if isinstance(column, dict):
                col_name = str(column.get("name", ""))
                col_type = str(column.get("type", "unknown"))
                col_desc = str(column.get("description", ""))
            else:
                col_name = str(column)
                col_type = "unknown"
                col_desc = ""
            col_emb_text = column_text(table_name, col_name, col_type, col_desc)
            col_lex_text = column_lex_text(table_name, col_name, col_type)
            ce = col_extra.get((table_name, col_name))
            if ce:
                ce_norm = to_ascii_lower(ce.phrase)
                if ce.hide_physical_id:
                    parts_emb = [ce_norm, to_ascii_lower(col_type)]
                    if col_desc:
                        parts_emb.append(to_ascii_lower(col_desc))
                    col_emb_text = " ".join(p for p in parts_emb if p)
                    col_lex_text = " ".join(
                        p
                        for p in (
                            to_ascii_lower(table_name),
                            to_ascii_lower(col_type),
                            ce_norm,
                        )
                        if p
                    )
                else:
                    col_emb_text = ce_norm + " " + col_emb_text
                    col_lex_text = col_lex_text + " " + ce_norm
            column_items.append(
                {
                    "table": table_name,
                    "column": col_name,
                    "type": col_type,
                    "embedding": embed_text_local(col_emb_text),
                    "tokens": tokenize(col_lex_text),
                }
            )

    index = {"tables": table_items, "columns": column_items}
    _write_index_cache(cache_key, index)
    return index


def warm_schema_index(force_rebuild: bool = False) -> None:
    if force_rebuild:
        load_schema_index.cache_clear()
        load_schema_dict.cache_clear()
        load_schema_terms.cache_clear()
        load_embedding_map.cache_clear()
        _load_synonyms_from_schema.cache_clear()
        all_column_hints.cache_clear()
        cache_file = cache_path()
        if os.path.exists(cache_file):
            os.remove(cache_file)
    load_schema_index()


def get_schema_item_counts() -> Tuple[int, int]:
    idx = load_schema_index()
    return len(idx["tables"]), len(idx["columns"])


@lru_cache(maxsize=1)
def _load_synonyms_from_schema() -> Tuple[
    Dict[str, Set[str]],
    Dict[str, Set[str]],
    Dict[Tuple[str, str], Set[str]],
    Dict[Tuple[str, str], Set[str]],
]:
    """
    schema.json icindeki `hints` ve `phrases` alanlarini okur; dort
    sozluk halinde doner:

        (table_hints, table_phrases, column_hints, column_phrases)

    - table_hints   : token-level overlap icin. Eski TABLE_HINTS.
    - table_phrases : substring match icin. Eski HUMAN_TABLE_KEYWORDS.
    - column_hints  : token-level overlap icin. Eski COLUMN_HINTS.
    - column_phrases: substring match icin. Eski HUMAN_COLUMN_KEYWORDS.

    Ayri iki alan tutulmasi kasitli: bir terim hem `hints` hem
    `phrases` icinde gorunurse iki boost birden alir; bu eski
    kalibrasyonla uyumlu.
    """
    schema = load_schema_dict()
    table_hints: Dict[str, Set[str]] = {}
    table_phrases: Dict[str, Set[str]] = {}
    column_hints: Dict[Tuple[str, str], Set[str]] = {}
    column_phrases: Dict[Tuple[str, str], Set[str]] = {}

    def _normalize_list(values: Iterable[str]) -> Set[str]:
        out: Set[str] = set()
        for v in values or []:
            n = to_ascii_lower(str(v).strip())
            if n:
                out.add(n)
        return out

    for table_name, table_meta in schema.items():
        if not isinstance(table_meta, dict):
            continue
        hints = _normalize_list(table_meta.get("hints", []))
        phrases = _normalize_list(table_meta.get("phrases", []))
        if hints:
            table_hints[table_name] = hints
        if phrases:
            table_phrases[table_name] = phrases

        for column in table_meta.get("columns", []):
            if not isinstance(column, dict):
                continue
            col_name = str(column.get("name", ""))
            key = (table_name, col_name)
            c_hints = _normalize_list(column.get("hints", []))
            c_phrases = _normalize_list(column.get("phrases", []))
            if c_hints:
                column_hints[key] = c_hints
            if c_phrases:
                column_phrases[key] = c_phrases

    return table_hints, table_phrases, column_hints, column_phrases


def _table_tokens(table_name: str) -> Set[str]:
    return _load_synonyms_from_schema()[0].get(table_name, set())


def _table_phrases(table_name: str) -> Set[str]:
    return _load_synonyms_from_schema()[1].get(table_name, set())


def _column_tokens(table: str, column: str) -> Set[str]:
    return _load_synonyms_from_schema()[2].get((table, column), set())


def _column_phrases(table: str, column: str) -> Set[str]:
    return _load_synonyms_from_schema()[3].get((table, column), set())


@lru_cache(maxsize=1)
def all_column_hints() -> Dict[Tuple[str, str], Set[str]]:
    hints: Dict[Tuple[str, str], Set[str]] = {}
    schema = load_schema_dict()
    for table_name, table_meta in schema.items():
        table_tokens = set(split_identifier(table_name))
        table_tokens.add(to_ascii_lower(table_name))
        for column in table_meta.get("columns", []):
            if isinstance(column, dict):
                col_name = str(column.get("name", ""))
                col_type = str(column.get("type", ""))
            else:
                col_name = str(column)
                col_type = ""
            key = (table_name, col_name)
            col_tokens = set(split_identifier(col_name))
            col_tokens.add(to_ascii_lower(col_name))
            if col_type:
                col_tokens.add(to_ascii_lower(col_type))
            hints[key] = table_tokens | col_tokens
    return hints


def rule_boost_table(table_name: str, query_tokens: List[str]) -> float:
    overlap = len(set(query_tokens) & _table_tokens(table_name))
    return 0.0 if overlap == 0 else min(0.35, 0.12 * overlap)


def rule_boost_column(table: str, column: str, query_tokens: List[str]) -> float:
    hints = set(_column_tokens(table, column))
    hints |= all_column_hints().get((table, column), set())
    overlap = len(set(query_tokens) & hints)
    return 0.0 if overlap == 0 else min(0.4, 0.14 * overlap)


def human_phrase_table_boost(table_name: str, normalized_query: str) -> float:
    hits = sum(1 for kw in _table_phrases(table_name) if kw in normalized_query)
    return 0.0 if hits == 0 else min(0.45, 0.11 * hits)


def human_phrase_column_boost(table: str, column: str, normalized_query: str) -> float:
    hits = sum(1 for kw in _column_phrases(table, column) if kw in normalized_query)
    return 0.0 if hits == 0 else min(0.55, 0.16 * hits)


def contextual_table_boost(table_name: str, query_tokens: List[str]) -> float:
    token_set = set(query_tokens)
    boost = 0.0
    has_vergi = "vergi" in token_set or "vergiler" in token_set
    has_tarih = "tarih" in token_set or "tarihi" in token_set
    if has_vergi and has_tarih and table_name == "Vergiler":
        boost += 0.35
    if has_vergi and "odeme" in token_set and has_tarih and table_name == "Vergiler":
        boost += 0.30
    if {"varliklar", "kullanicilar"} <= token_set and table_name == "VarlikKullanicilar":
        boost += 0.45
    if ("dogum" in token_set or "dogan" in token_set) and table_name == "VarlikKullanicilar":
        boost += 0.25
    has_sigorta = "sigorta" in token_set or "sigortasi" in token_set
    has_bitis = any(t in token_set for t in {"bitis", "bitecek", "biten", "dolacak", "dolmus"})
    if has_sigorta and has_bitis and table_name == "Sigortalar":
        boost += 0.45
    return boost


def contextual_column_boost(table: str, column: str, query_tokens: List[str]) -> float:
    token_set = set(query_tokens)
    boost = 0.0
    has_vergi = "vergi" in token_set or "vergiler" in token_set
    has_tarih = "tarih" in token_set or "tarihi" in token_set
    if table == "Vergiler" and column in {"VergiTarihi", "SonrakiVergiTarihi"}:
        if has_vergi and has_tarih:
            boost += 0.35
        if "odeme" in token_set:
            boost += 0.25
    if table == "VarlikKullanicilar" and column == "DogumTarihi":
        if "kullanicilar" in token_set and ("dogum" in token_set or "dogan" in token_set):
            boost += 0.50
        if "sonraki" in token_set:
            boost += 0.10
    if table == "Imarlar" and column == "PlanNotlari" and {"imar", "plan"} <= token_set:
        boost += 0.40
    if table == "Sigortalar" and column == "BitisTarihi":
        if "sigorta" in token_set or "sigortasi" in token_set:
            boost += 0.25
        if any(t in token_set for t in {"bitis", "bitecek", "biten", "dolacak", "dolmus"}):
            boost += 0.25
    if query_touches_geo_name(query_tokens):
        if table == "Tasinmazlar" and column in {
            "IlAd",
            "IlceAd",
            "Mahalle",
            "Mevkii",
        }:
            boost += 0.22
        if table == "Yapilar" and column in {"Mahalle", "Cadde", "BinaAdi"}:
            boost += 0.12
    return boost


def _lexical_score(query_tokens: List[str], item_tokens: List[str]) -> float:
    if not query_tokens or not item_tokens:
        return 0.0
    qset = set(query_tokens)
    iset = set(item_tokens)
    return len(qset & iset) / float(len(qset))


def score_tables(normalized_query: str, top_k_tables: int) -> Tuple[List[dict], List[str], str]:
    """
    Normalize sorgu icin tablolari skorlayip siralar.

    Skor formulu:
        score = 0.7*lex + 0.2*sem
              + rule_boost_table          (token overlap, TABLE_HINTS)
              + human_phrase_table_boost  (substring, HUMAN_TABLE_KEYWORDS)
              + contextual_table_boost    (ozel kombinasyonlar)

    Args:
        normalized_query: normalizasyondan gecmis sorgu metni.
        top_k_tables:     kac tablonun donecegi (tipik olarak total_tables).

    Returns:
        (top_k_list, top_k_names, top_1_name)
        - top_k_list  : [{"name": str, "score": float}, ...]
        - top_k_names : sadece isimler (score_columns bunu kullanir)
        - top_1_name  : en ustteki isim (gerekirse)
    """
    idx = load_schema_index()
    q_emb = embed_text_local(normalized_query)
    q_tokens = tokenize(normalized_query)

    table_scores: List[dict] = []
    for item in idx["tables"]:
        sem = cosine_similarity(q_emb, item["embedding"])
        lex = _lexical_score(q_tokens, item["tokens"])
        score = (
            (0.7 * lex)
            + (0.2 * sem)
            + rule_boost_table(item["name"], q_tokens)
            + human_phrase_table_boost(item["name"], normalized_query)
            + contextual_table_boost(item["name"], q_tokens)
        )
        table_scores.append({"name": item["name"], "score": round(score, 6)})

    table_scores.sort(key=lambda x: x["score"], reverse=True)
    top_table_names = [t["name"] for t in table_scores[:top_k_tables]]
    top_table_name = table_scores[0]["name"] if table_scores else ""
    return table_scores[:top_k_tables], top_table_names, top_table_name


def score_columns(
    normalized_query: str,
    top_k_columns: int,
    top_table_names: List[str],
    top_table_name: str,
) -> List[dict]:
    """
    Normalize sorgu icin kolonlari skorlayip siralar.

    Kolon skoru tablodan bagimsiz hesaplanir; sonra secili tablolara bonus verilir:
        score = 0.65*lex + 0.25*sem
              + 0.12 (eger kolonun tablosu top_table_names icinde)
              + 0.22 (eger kolonun tablosu == top_table_name)
              + rule_boost_column + human_phrase_column_boost + contextual_column_boost

    Not: run_query_pipeline multi-table modda top_table_name=""  gonderir; boylece
    iki secili tablonun kolonlari esit sanslu yarisir (sadece +0.12 bonusu
    alirlar).

    Args:
        normalized_query: normalize edilmis sorgu.
        top_k_columns:    kac kolonun donecegi (tipik: total_columns).
        top_table_names:  kolon secimine giren tablolar (gate'in selected'i).
        top_table_name:   top-1 tabloya ekstra +0.22 bonusu icin; multi-table'da "".

    Returns:
        [{"table": str, "column": str, "type": str, "score": float}, ...]
    """
    idx = load_schema_index()
    q_emb = embed_text_local(normalized_query)
    q_tokens = tokenize(normalized_query)

    column_scores: List[dict] = []
    top_table_name_set = set(top_table_names)
    for item in idx["columns"]:
        sem = cosine_similarity(q_emb, item["embedding"])
        lex = _lexical_score(q_tokens, item["tokens"])
        table_bonus = 0.12 if item["table"] in top_table_name_set else 0.0
        top1_bonus = 0.22 if item["table"] == top_table_name else 0.0
        score = (
            (0.65 * lex)
            + (0.25 * sem)
            + table_bonus
            + top1_bonus
            + rule_boost_column(item["table"], item["column"], q_tokens)
            + human_phrase_column_boost(item["table"], item["column"], normalized_query)
            + contextual_column_boost(item["table"], item["column"], q_tokens)
        )
        column_scores.append(
            {
                "table": item["table"],
                "column": item["column"],
                "type": item["type"],
                "score": round(score, 6),
            }
        )

    column_scores.sort(key=lambda x: x["score"], reverse=True)
    return column_scores[:top_k_columns]


def apply_per_table_quota(
    sorted_columns: List[dict],
    selected_tables: List[str],
    min_per_table: int,
    window: int,
) -> List[dict]:
    """
    Multi-table sorgularda, global skor siralamasi bazen bir tablonun
    kolonlarini top-10 icinde baskin kilip, ikinci/ucuncu tablonun
    kolonlarinin disari dusmesine yol acar. Bu fonksiyon, ilk `window`
    slot'unda her secili tablonun en az `min_per_table` kolonla temsil
    edilmesini garanti eder.

    Strateji (rezervasyon + doldurma):
      1. Her secili tablonun global top skorlu `min_per_table` kolonu
         pencereye rezerve edilir.
      2. Kalan slot'lar global en yuksek skorlu (rezerve edilmemis)
         kolonlarla doldurulur.
      3. Pencere kendi icinde skor sirasina konur.
      4. Geriye kalan kolonlar (pencere disi) orijinal skor sirasini
         korur.

    Args:
        sorted_columns: score_columns()'un donduru skorla sirali liste.
        selected_tables: margin gate'in sectigi tablolar.
        min_per_table: her secili tabloya garanti edilen minimum kolon.
        window: kotanin uygulanacagi pencere boyutu (tipik 10).

    Returns:
        Yeniden siralanmis kolon listesi. Giris listesiyle ayni uzunlukta.
    """
    if min_per_table <= 0 or window <= 0:
        return sorted_columns
    if len(selected_tables) <= 1:
        return sorted_columns
    if len(selected_tables) * min_per_table > window:
        return sorted_columns
    if window >= len(sorted_columns):
        return sorted_columns

    def key(c: dict) -> Tuple[str, str]:
        return (str(c["table"]), str(c["column"]))

    taken: Set[Tuple[str, str]] = set()
    reserved: List[dict] = []
    for tname in selected_tables:
        count = 0
        for c in sorted_columns:
            if count >= min_per_table:
                break
            if c["table"] == tname and key(c) not in taken:
                reserved.append(c)
                taken.add(key(c))
                count += 1

    filler: List[dict] = []
    remaining_budget = window - len(reserved)
    for c in sorted_columns:
        if len(filler) >= remaining_budget:
            break
        if key(c) not in taken:
            filler.append(c)
            taken.add(key(c))

    window_cols = reserved + filler
    window_cols.sort(key=lambda c: c["score"], reverse=True)

    rest_cols = [c for c in sorted_columns if key(c) not in taken]
    return window_cols + rest_cols


# ---------------------------------------------------------------------------
# Tam sorgu boru hatti (eski app/services/sorgu_hatti.py)
# ---------------------------------------------------------------------------

MARGIN_GATE_THRESHOLD = 0.30
COLUMN_MARGIN_GATE_THRESHOLD = 0.30
MIN_COLUMNS_PER_SELECTED_TABLE = 2
COLUMN_QUOTA_WINDOW = 10


def decide_table_mode(
    top_tables: List[dict],
    threshold: float = MARGIN_GATE_THRESHOLD,
) -> Tuple[str, float, List[str]]:
    if not top_tables:
        return "single-table", 0.0, []
    if len(top_tables) == 1:
        return "single-table", top_tables[0]["score"], [top_tables[0]["name"]]

    margin = top_tables[0]["score"] - top_tables[1]["score"]
    if margin >= threshold:
        return "single-table", margin, [top_tables[0]["name"]]
    return "multi-table", margin, [top_tables[0]["name"], top_tables[1]["name"]]


def decide_column_mode(
    scored_columns: List[dict],
    threshold: float = COLUMN_MARGIN_GATE_THRESHOLD,
) -> Tuple[str, float, List[dict]]:
    if not scored_columns:
        return "single-column", 0.0, []
    if len(scored_columns) == 1:
        return "single-column", float(scored_columns[0]["score"]), [scored_columns[0]]

    margin = float(scored_columns[0]["score"]) - float(scored_columns[1]["score"])
    if margin >= threshold:
        return "single-column", margin, [scored_columns[0]]
    return "multi-column", margin, [scored_columns[0], scored_columns[1]]


def _dicts_to_scored_columns(raw: List[dict]) -> List[ScoredColumn]:
    out: List[ScoredColumn] = []
    for d in raw:
        out.append(
            ScoredColumn(
                table=str(d["table"]),
                column=str(d["column"]),
                type=str(d.get("type", "")),
                score=float(d["score"]),
            )
        )
    return out


def run_query_pipeline(user_query: str) -> NormalizeAndEmbedResponse:
    """normalize -> embed -> tablo/kolon skorlari + margin gate + kota."""
    from app.services.normalizasyon import normalize_query

    normalized = normalize_query(user_query)
    provider, model, embedding = embed_text(normalized)
    total_tables, total_columns = get_schema_item_counts()

    top_tables, _all_table_names, top_table_name = score_tables(
        normalized_query=normalized,
        top_k_tables=total_tables,
    )

    table_mode, margin, selected_tables = decide_table_mode(top_tables)
    effective_top_table_name = top_table_name if table_mode == "single-table" else ""

    scored_columns_raw = score_columns(
        normalized_query=normalized,
        top_k_columns=total_columns,
        top_table_names=selected_tables,
        top_table_name=effective_top_table_name,
    )

    column_mode, column_margin, selected_raw = decide_column_mode(scored_columns_raw)
    selected_columns_models = _dicts_to_scored_columns(selected_raw)

    top_columns = scored_columns_raw
    if MIN_COLUMNS_PER_SELECTED_TABLE > 0 and top_tables:
        quota_tables = [t["name"] for t in top_tables[:3]]
        top_columns = apply_per_table_quota(
            sorted_columns=scored_columns_raw,
            selected_tables=quota_tables,
            min_per_table=MIN_COLUMNS_PER_SELECTED_TABLE,
            window=COLUMN_QUOTA_WINDOW,
        )

    return NormalizeAndEmbedResponse(
        original_query=user_query,
        normalized_query=normalized,
        provider=provider,
        model=model,
        embedding=embedding,
        top_tables=top_tables,
        top_columns=top_columns,
        table_mode=table_mode,
        margin=round(margin, 6),
        selected_tables=selected_tables,
        column_mode=column_mode,
        column_margin=round(column_margin, 6),
        selected_columns=selected_columns_models,
    )
