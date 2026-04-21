"""
Retrieval katmani (ana beyin).

Bu dosya uc sey yapar:

1) Schema indexleme:
   - schema.json -> her tablo + her kolon icin embedding uret
   - Sonucu app/cache/schema_index_cache.json'a yaz
   - Cache key: schema mtime + embedding model imzasi -> schema degisince
     otomatik invalidate

2) Boost sozlukleri (semantic + lexical'in yetmedigi yerde elle destek):
   - TABLE_HINTS / HUMAN_TABLE_KEYWORDS   : tablo seviyesi
   - COLUMN_HINTS / HUMAN_COLUMN_KEYWORDS : kolon seviyesi
   - contextual_table_boost / contextual_column_boost : kurgulu ozel durumlar

3) Skorlama:
   - score_tables(normalized_query, top_k) -> siralanmis tablolar
   - score_columns(normalized_query, top_k, top_table_names, top_table_name)
     -> siralanmis kolonlar (secili tablolara prim veriliyor)

Dis api (pipeline bunu kullaniyor):
  - warm_schema_index()
  - get_schema_item_counts()
  - load_schema_terms()            (normalizasyon.py kullanir)
  - score_tables()
  - score_columns()
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from typing import Dict, Iterable, List, Set, Tuple

from app.services.embedding import embed_text_local, get_local_embedding_signature


TR_ASCII_MAP = str.maketrans(
    {
        "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
        "Ç": "c", "Ğ": "g", "İ": "i", "I": "i", "Ö": "o", "Ş": "s", "Ü": "u",
    }
)


def to_ascii_lower(text: str) -> str:
    return text.lower().translate(TR_ASCII_MAP)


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
    path = schema_path()
    if not os.path.exists(path):
        return "missing-schema"
    stat = os.stat(path)
    embedding_sig = get_local_embedding_signature()
    return "|".join(["v5", embedding_sig, str(int(stat.st_mtime)), str(stat.st_size)])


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

    table_items: List[Dict[str, object]] = []
    column_items: List[Dict[str, object]] = []
    for table_name, table_meta in schema.items():
        columns = table_meta.get("columns", [])
        table_desc = str(table_meta.get("description", "")) if isinstance(table_meta, dict) else ""
        col_names = [c["name"] if isinstance(c, dict) and "name" in c else str(c) for c in columns]
        tbl_emb_text = table_text(table_name, table_desc, col_names)
        tbl_lex_text = table_lex_text(table_name, col_names)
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
        cache_file = cache_path()
        if os.path.exists(cache_file):
            os.remove(cache_file)
    load_schema_index()


def get_schema_item_counts() -> Tuple[int, int]:
    idx = load_schema_index()
    return len(idx["tables"]), len(idx["columns"])


TABLE_HINTS: Dict[str, Set[str]] = {
    "Bakimlar": {"bakim", "servis", "onarim", "ariza", "periyodik"},
    "Degerlemeler": {"degerleme", "ekspertiz", "rapor", "satilabilirlik"},
    "EmlakBeyan": {"emlak", "beyan", "rayic", "arsa", "bina", "asgari"},
    "Garantiler": {"garanti", "garantisi", "garanti_suresi"},
    "Giderler": {"gider", "masraf", "odeme", "harcama"},
    "HukukDosyalari": {"hukuk", "dava", "dosya", "taraf", "mahkeme", "konu"},
    "Imarlar": {"imar", "plan", "taks", "kaks", "hmax", "lejant", "bahce"},
    "Mulkiyetler": {"mulkiyet", "hisse", "edinme", "terkin", "yevmiye", "malik"},
    "Ruhsatlar": {"ruhsat", "plaka", "model", "muayene", "sasi", "motor", "tescil"},
    "Sigortalar": {"sigorta", "police", "teminat", "hasar"},
    "Sozlesmeler": {"sozlesme", "kontrat", "taraf", "anlasma"},
    "Tasinmazlar": {"tapu", "tasinmaz", "ada", "parsel", "pafta", "kat", "bbno", "geometri"},
    "VarlikKullanicilar": {"kullanici", "adsoyad", "tc", "telefon", "dogum"},
    "Varliklar": {"varlik", "envanter", "kod", "tip", "alttip"},
    "Vergiler": {"vergi", "kurum", "tahsilat", "beyan", "vergi_tarihi"},
    "Yapilar": {"yapi", "oda", "salon", "mutfak", "banyo", "balkon", "iskan"},
}

HUMAN_TABLE_KEYWORDS: Dict[str, Set[str]] = {
    "Bakimlar": {"bakim", "servis", "onarim", "tamir", "periyodik", "yag", "filtre"},
    "Degerlemeler": {"degerleme", "ekspertiz", "piyasa", "rayic", "satilabilirlik", "rapor"},
    "EmlakBeyan": {"emlak", "beyan", "rayic", "matrah", "asgari", "vergi degeri"},
    "Garantiler": {"garanti", "garanti suresi", "garanti bitis"},
    "Giderler": {"gider", "fatura", "odeme", "harcama", "masraf", "borc"},
    "HukukDosyalari": {"dava", "hukuk", "mahkeme", "icra", "dosya", "davali", "davaci"},
    "Imarlar": {"imar", "plan", "olcek", "taks", "kaks", "hmax", "cekme mesafesi", "lejant"},
    "Mulkiyetler": {"mulkiyet", "malik", "hisse", "pay", "edinme", "yevmiye", "aidiyet"},
    "Ruhsatlar": {"ruhsat", "plaka", "sasi", "motor", "muayene", "tescil", "arac"},
    "Sigortalar": {"sigorta", "police", "kasko", "dask", "teminat", "bitis"},
    "Sozlesmeler": {"sozlesme", "kontrat", "kira", "anlasma", "taraf"},
    "Tasinmazlar": {"tapu", "tasinmaz", "arsa", "gayrimenkul", "ada", "parsel", "pafta", "mevkii", "mahalle"},
    "VarlikKullanicilar": {"kullanici", "devir", "ad soyad", "tc", "telefon"},
    "Varliklar": {"varlik", "asset", "envanter", "tip", "alt tip"},
    "Vergiler": {"vergi", "belediye", "maliye", "mtv", "ctv", "stopaj", "tahsilat"},
    "Yapilar": {"yapi", "oda", "salon", "banyo", "mutfak", "balkon", "metrekare", "kat"},
}

COLUMN_HINTS: Dict[Tuple[str, str], Set[str]] = {
    ("Vergiler", "VergiTarihi"): {"vergi", "tarih", "odeme_tarihi"},
    ("Vergiler", "SonrakiVergiTarihi"): {"sonraki", "vergi", "tarih"},
    ("Vergiler", "Kurum"): {"vergi", "kurum", "belediye"},
    ("Bakimlar", "BakimTarihi"): {"bakim", "tarih"},
    ("Bakimlar", "SonrakiBakimTarihi"): {"sonraki", "bakim", "tarih"},
    ("Bakimlar", "BakimFirmasi"): {"bakim", "firma", "servis"},
    ("Bakimlar", "TutarTL"): {"bakim", "tl", "tutar"},
    ("Bakimlar", "TutarUSD"): {"bakim", "usd", "tutar"},
    ("Ruhsatlar", "MuayeneGecerlilikTarihi"): {"muayene", "gecerlilik", "tarih"},
    ("Ruhsatlar", "Plaka"): {"plaka"},
    ("Ruhsatlar", "ModelYili"): {"model", "yil"},
}

HUMAN_COLUMN_KEYWORDS: Dict[Tuple[str, str], Set[str]] = {
    ("Bakimlar", "BakimTarihi"): {"son bakim", "bakim tarihi", "servise giden"},
    ("Bakimlar", "SonrakiBakimTarihi"): {"sonraki bakim", "gelecek bakim", "planli bakim"},
    ("Bakimlar", "BakimFirmasi"): {"bakim firmasi", "yetkili servis", "nerede yapildi"},
    ("Bakimlar", "TutarTL"): {"bakim tutari", "bakim maliyeti", "kac tl"},
    ("Ruhsatlar", "MuayeneGecerlilikTarihi"): {"muayene", "muayene gecerlilik", "muayene tarihi"},
    ("Ruhsatlar", "SasiNo"): {"sasi", "vin"},
}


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
    overlap = len(set(query_tokens) & TABLE_HINTS.get(table_name, set()))
    return 0.0 if overlap == 0 else min(0.35, 0.12 * overlap)


def rule_boost_column(table: str, column: str, query_tokens: List[str]) -> float:
    hints = set(COLUMN_HINTS.get((table, column), set()))
    hints |= all_column_hints().get((table, column), set())
    overlap = len(set(query_tokens) & hints)
    return 0.0 if overlap == 0 else min(0.4, 0.14 * overlap)


def human_phrase_table_boost(table_name: str, normalized_query: str) -> float:
    hits = sum(1 for kw in HUMAN_TABLE_KEYWORDS.get(table_name, set()) if kw in normalized_query)
    return 0.0 if hits == 0 else min(0.45, 0.11 * hits)


def human_phrase_column_boost(table: str, column: str, normalized_query: str) -> float:
    hits = sum(1 for kw in HUMAN_COLUMN_KEYWORDS.get((table, column), set()) if kw in normalized_query)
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

    Not: sorgu_hatti multi-table modda top_table_name=""  gonderir; boylece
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
