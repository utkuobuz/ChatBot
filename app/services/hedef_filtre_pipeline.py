"""
================================================================================
HEDEF FILTRE + SQL PIPELINE (tek modul)
================================================================================

Bu dosya, dogal dil sorusundan **structured filter** (hedef) listesi ve istenirse
basit **SELECT ... WHERE** SQL uretimini tek yerde toplar. Projede baska bir
`sql_pipeline.py` yoktur; API ve scriptler burayi import eder.

Klasor baglami (kodu bilmeyenler icin):
  ara_katman/
    app/
      schema.json              <- Tum tablo/kolon tipleri (filtreler buraya uyarlanir)
      main.py                  <- FastAPI; `_generate_filters` buradan cagrilir
      services/
        hedef_filtre_pipeline.py  <- BU DOSYA
        retrieval.py           <- Embedding + geo + skor + run_query_pipeline
        normalizasyon.py       <- Turkce soru normalize

Uc filter **kaynagi** (hepsi asagida `_generate_filters` icinde secilir):

  1) RETRIEVAL (`source="retrieval"`)
     - `retrieval_embedding_value_filters`: `run_query_pipeline` + embedding
       sirali kolonlarda gezinir; sorgudan cikarilabilen value olan kolonlar
       icin 0..N filtre (tek bos top-1 ile zinciri kirma yok).
     - `retrieval_based_filter_generate`: geriye uyumluluk; listenin ilki veya {}.
     - Value bos kalanlar `extract_value_and_operator` + `_augment_filters_from_query`.
     - LLM yok; hizli, offline uygun.

  2) MOCK (`source="mock"`)
     - `mock_llm_filter_generate`: Sabit tam cumle -> filtre sozlugu.
     - Demo, test, CI icin deterministik.

  3) LLM (`source="llm"`)
     - Normalize + embedding: ust 2-3 tablo ve (mumkunse) tablo basina en yuksek
       skorlu kolonlar prompt'a JSON olarak eklenir; Ollama filtre value'larini
       sorudan cikarir. Ek rule-base tohum yok.
     - `llm_filters_generate` / Ollama: JSON liste, sonra postprocess + semaya zorlama.

Ortak sonraki adimlar (hangi kaynak olursa olsun):
  - Il/plaka/tarih gibi kurallar: ic fonksiyonlar (`_postprocess_*`)
  - Bos `value` tamamlama: `_postprocess_clean_and_fill_empty_filters` + `col_patterns`

Dis API (sik kullanilanlar):
  - `_generate_filters(query, source, debug)` -> List[dict]  hedef listesi
  - `generate_sql`, `validate_and_finalize_sql`, `llm_filter_generate` (tek filtre)

CLI (proje kokunden):
  python -m app.services.hedef_filtre_pipeline --source retrieval
  python -m app.services.hedef_filtre_pipeline --mock
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import socket
import sqlite3
import sys
from difflib import get_close_matches
from functools import lru_cache
from typing import Dict, List, Optional, Tuple
from urllib import error, request

from app.models import ScoredColumn
from app.services.normalizasyon import normalize_query
from app.services.retrieval import (
    load_il_ilce_name_types,
    load_il_ilce_tokens,
    load_schema_index,
    run_query_pipeline,
    score_columns,
    score_tables,
    token_variants_for_geo_match,
)


# ----------------------------------------------------------------------
# Tip <-> operator eslemesi
# ----------------------------------------------------------------------

TYPE_OPERATOR_MAP: Dict[str, List[str]] = {
    "int": ["=", ">", "<", ">=", "<="],
    "float": ["=", ">", "<", ">=", "<="],
    "text": ["LIKE", "=", "IN"],
    "timestamptz": ["BETWEEN", "=", ">", "<", ">=", "<="],
    "date": ["BETWEEN", "=", ">", "<", ">=", "<="],
}

# "ankaradaki", "göztepede" gibi lokatif; tek harf+kisa ek "ada" kelimesinde
# yanlis eslesme yapmamak icin kok en az 2 karakter.
_LOKATIF_YER_RX = re.compile(
    r"\b([a-z0-9çğıöşü]{2,})(?:daki|deki|da|de|ta|te)\b",
    flags=re.IGNORECASE,
)


def _operator_bucket_key(column_type: str) -> str:
    """Postgres/tip adlarini TYPE_OPERATOR_MAP anahtarlarina indirger."""
    tl = (column_type or "").lower()
    if tl in ("int", "integer", "smallint", "bigint", "serial", "int4", "int8"):
        return "int"
    if tl in ("float", "double precision", "real", "numeric", "decimal", "money"):
        return "float"
    if tl in ("timestamptz", "timestamp with time zone", "timestamp"):
        return "timestamptz"
    if tl == "date":
        return "date"
    if tl in ("text", "varchar", "character varying", "char", "uuid"):
        return "text"
    return ""


def uygun_operatorler(column_type: str) -> List[str]:
    k = _operator_bucket_key(column_type)
    if k:
        return TYPE_OPERATOR_MAP[k]
    return TYPE_OPERATOR_MAP.get(column_type, ["="])


def varsayilan_operator(column_type: str) -> str:
    k = _operator_bucket_key(column_type)
    if k == "text":
        return "LIKE"
    if k in ("timestamptz", "date"):
        return "BETWEEN"
    operators = uygun_operatorler(column_type)
    return operators[0]


def structured_filter(
    table: str,
    column: str,
    column_type: str,
    value: str,
    operator: Optional[str] = None,
) -> Dict[str, str]:
    selected_operator = operator or varsayilan_operator(column_type)
    return {
        "table": table,
        "column": column,
        "type": column_type,
        "operator": selected_operator,
        "value": value,
    }


# ----------------------------------------------------------------------
# Schema ve eslestirme
# ----------------------------------------------------------------------
# Bu modul app/services/ altinda; schema.json bir ust dizinde (app/schema.json).
_SERVICE_DIR = os.path.dirname(os.path.abspath(__file__))
_APP_DIR = os.path.dirname(_SERVICE_DIR)
SCHEMA_PATH = os.path.join(_APP_DIR, "schema.json")


@lru_cache(maxsize=1)
def _load_schema_map() -> Dict[str, Dict[str, str]]:
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    mapped: Dict[str, Dict[str, str]] = {}
    for table, meta in raw.items():
        mapped[table] = {col["name"]: col["type"] for col in meta.get("columns", [])}
    return mapped


def _schema_for_prompt(schema_map: Dict[str, Dict[str, str]]) -> str:
    lines = []
    for table, cols in schema_map.items():
        column_repr = ", ".join(f"{name}:{ctype}" for name, ctype in cols.items())
        lines.append(f"- {table} => {column_repr}")
    return "\n".join(lines)


def _normalize_name(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


def _embed_llm_max_tables() -> int:
    raw = os.getenv("EMBED_LLM_MAX_TABLES", "3").strip()
    try:
        v = int(raw)
    except ValueError:
        v = 3
    return max(2, min(3, v))


EMBED_LLM_MAX_TABLES = _embed_llm_max_tables()


def _embedding_llm_schema_and_hints(
    normalized_query: str,
    schema_map: Dict[str, Dict[str, str]],
    max_tables: int,
) -> Tuple[Dict[str, Dict[str, str]], str]:
    """
    LLM icin yalnizca embedding tabanli baglam: ust N tablo (score_tables) ve
    her tablo icin score_columns listesinde ilk gorulen en iyi kolon + skor.
    """
    n_tab = len(schema_map)
    k_scan = min(24, n_tab) if n_tab else 24
    _, top_table_names, top_table_name = score_tables(
        normalized_query=normalized_query, top_k_tables=k_scan
    )
    focus_tables = [t for t in top_table_names if t in schema_map][:max_tables]
    allowed = {t: schema_map[t] for t in focus_tables}

    idx = load_schema_index()
    ncols = max(1, len(idx.get("columns", [])))
    column_scored = score_columns(
        normalized_query=normalized_query,
        top_k_columns=min(150, ncols),
        top_table_names=top_table_names,
        top_table_name=top_table_name,
    )
    best_col: Dict[str, Dict[str, object]] = {}
    for row in column_scored:
        t = str(row["table"])
        if t not in focus_tables or t in best_col:
            continue
        c = str(row["column"])
        if t not in schema_map or c not in schema_map[t]:
            continue
        best_col[t] = {
            "table": t,
            "column": c,
            "type": str(row.get("type", schema_map[t][c])),
            "score": round(float(row.get("score", 0.0)), 4),
        }
        if len(best_col) >= len(focus_tables):
            break

    ordered_hints = [best_col[t] for t in focus_tables if t in best_col]
    hints_json = json.dumps(ordered_hints, ensure_ascii=False)
    return (allowed if allowed else schema_map, hints_json)


def _coerce_filter_to_schema(
    result: Dict[str, str],
    schema_map: Dict[str, Dict[str, str]],
    allowed_schema_map: Optional[Dict[str, Dict[str, str]]] = None,
) -> Dict[str, str]:
    if not result:
        return {}

    matching_map = allowed_schema_map or schema_map
    table_candidates = list(matching_map.keys())
    requested_table = result.get("table", "")

    matched_table = get_close_matches(requested_table, table_candidates, n=1, cutoff=0.25)
    if matched_table:
        matched_table_name = matched_table[0]
    else:
        norm_table_map = {_normalize_name(t): t for t in table_candidates}
        matched_table_name = norm_table_map.get(_normalize_name(requested_table), "")
    if not matched_table_name:
        return {}

    columns = matching_map[matched_table_name]
    col_candidates = list(columns.keys())
    requested_col = result.get("column", "")

    matched_col = get_close_matches(requested_col, col_candidates, n=1, cutoff=0.25)
    if matched_col:
        matched_col_name = matched_col[0]
    else:
        norm_col_map = {_normalize_name(c): c for c in col_candidates}
        matched_col_name = norm_col_map.get(_normalize_name(requested_col), "")
    if not matched_col_name:
        return {}

    true_type = columns[matched_col_name]
    default_op = varsayilan_operator(true_type)
    allowed = uygun_operatorler(true_type)
    allowed_upper = {a.upper() for a in allowed}
    op_raw = result.get("operator", "")
    if isinstance(op_raw, str) and op_raw.strip():
        op_try = op_raw.strip().upper()
        operator = op_try if op_try in allowed_upper else default_op
    else:
        operator = default_op

    return {
        "table": matched_table_name,
        "column": matched_col_name,
        "type": true_type,
        "operator": operator,
        "value": str(result.get("value", "")),
    }


# =============================================================================
# LLM — Ollama sabitleri ve prompt (sadece `source="llm"` zinciri)
# =============================================================================
# `_generate_filters` icinde `llm_filters_generate` bu API'yi kullanir.
# Retrieval/mock bu blogu calistirmaz.

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_TIMEOUT_SEC = float(os.getenv("OLLAMA_TIMEOUT_SEC", "30"))
OLLAMA_NUM_RETRIES = int(os.getenv("OLLAMA_NUM_RETRIES", "1"))
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "128"))


def _ollama_prompt(
    query: str,
    schema_map: Dict[str, Dict[str, str]],
    embedding_hints_json: str = "[]",
) -> str:
    today = datetime.date.today().isoformat()  # "YYYY-MM-DD"
    return f"""Sen bir NL2SQL ara katmaninda structured filter listesi ureten asistansin.
Sadece gecerli JSON dondur. Aciklama ekleme.

JSON semasi:
[
  {{
    "table": "string",
    "column": "string",
    "type": "text|float|int|timestamptz|date",
    "operator": "string",
    "value": "string"
  }}
]

Kurallar:
- Soru birden fazla kosul iceriyorsa birden fazla filter uret.
- Sorgudaki tum baglacli kosullari kapsa (ve, ile, hem, ayrica, haricinde, olmayan).
- type ile uyumlu operator sec.
- text icin tercihen LIKE kullan.
- tarih icin tercihen BETWEEN kullan.
- Baglamsal tarihler icin: BUGUN={today}
  - "biten / bitmis / gecmis / sona eren" gibi ifadeler varsa vade bitişi için <= BUGUN kullan.
- Tablo ve kolon secimini SADECE asagidaki schema listesinden yap.
- value alanina SQL tirnak koyma: metin/pattern icin ham string, LIKE icin gerekiyorsa % kullan.
- BETWEEN icin ornek: 2026-01-01 AND 2026-12-31 (tirnaksiz).

Embedding ile siralanan adaylar (soru + vektor skoru; niyeti buradan oku, 1-3 filtre yeter):
{embedding_hints_json}

Schema:
{_schema_for_prompt(schema_map)}

Sorgu: {query}
"""


def _estimate_min_filter_count(query: str) -> int:
    """
    Sorgudaki baglac/operator ipuclarindan minimum beklenen filter sayisini
    tahmin eder. Asla kesin degil; yalnizca tek-filter'e cok erken dusmeyi
    engellemek icin kullanilir.
    """
    q = query.lower()
    # Baglaclar artikca beklenen kosul sayisi da artar.
    conjunction_hits = len(
        re.findall(r"\b(ve|ile|hem|ayrica|haricinde|haric|olmayan|olmayanlari)\b", q)
    )
    # Operator benzeri ifadeler de ayri kosul sinyali.
    op_hits = len(
        re.findall(r"(>=|<=|!=|=|>|<|\blike\b|\bin\b|\bbetween\b)", q)
    )
    # Yukaridan asagi cok agresif olmasin.
    score = 1 + min(conjunction_hits, 3) + min(op_hits, 2)
    score = max(1, min(score, 4))
    # "ankaradaki ... bakimi dolacak varliklar" gibi: lokatif + domain -> en az iki hedef.
    qn = normalize_query(query).lower()
    if _LOKATIF_YER_RX.search(qn) and any(
        k in qn
        for k in (
            "bakim",
            "sigorta",
            "vergi",
            "garanti",
            "sozlesme",
            "sözleşme",
            "kontrat",
            "anlasma",
            "anlaşma",
        )
    ):
        score = max(score, 2)
    if _LOKATIF_YER_RX.search(qn) and re.search(
        r"\b\d+\s+balkon\s*lu\b", qn, flags=re.IGNORECASE
    ):
        score = max(score, 2)
    return score


def _try_parse_json_value(text: str) -> Optional[object]:
    if not text:
        return None
    cleaned = text.strip().replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    # Once array dene
    a_start, a_end = cleaned.find("["), cleaned.rfind("]")
    if a_start != -1 and a_end != -1 and a_end > a_start:
        try:
            return json.loads(cleaned[a_start : a_end + 1])
        except json.JSONDecodeError:
            pass
    # Sonra object dene
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return None


# ----------------------------------------------------------------------
# Retrieval-based filter (LLM gerektirmez)
# ----------------------------------------------------------------------

# Turkce karsilastirma anahtar kelimeleri -> SQL operator ipuclari.
# Hem ASCII'lesmis hem orijinal yazimlari tanimlar.
_GT_KEYWORDS = {
    "ustu", "üstü", "ustunde", "üstünde", "uzeri", "üzeri", "uzerinde", "üzerinde",
    "asan", "aşan", "gecen", "geçen", "buyuk", "büyük", "fazla",
}
_LT_KEYWORDS = {
    "alti", "altı", "altinda", "altında", "kucuk", "küçük", "dusuk", "düşük", "az",
}
_GTE_KEYWORDS = {"sonra", "sonraki", "itibaren"}
_LTE_KEYWORDS = {"once", "önce", "kadar"}


def _extract_quoted(query: str) -> Optional[str]:
    """Tirnak icindeki ilk degeri doner: 'X', "X", `X`, veya Turkce tirnaklar."""
    patterns = [
        r"'([^']+)'",
        r'"([^"]+)"',
        r"`([^`]+)`",
        r"[\u2018\u2019]([^\u2018\u2019]+)[\u2018\u2019]",
        r"[\u201c\u201d]([^\u201c\u201d]+)[\u201c\u201d]",
    ]
    for pattern in patterns:
        match = re.search(pattern, query)
        if match:
            return match.group(1).strip()
    return None


def _extract_year(query: str) -> Optional[int]:
    """Metindeki 4-haneli ilk yili doner (1900-2099)."""
    match = re.search(r"\b(19|20)\d{2}\b", query)
    if match:
        return int(match.group(0))
    return None


def _extract_number(query: str) -> Optional[str]:
    """
    Metindeki ilk sayiyi doner (string olarak). 10.000, 10,50 gibi
    Turkce formatlari da yakalar.
    """
    match = re.search(r"\d[\d\.,]*", query)
    if not match:
        return None
    raw = match.group(0)
    # "10.000" -> "10000", "10,5" -> "10.5"
    normalized = raw.replace(".", "").replace(",", ".")
    try:
        float(normalized)
        return normalized
    except ValueError:
        return None


def _normalize_amount_string(raw: str) -> Optional[str]:
    """Turk sayi yazimi -> float parse icin string (10.000 -> 10000)."""
    s = (raw or "").strip().replace(" ", "")
    if not s:
        return None
    normalized = s.replace(".", "").replace(",", ".")
    try:
        float(normalized)
        return normalized
    except ValueError:
        return None


def _extract_numeric_threshold_for_comparison(query: str) -> Optional[str]:
    """
    Karsilastirmali tutar/miktar sorularinda dogru sayiyi secmek icin:
    once TL/lira (1000 TLden / 1.000 TL ustu), sonra 'tutar N'; yoksa ilk sayi.

    Aksi halde '12 ada 42 parsel ... 1000 TLden fazla' cumlelerinde
    _extract_number ada numarasina takilir.
    """
    q = (query or "").lower()

    def _from_match(raw: str) -> Optional[str]:
        return _normalize_amount_string(raw)

    # "1000 tlden" (normalize sonrasi sik): TL kelimesi birlesik yazilir
    m0 = re.search(r"\b(\d[\d\.,\s]*)\s*tlden\b", q, flags=re.IGNORECASE)
    if not m0:
        m0 = re.search(r"\b(\d[\d\.,\s]*)tlden\b", q, flags=re.IGNORECASE)
    if m0:
        v = _from_match(m0.group(1))
        if v:
            return v

    # 1000 TL, 1.000 TRY, 500 lira, 1000 tl den
    m = re.search(
        r"\b(\d[\d\.,\s]*)\s*(?:tl|try|lira|₺)(?:\s*(?:den|dan|ten|tan))?\b",
        q,
        flags=re.IGNORECASE,
    )
    if m:
        v = _from_match(m.group(1))
        if v:
            return v

    m2 = re.search(r"\btutar\s+(\d[\d\.,\s]*)", q, flags=re.IGNORECASE)
    if m2:
        v = _from_match(m2.group(1))
        if v:
            return v

    return _extract_number(query)


def _derive_comparison_operator(query: str) -> Optional[str]:
    """Karsilastirma ipuclarindan ('ustu', 'alti' vb.) operator uretir."""
    q_low = query.lower()
    tokens = set(re.findall(r"\w+", q_low))
    # Turce sorgularda "daha fazla" / "en az" >= anlamina gelir.
    # Not: genel "fazla" anahtar kelimesi ise artik ">" iade eder.
    if "daha fazla" in q_low or "en az" in q_low:
        return ">="
    if "daha az" in q_low:
        return "<="
    if tokens & _GT_KEYWORDS:
        return ">"
    if tokens & _LT_KEYWORDS:
        return "<"
    if tokens & _GTE_KEYWORDS:
        return ">="
    if tokens & _LTE_KEYWORDS:
        return "<="
    return None


def extract_value_and_operator(
    query: str, column_type: str
) -> Tuple[str, str]:
    """
    Sorgudan degeri ve uygun operatoru cikarir.

    Oncelik:
      1. Tirnak icindeki deger -> value = o string
      2. Yil (1900-2099) + tarih kolonu -> BETWEEN YYYY-01-01 AND YYYY-12-31
      3. Sayi (text kolon degilse)
      4. Fallback: bos value, varsayilan operator

    Operator:
      - Karsilastirma ipucu varsa (ustu/alti/sonra/once) onu kullanir.
      - Yoksa tip-bazli default (text->LIKE, tarih->BETWEEN, int->=).
    """
    default_op = varsayilan_operator(column_type)
    comparison_op = _derive_comparison_operator(query)

    quoted = _extract_quoted(query)
    if quoted:
        operator = "LIKE" if _operator_bucket_key(column_type) == "text" else (
            comparison_op or default_op
        )
        return quoted, operator

    if _operator_bucket_key(column_type) in ("timestamptz", "date"):
        year = _extract_year(query)
        if year is not None:
            if comparison_op in {">", ">="}:
                return f"{year}-01-01", comparison_op
            if comparison_op in {"<", "<="}:
                return f"{year}-12-31", comparison_op
            return f"{year}-01-01 AND {year}-12-31", "BETWEEN"
        return "", default_op

    if _operator_bucket_key(column_type) in ("int", "float"):
        if comparison_op in {">=", "<=", ">", "<"}:
            number = _extract_numeric_threshold_for_comparison(query) or _extract_number(
                query
            )
        else:
            number = _extract_number(query)
        if number is not None:
            return number, comparison_op or default_op
        return "", default_op

    # text kolonu ama tirnak yok -> sorgunun son anlam tasiyan kelimelerini
    # cok sakat bir sekilde value yapmak yerine bos birakip LIKE %...% yap.
    return "", default_op


# =============================================================================
# KAYNAK 1 / 3 — RETRIEVAL (LLM yok; run_query_pipeline + kurallar)
# =============================================================================
# `_generate_filters(..., source="retrieval")` bu fonksiyonlarla baslar.
# `run_query_pipeline` ciktisindaki kolon siralamasinda value cikarilabilen
# tum adaylar toplanir; yalnizca tek top-1 bos value ile sonu bos kalmaz.


def retrieval_embedding_value_filters(
    query: str,
    max_filters: int = 5,
) -> List[Dict[str, str]]:
    """
    Embedding + gate ile gelen kolon sirasinda gezinir; her kolon icin
    `extract_value_and_operator` ile deger cikarilabiliyorsa structured
    filtre ekler (en fazla max_filters).

    `selected_columns` (varsa) once gelir, sonra `top_columns` (tekrarsiz).
    """
    response = run_query_pipeline(query)
    if not response.top_columns:
        return []

    schema_map = _load_schema_map()
    allowed_tables = {str(t) for t in (response.selected_tables or [])}
    if not allowed_tables and response.top_tables:
        allowed_tables = {str(response.top_tables[0].name)}

    ordered: List[ScoredColumn] = []
    seen: set[Tuple[str, str]] = set()
    for col in list(response.selected_columns or []) + list(response.top_columns):
        if str(col.table) not in allowed_tables:
            continue
        key = (str(col.table), str(col.column))
        if key in seen:
            continue
        seen.add(key)
        ordered.append(col)
        if len(ordered) >= 24:
            break

    raw: List[Dict[str, str]] = []
    for col in ordered:
        if len(raw) >= max_filters:
            break
        t = str(col.table)
        c = str(col.column)
        typ = str(col.type)
        if t not in schema_map or c not in schema_map[t]:
            continue
        # int/float: ilk rakami her kolona yapistirmayi engelle; bu tur
        # filtreler augment / acik soru kaliplarinda uretilir.
        if _operator_bucket_key(typ) in ("int", "float"):
            continue
        val, op = extract_value_and_operator(query, typ)
        if not str(val).strip():
            continue
        raw.append(structured_filter(t, c, typ, val, op))

    return _coerce_filters_to_schema(raw, schema_map)


def retrieval_based_filter_generate(query: str) -> Dict[str, str]:
    """
    Retrieval pipeline'ini calistirip embedding sirasinda value cikarilan
    ilk kolondan structured filter uretir.

    Donus: {"table","column","type","operator","value"} veya {}.
    """
    got = retrieval_embedding_value_filters(query, max_filters=5)
    return got[0] if got else {}


# =============================================================================
# KAYNAK 2 / 3 — MOCK (sabit cumle sozlugu)
# =============================================================================
# `_generate_filters(..., source="mock")` -> `llm_filters_generate(..., use_mock=True)`
# Anahtarlar **normalize edilmis** tam soru metnidir; birebir eslesmezse {} doner.


def mock_llm_filter_generate(query: str) -> Dict[str, str]:
    mocked = {
        "belediye vergilerini getir": structured_filter(
            "Vergiler", "Kurum", "text", "belediye", "LIKE"
        ),
        "10000 tl ustu bakimlari getir": structured_filter(
            "Bakimlar", "TutarTL", "float", "10000", ">"
        ),
        "2026 icinde muayene tarihi dolacak ruhsatlar": structured_filter(
            "Ruhsatlar",
            "MuayeneGecerlilikTarihi",
            "timestamptz",
            "2026-01-01 AND 2026-12-31",
            "BETWEEN",
        ),
    }
    return mocked.get(query, {})


def _coerce_filters_to_schema(
    raw_filters: List[Dict[str, str]],
    schema_map: Dict[str, Dict[str, str]],
    allowed_schema_map: Optional[Dict[str, Dict[str, str]]] = None,
) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    seen = set()
    for f in raw_filters:
        coerced = _coerce_filter_to_schema(
            f, schema_map, allowed_schema_map=allowed_schema_map
        )
        if not coerced:
            continue
        key = (
            coerced["table"],
            coerced["column"],
            coerced["operator"],
            coerced["value"],
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(coerced)
    return out


def _augment_filters_from_query(
    query: str,
    schema_map: Dict[str, Dict[str, str]],
    existing: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    """
    LLM tek filter'da kalirsa, sorudaki acik anahtar desenlerden
    (ilce/ada/parsel) ek target cikarmayi dener.
    """
    out = list(existing)
    # Il/ilce ve diger kaliplar icin normalize sorgu kullan.
    q = normalize_query(query).lower()

    def _find_column_by_keyword(keyword: str) -> Optional[Tuple[str, str, str]]:
        keyword_l = (keyword or "").lower()
        for table, cols in schema_map.items():
            for col, ctype in cols.items():
                col_l = col.lower()

                # "il" substring'ı cok genis: il, ilce adlari disinda bircok kolonda (örn. "satilabilirlik")
                # "il" harf dizisi geciyor. Bu yuzden provensel kolonlari ozellestirelim.
                if keyword_l == "il":
                    if col_l == "ilad" or col_l.endswith("ilad"):
                        return table, col, ctype
                    continue

                if keyword_l in {"ilce", "ilçe"}:
                    if col_l == "ilcead" or col_l.endswith("ilcead"):
                        return table, col, ctype
                    continue

                if keyword_l and keyword_l in col_l:
                    return table, col, ctype
        return None

    candidates: List[Dict[str, str]] = []

    def _upsert_text_candidate(keyword: str, value: str, operator: str = "=") -> None:
        """
        Text kolonlar icin adaya value ekler; ayni table+column daha once
        bos value ile eklendiyse degeri gunceller.
        """
        hit = _find_column_by_keyword(keyword)
        if not hit:
            return
        t, c, ctype = hit
        cleaned = (value or "").strip()
        if not cleaned:
            return
        for f in out:
            if str(f.get("table", "")) == t and str(f.get("column", "")) == c:
                if not str(f.get("value", "")).strip():
                    f["value"] = cleaned
                    f["operator"] = operator
                    f["type"] = ctype
                return
        for f in candidates:
            if str(f.get("table", "")) == t and str(f.get("column", "")) == c:
                if not str(f.get("value", "")).strip():
                    f["value"] = cleaned
                    f["operator"] = operator
                    f["type"] = ctype
                return
        candidates.append(
            {
                "table": t,
                "column": c,
                "type": ctype,
                "operator": operator,
                "value": cleaned,
            }
        )

    def _find_geo_tokens() -> List[Tuple[str, str]]:
        """
        query içindeki il/ilçe isimlerini (lokatif eki varsa kökünü alarak)
        bulur ve (value, kind) döndürür: kind = "il" | "ilce".
        """
        geo_types = load_il_ilce_name_types()
        if not geo_types:
            return []

        out_geo: List[Tuple[str, str]] = []
        seen_kind: Dict[str, str] = {}

        for tok in q.split():
            variants = token_variants_for_geo_match(tok)
            for v in variants:
                kind = geo_types.get(v)
                if kind:
                    # İlk gördüğümüz sırayı koru; aynı isim daha sonra ilce'den il'e
                    # yükselirse (nadiren) türü güncelle.
                    if v not in seen_kind:
                        seen_kind[v] = kind
                        out_geo.append((v, kind))
                    elif seen_kind[v] != "il" and kind == "il":
                        seen_kind[v] = "il"
                        # out_geo içindeki ilgili kaydı güncelle
                        for i, (vv, kk) in enumerate(out_geo):
                            if vv == v:
                                out_geo[i] = (vv, "il")
                                break
                    break
        return out_geo

    def _append_candidate(keyword: str, value: str) -> None:
        hit = _find_column_by_keyword(keyword)
        if not hit:
            return
        t, c, ctype = hit
        candidates.append(
            {"table": t, "column": c, "type": ctype, "operator": "=", "value": value}
        )
    m_ilce = re.search(r"([a-zcğıöşü]+)\s+ilce", q, flags=re.IGNORECASE)
    if m_ilce:
        hit = _find_column_by_keyword("ilce")
        if hit:
            t, c, ctype = hit
            candidates.append(
                {"table": t, "column": c, "type": ctype, "operator": "=", "value": m_ilce.group(1).capitalize()}
            )

    m_ada = re.search(r"(\d+)\s*ada", q, flags=re.IGNORECASE)
    if m_ada:
        hit = _find_column_by_keyword("ada")
        if hit:
            t, c, ctype = hit
            candidates.append(
                {"table": t, "column": c, "type": ctype, "operator": "=", "value": m_ada.group(1)}
            )

    m_parsel = re.search(r"(\d+)\s*parsel", q, flags=re.IGNORECASE)
    if m_parsel:
        hit = _find_column_by_keyword("parsel")
        if hit:
            t, c, ctype = hit
            candidates.append(
                {"table": t, "column": c, "type": ctype, "operator": "=", "value": m_parsel.group(1)}
            )

    # Il / ilce adlari: normalize_query + geo token seti ile yakala
    geo_tokens = _find_geo_tokens()
    if geo_tokens:
        geo_value = geo_tokens[0][0].capitalize()
        geo_value_type = geo_tokens[0][1]  # "il" | "ilce"
        has_ilce_col = _find_column_by_keyword("ilce") is not None
        has_il_col = _find_column_by_keyword("il") is not None
        has_ilce_word = re.search(r"\bilce(si|de|den|ye)?\b", q) is not None
        has_il_word = re.search(r"\bil(i|de|den|e)?\b", q) is not None

        # Kullanici explicit "ilce" / "il" dedi ise direkt ona uyalim.
        if has_ilce_word:
            _append_candidate("ilce", geo_value)
        if has_il_word:
            _append_candidate("il", geo_value)

        # "cankayadaki" gibi lokatif kullanimlarda ilce/il kelimesi gecmeyebilir.
        # Bu durumda il/ilce tipine gore kolon secelim.
        if geo_value_type == "ilce":
            if has_ilce_col:
                _append_candidate("ilce", geo_value)
            elif has_il_col:
                _append_candidate("il", geo_value)
        else:  # "il" (veya beklenmeyen durum)
            if has_il_col:
                _append_candidate("il", geo_value)
            elif has_ilce_col:
                _append_candidate("ilce", geo_value)

    # Sayisal kosullar (>= / <=) icin ikinci filter ekleme
    # Ornek: "balkon sayisi 2 ve daha fazla ..." => Yapilar.BalkonSayisi >= 2
    comparison_op = _derive_comparison_operator(q)
    number: Optional[str] = None
    if comparison_op in {">=", "<=", ">", "<"}:
        number = _extract_numeric_threshold_for_comparison(q) or _extract_number(q)
    else:
        number = _extract_number(q)
    if comparison_op in {">=", "<=", ">", "<"} and number:
        # Numeric filtre zaten eklendiyse eklemeyelim.
        existing_cols = {(f.get("table", ""), f.get("column", "")) for f in out if f.get("table") and f.get("column")}

        # Hangi numeric kolonu hedeflemeli? (query icindeki belirgin token -> kolon adi substring)
        q_tokens_for_cols = [
            t
            for t in re.findall(r"[a-zçğıöşü]+", q, flags=re.IGNORECASE)
            if len(t) >= 4 and t not in {"daha", "fazla", "az", "en", "daha", "ve", "ile", "olan"}
        ]

        best: Optional[Tuple[str, str, str]] = None  # (table, column, type)
        best_total = 0
        for table, cols in schema_map.items():
            for col, ctype in cols.items():
                if ctype not in {"int", "float"}:
                    continue
                col_l = col.lower()
                score = 0
                for tok in q_tokens_for_cols:
                    if tok in col_l:
                        score += len(tok)
                bonus = 0
                if "tutar" in col_l:
                    if "gider" in q and table == "Giderler":
                        bonus += 80
                    if "bakim" in q and table == "Bakimlar":
                        bonus += 80
                    if "sigorta" in q and table == "Sigortalar":
                        bonus += 80
                    if "vergi" in q and table == "Vergiler":
                        bonus += 80
                    if "sozlesme" in q and table == "Sozlesmeler":
                        bonus += 40
                total = score + bonus
                if total > best_total:
                    best_total = total
                    best = (table, col, ctype)

        if best and best_total > 0:
            t, c, ctype = best
            if (t, c) not in existing_cols:
                candidates.append(
                    {"table": t, "column": c, "type": ctype, "operator": comparison_op, "value": number}
                )

    # Metin bazli "bakim tipi X olan" kalibi icin ek filter
    # Ornek: "Bakim tipi yillik bakim olan bakimlari getir"
    m_bakim_tipi = re.search(
        r"bakim\s+tipi\s+(.+?)\s+olan",
        q,
        flags=re.IGNORECASE,
    )
    if m_bakim_tipi:
        raw_val = m_bakim_tipi.group(1).strip()
        if raw_val:
            # Fazla genel kelimeleri kirp: "bakim" tekrari vb.
            cleaned = re.sub(r"\bbakim\b", "", raw_val, flags=re.IGNORECASE).strip()
            cleaned = cleaned or raw_val
            candidates.append(
                {
                    "table": "Bakimlar",
                    "column": "BakimTipiAdi",
                    "type": "text",
                    "operator": "=",
                    "value": cleaned,
                }
            )

    # Genel metin kaliplari:
    # "<alan> <deger> olan ..." benzeri niyetleri bos LIKE value durumundan kurtar.
    # normalize_query kullanildigi icin turkce karakterler ascii'lesmis olabilir.
    text_patterns = [
        (r"tapu\s+turu\s+(.+?)\s+olan", "tapu"),
        (r"kullanim\s+amaci\s+(.+?)\s+olan", "kullanim"),
        (r"kullanim\s+turu\s+(.+?)\s+olan", "kullanim"),
        (r"yapi\s+kalitesi\s+(.+?)\s+olan", "kalite"),
        (r"sigorta\s+tipi\s+(.+?)\s+olan", "sigorta"),
        (r"sigorta\s+firmasi\s+(.+?)\s+olan", "sigorta"),
        (r"bakim\s+firmasi\s+(.+?)\s+olan", "bakim"),
        (r"vergi\s+tipi\s+(.+?)\s+olan", "vergi"),
        (r"sozlesme\s+tipi\s+(.+?)\s+olan", "sozlesme"),
        (r"garanti\s+tipi\s+(.+?)\s+olan", "garanti"),
        (r"garanti\s+firmasi\s+(.+?)\s+olan", "garanti"),
        (r"gider\s+tipi\s+(.+?)\s+olan", "gider"),
        (r"satilabilirlik\s+turu\s+(.+?)\s+olan", "satilabilirlik"),
        (r"hisse\s+tipi\s+(.+?)\s+olan", "hisse"),
        (r"terkin\s+sebebi\s+(.+?)\s+olan", "terkin"),
        (r"markasi\s+(.+?)\s+olan", "marka"),
        (r"marka(si)?\s+(.+?)\s+olan", "marka"),
    ]

    # "X olan" sonrasinda gelen genel isimleri kirpmak icin
    # en sik gorulen hedef-son ekleri.
    trailing_noise = re.compile(
        r"\b(varliklarimi|varliklari|tasinmazlarimi|tasinmazlari|bakimlarimi|bakimlari|araclarimi|araclari|raporlarimi|raporlari)\b"
    )

    for pat, keyword in text_patterns:
        m = re.search(pat, q, flags=re.IGNORECASE)
        if not m:
            continue
        raw_val = (m.group(1) if m.lastindex else "").strip()
        raw_val = trailing_noise.sub("", raw_val).strip()
        if not raw_val:
            continue
        _upsert_text_candidate(keyword, raw_val, operator="LIKE")

    # Plaka ve ruhsat tarihi gibi alanlar icin acik fallback
    m_plaka = re.search(r"\b(\d{2}\s*[a-z]{1,3}\s*\d{2,4})\b", q, flags=re.IGNORECASE)
    if m_plaka and "plaka" in q:
        _append_candidate("plaka", m_plaka.group(1).upper().replace("  ", " ").strip())
    if "ruhsat" in q and "tarih" in q:
        _append_candidate("ruhsat", "tarih")

    merged = _coerce_filters_to_schema(out + candidates, schema_map)
    return merged


# =============================================================================
# KAYNAK 3 / 3 — LLM: `llm_filters_generate` (mock dallanmasi yukarida)
# =============================================================================


def llm_filters_generate(
    query: str, use_mock: bool = False, debug: bool = False
) -> List[Dict[str, str]]:
    schema_map = _load_schema_map()
    normalized_query = normalize_query(query)
    if use_mock:
        one = _coerce_filter_to_schema(mock_llm_filter_generate(normalized_query), schema_map)
        return [one] if one else []

    min_expected = _estimate_min_filter_count(normalized_query)
    best_so_far: List[Dict[str, str]] = []
    allowed_schema_map, hints_json = _embedding_llm_schema_and_hints(
        normalized_query, schema_map, max_tables=EMBED_LLM_MAX_TABLES
    )
    for attempt in range(OLLAMA_NUM_RETRIES + 1):
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": _ollama_prompt(
                normalized_query, allowed_schema_map, hints_json
            ),
            "stream": False,
            "format": "json",
            "options": {
                "temperature": OLLAMA_TEMPERATURE,
                "num_predict": OLLAMA_NUM_PREDICT,
            },
        }
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            OLLAMA_URL,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=OLLAMA_TIMEOUT_SEC) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except (error.URLError, TimeoutError, socket.timeout, json.JSONDecodeError):
            continue

        raw_response = body.get("response", "")
        result = _try_parse_json_value(raw_response)
        if debug and result is None:
            print(f"[DEBUG] raw_response={raw_response[:600]!r}")
            print(f"[DEBUG] allowed_tables={list(allowed_schema_map.keys())}")
        if isinstance(result, dict):
            raw_list = [result]
        elif isinstance(result, list):
            raw_list = [x for x in result if isinstance(x, dict)]
        else:
            continue

        cleaned_list: List[Dict[str, str]] = []
        for item in raw_list:
            cleaned_list.append(
                {
                    "table": str(item.get("table", "")),
                    "column": str(item.get("column", "")),
                    "type": str(item.get("type", "")),
                    "operator": str(item.get("operator", "")),
                    "value": str(item.get("value", "")),
                }
            )
        coerced = _coerce_filters_to_schema(
            cleaned_list, schema_map, allowed_schema_map=allowed_schema_map
        )
        if debug:
            print(f"[DEBUG] parsed={cleaned_list}")
            print(f"[DEBUG] coerced={coerced}")
            print(f"[DEBUG] min_expected={min_expected} attempt={attempt}")
            print(f"[DEBUG] normalized_query={normalized_query}")
        if len(coerced) > len(best_so_far):
            best_so_far = coerced
        # Beklenen minimum kosul yakalandiysa erken don.
        if len(coerced) >= min_expected:
            return coerced

    if len(best_so_far) < min_expected:
        best_so_far = _augment_filters_from_query(normalized_query, schema_map, best_so_far)
    return best_so_far


def llm_filter_generate(
    query: str, use_mock: bool = False, debug: bool = False
) -> Dict[str, str]:
    # Geriye uyumluluk: eski kod tek filter bekliyorsa ilkini don.
    filters = llm_filters_generate(query, use_mock=use_mock, debug=debug)
    return filters[0] if filters else {}


# ----------------------------------------------------------------------
# SQL uretimi
# ----------------------------------------------------------------------

def _sql_quote_value(value: str, column_type: str) -> str:
    """Tip bazli SQL literal uretir. Basit SQL injection koruma icin tek
    tirnak escape eder."""
    escaped = value.replace("'", "''")
    if _operator_bucket_key(column_type) in ("int", "float"):
        return escaped
    return f"'{escaped}'"


def _strip_redundant_quotes(s: str) -> str:
    """LLM'in value'ya ekledigi dis SQL tirnaklarini soyar (cift kat tekrar quote onleme)."""
    s = s.strip()
    for _ in range(6):
        if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
            s = s[1:-1].strip()
            continue
        break
    return s


def _normalize_filter_value(value: str, operator: str) -> str:
    op = (operator or "").strip().upper()
    v = value.strip() if isinstance(value, str) else str(value).strip()
    if op == "BETWEEN" and re.search(r"(?i)\s+and\s+", v):
        parts = re.split(r"(?i)\s+and\s+", v, maxsplit=1)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            low = _strip_redundant_quotes(parts[0])
            high = _strip_redundant_quotes(parts[1])
            return f"{low} AND {high}"
    return _strip_redundant_quotes(v)


def generate_sql(filter_info: Dict[str, str]) -> str:
    """
    filter_info'dan tek-tablo WHERE'li bir SELECT uretir. Value bosaysa
    guvenli bir sorgu (WHERE 1=1 LIMIT 10) doner; validate_sql bunu
    kabul etmez ve fallback'a gecer.
    """
    if not filter_info:
        return ""
    table = filter_info["table"]
    column = filter_info["column"]
    column_type = filter_info.get("type", "text")
    operator = (filter_info.get("operator") or "").strip().upper()
    value = filter_info.get("value", "")
    value = _normalize_filter_value(value, operator)

    if not value:
        return f"SELECT * FROM {table} WHERE 1=1 LIMIT 10;"

    if operator == "LIKE":
        pattern = value if "%" in value else f"%{value}%"
        escaped = pattern.replace("'", "''")
        return f"SELECT * FROM {table} WHERE {column} LIKE '{escaped}';"

    if operator == "BETWEEN":
        if " AND " in value.upper():
            parts = [p.strip() for p in re.split(r"(?i)\s+AND\s+", value, maxsplit=1)]
            if len(parts) == 2 and parts[0] and parts[1]:
                low = _sql_quote_value(parts[0], column_type)
                high = _sql_quote_value(parts[1], column_type)
                return (
                    f"SELECT * FROM {table} WHERE "
                    f"{column} BETWEEN {low} AND {high};"
                )
        literal = _sql_quote_value(value, column_type)
        return f"SELECT * FROM {table} WHERE {column} = {literal};"

    if operator == "IN":
        items = [_strip_redundant_quotes(p.strip()) for p in value.split(",") if p.strip()]
        literals = ", ".join(_sql_quote_value(i, column_type) for i in items)
        return f"SELECT * FROM {table} WHERE {column} IN ({literals});"

    literal = _sql_quote_value(value, column_type)
    return f"SELECT * FROM {table} WHERE {column} {operator} {literal};"


def fallback_sql(filter_info: Dict[str, str]) -> str:
    table = filter_info.get("table") or "Bakimlar"
    return f"SELECT * FROM {table} WHERE 1=1 LIMIT 10;"


# ----------------------------------------------------------------------
# Dogrulama + finalizasyon
# ----------------------------------------------------------------------

def validate_sql(sql: str) -> bool:
    required_tokens = ["SELECT", "FROM", "WHERE"]
    up = sql.upper()
    ok = all(t in up for t in required_tokens) and sql.strip().endswith(";")
    if not ok:
        return False
    # "WHERE 1=1 LIMIT ..." safe-fallback SQL'leri anlamli filter
    # uretememis olur; validate_and_finalize bunu gorup fallback'a gecer.
    if "WHERE 1=1" in up:
        return False
    if " BETWEEN " in up:
        return " AND " in up
    if " LIKE " in up:
        return ("LIKE '%" in up) or ("LIKE '" in up)
    return True


def _looks_reasonable(sql: str) -> bool:
    if not sql:
        return False
    up = sql.upper()
    if "SELECT" not in up or "FROM" not in up:
        return False
    if " JOIN " in up:
        return False
    if ";" in sql.strip()[:-1]:
        return False
    return True


def _llm_self_check_stub(sql: str) -> bool:
    return bool(sql)


SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", "")


def _try_execute_sqlite(sql: str, timeout_s: float = 2.0) -> bool:
    if not SQLITE_DB_PATH or not os.path.exists(SQLITE_DB_PATH):
        return False
    try:
        conn = sqlite3.connect(SQLITE_DB_PATH, timeout=timeout_s)
        conn.execute(sql).fetchall()
        conn.close()
        return True
    except Exception:
        return False


def validate_and_finalize_sql(
    sql: str,
    filter_info: Optional[Dict[str, str]] = None,
    enable_execution_check: bool = False,
) -> Tuple[bool, str]:
    valid = (
        validate_sql(sql)
        and _looks_reasonable(sql)
        and _llm_self_check_stub(sql)
    )
    if enable_execution_check:
        valid = valid and _try_execute_sqlite(sql)
    if valid:
        return True, sql

    fb = fallback_sql(filter_info or {})
    if validate_sql(fb) and _looks_reasonable(fb):
        return False, fb
    return False, ""


# ----------------------------------------------------------------------
# CLI demo
# ----------------------------------------------------------------------

DEFAULT_DEMO_QUERIES = [
    "Belediye kurumu Vergilerini getir.",
    "Bakim tutari 10000 TL ustu olan varliklari getir.",
    "2026 yilinda muayene tarihi dolacak ruhsatlari listele.",
    "Bakim firmasi 'Dogus Oto' olan araclari getir.",
    "Satilabilirligi 'Satisi Guc' olan mulkler.",
    "Imar emsali 2.5 ustu olan arsalari bul.",
    "Isminde 'Yilmaz' gecen kullanicilari filtrele.",
    "Plaka '34 ABC 123' olan araci getir.",
]


def _source_label(src: str) -> str:
    return {"retrieval": "retrieval", "mock": "mock", "llm": "ollama"}.get(src, src)


# =============================================================================
# TEK DIS GIRIS — `_generate_filters`
# =============================================================================
# FastAPI `/qa/set` ve degerlendirme scriptleri burayi cagirir.
# `source`: "retrieval" | "mock" | "llm"
# Donus: [{"table","column","type","operator","value"}, ...]
# Uc kaynak ortak postprocess zincirinden gecer (tescil, plaka, bos value, vb.).


def _generate_filters(
    query: str, source: str, debug: bool
) -> List[Dict[str, str]]:
    def _infer_value_for_empty_filter(
        raw_query: str,
        table: str,
        column: str,
    ) -> Optional[str]:
        q = normalize_query(raw_query or "").lower()

        def _first_group(patterns: List[str]) -> Optional[str]:
            for p in patterns:
                m = re.search(p, q, flags=re.IGNORECASE)
                if m:
                    v = (m.group(1) or "").strip()
                    if v:
                        return v
            return None

        # ------------------------------------------------------------------
        # Bos `value` tamamlama: (tablo, kolon) -> soruda aranacak regex listesi
        # ------------------------------------------------------------------
        # Bu sozluk "hangi kolonlarda filtre uretilebilir" listesi DEGILDIR.
        # Sadece `_postprocess_clean_and_fill_empty_filters` icinde LIKE/=/IN
        # + bos value durumunda sorudan metin yakalamak icin kullanilir.
        # Anahtarda olmayan kolonlar icin baska yollar (LLM degeri, retrieval
        # regex, allow_empty_targets) devreye girer veya satir silinebilir.

        col_patterns: Dict[Tuple[str, str], List[str]] = {
            ("Tasinmazlar", "TapuTuruAd"): [r"tapu(?:lar)?\s+turu\s+([a-z0-9çğıöşü]+)"],
            ("Ruhsatlar", "Marka"): [r"markasi\s+([a-z0-9çğıöşü]+)"],
            ("Vergiler", "VergiTipiAd"): [r"vergi(?:ler)?\s+tipi\s+([a-z0-9çğıöşü]+)"],
            ("Sozlesmeler", "SozlesmeTipiAd"): [r"sozlesme\s+tipi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Sigortalar", "SigortaTipiAd"): [r"sigorta\s+tipi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Garantiler", "GarantiTipiAdi"): [r"garanti\s+tipi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Bakimlar", "BakimTipiAdi"): [r"bakim\s+tipi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Giderler", "GiderTipiAdi"): [r"gider\s+tipi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Bakimlar", "BakimFirmasi"): [r"bakim\s+firmasi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Sigortalar", "SigortaFirmasi"): [r"sigorta\s+firmasi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Garantiler", "GarantiFirmasi"): [r"garanti\s+firmasi\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Mulkiyetler", "MalikAdSoyad"): [r"mulkiyeti\s+([a-z0-9çğıöşü ]+?)\s+olan(?:lar)?"],
            ("Mulkiyetler", "TerkinSebebi"): [r"terkin\s+sebebi\s+([a-z0-9çğıöşü ]+?)\s+olan(?:lar)?"],
            ("Yapilar", "YapiKalitesi"): [r"yapi\s+kalitesi\s+([a-z0-9çğıöşü]+)\s+olan[a-zçğıöşü]*"],
            ("Yapilar", "KullanimTuru"): [r"kullanim\s+(?:amaci|turu)\s+([a-z0-9çğıöşü]+)\s+olan[a-zçğıöşü]*"],
            ("Yapilar", "KattakiKonum"): [r"kattaki\s+konum(?:u)?\s+([a-z0-9çğıöşü ]+?)\s+olan[a-zçğıöşü]*"],
            ("Yapilar", "CepheYonu"): [r"([a-z0-9çğıöşü]+)\s+cephe\s+olan[a-zçğıöşü]*"],
            ("Varliklar", "TipAdi"): [r"varlik(?:lar)?\s+tipi\s+([a-z0-9çğıöşü]+)"],
            ("Varliklar", "Durum"): [r"durum(?:u)?\s+([a-z0-9çğıöşü]+)\s+varliklar"],
            ("Imarlar", "YapiNizami"): [r"yapi\s+nizami\s+([a-z0-9çğıöşü]+)\s+olan"],
            ("Sozlesmeler", "Taraf"): [r"([a-z0-9çğıöşü]+)\s+isimli\s+varlig"],
        }

        v = _first_group(col_patterns.get((table, column), []))
        if v:
            return v

        # Konum ifadeleri: "ankaradaki", "göztepede", "erbadaki" vb.
        if (table, column) in {
            ("Tasinmazlar", "IlAd"),
            ("Tasinmazlar", "IlceAd"),
            ("Tasinmazlar", "Mahalle"),
        }:
            m = _LOKATIF_YER_RX.search(q)
            if m:
                return m.group(1)

        return None

    def _append_if_missing(
        items: List[Dict[str, str]],
        table: str,
        column: str,
        operator: str,
        value: str,
        typ: Optional[str] = None,
    ) -> None:
        for it in items:
            if str(it.get("table", "")) == table and str(it.get("column", "")) == column:
                # Ayni hedef zaten varsa ve value bos ise yeni degerle doldur.
                if not str(it.get("value", "")).strip() and str(value).strip():
                    it["value"] = value
                    it["operator"] = operator
                    if typ:
                        it["type"] = typ
                return
        schema = _load_schema_map()
        inferred_type = typ or schema.get(table, {}).get(column, "text")
        items.append(
            {
                "table": table,
                "column": column,
                "operator": operator,
                "value": value,
                "type": inferred_type,
            }
        )

    def _month_bounds(base_date: datetime.date) -> Tuple[str, str]:
        start = base_date.replace(day=1)
        if start.month == 12:
            next_start = start.replace(year=start.year + 1, month=1, day=1)
        else:
            next_start = start.replace(month=start.month + 1, day=1)
        end = next_start - datetime.timedelta(days=1)
        return start.isoformat(), end.isoformat()

    def _shift_month(base_date: datetime.date, delta_months: int) -> datetime.date:
        y = base_date.year
        m = base_date.month + delta_months
        while m > 12:
            y += 1
            m -= 12
        while m < 1:
            y -= 1
            m += 12
        return datetime.date(y, m, 1)

    def _extract_date_range_intent(raw_query: str) -> Optional[Tuple[str, str]]:
        q = (raw_query or "").lower()
        today = datetime.date.today()
        if "onumuzdeki ay" in q or "önümüzdeki ay" in q:
            return _month_bounds(_shift_month(today, 1))
        if "gecmis ay" in q or "geçmiş ay" in q or "gecen ay" in q or "geçen ay" in q:
            return _month_bounds(_shift_month(today, -1))
        if "bu ay" in q:
            return _month_bounds(today)
        if "bir yil icinde" in q or "bir yıl içinde" in q:
            return ((today - datetime.timedelta(days=365)).isoformat(), today.isoformat())
        return None

    def _geo_kind_for_value(value: str) -> Optional[str]:
        """
        Il/ilce adlari icin value'nin "il" mi "ilce" mi oldugunu dondur.
        Bulunamazsa None.
        """
        if not value:
            return None
        geo_types = load_il_ilce_name_types()
        for v in token_variants_for_geo_match(value):
            kind = geo_types.get(v)
            if kind:
                return kind
        return None

    def _postprocess_il_ilce_columns(filters: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """
        LLM bazen IlAd/IlceAd kolonu degistirerek deger uretir.
        Bu fonksiyon bilinen il/ilce isim listesine gore kolonu duzeltir.
        """
        out: List[Dict[str, str]] = []
        seen = set()
        for f in filters:
            t = str(f.get("table", ""))
            c = str(f.get("column", ""))
            v = str(f.get("value", ""))
            if t == "Tasinmazlar" and c in {"IlAd", "IlceAd"} and v:
                # "arac" gibi kelimeler hem sorguda tasit anlaminda gecer
                # hem de Turkiye'de il/ilce adi olabilen bir cakisadir.
                # Burada sorgu baglamina gore bu tip uydurmaya izin vermiyoruz.
                v_norm = (
                    v.lower()
                    .replace("ç", "c")
                    .replace("ğ", "g")
                    .replace("ı", "i")
                    .replace("ö", "o")
                    .replace("ş", "s")
                    .replace("ü", "u")
                    .strip()
                )
                if v_norm in {"arac", "araba", "otomobil"}:
                    continue

                kind = _geo_kind_for_value(v)
                # Value bilinen il/ilce degilse bu filter uydurma demektir -> sil.
                if kind is None:
                    continue
                if kind == "il" and c == "IlceAd":
                    f = {**f, "column": "IlAd"}
                    c = "IlAd"
                elif kind == "ilce" and c == "IlAd":
                    f = {**f, "column": "IlceAd"}
                    c = "IlceAd"

            key = (t, c, str(f.get("operator", "")), v)
            if key in seen:
                continue
            seen.add(key)
            out.append(f)
        return out

    def _postprocess_tescil_requested_fields(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        """
        "plakalı aracımın tescil tarihini nedir" gibi "kolon degerini sorma"
        durumlarinda LLM sadece plaka hedefi uretip TescilTarihi hedefini
        unutabiliyor. Degeri somut verilmedigi icin value'yu bos birakiyoruz.
        """
        q = (raw_query or "").lower()
        if "tescil" not in q or "tarih" not in q:
            return filters

        # Plaka var mi? (plaka kodu ya da "plakalı/plaka" kelimesi)
        m_plaka = re.search(
            r"\b(\d{2}\s*[a-z]{1,3}\s*\d{2,4})\b",
            q,
            flags=re.IGNORECASE,
        )
        has_plate_word = "plaka" in q or "plakali" in q
        if not (m_plaka or has_plate_word):
            return filters

        has_tescil_target = any(
            str(f.get("table", "")) == "Ruhsatlar"
            and str(f.get("column", "")) == "TescilTarihi"
            for f in filters
        )
        if has_tescil_target:
            return filters

        # Value bilinmedigi icin bos deger. Tip/tarih kolonu oldugu icin timestamptz.
        filters = list(filters)
        filters.append(
            {
                "table": "Ruhsatlar",
                "column": "TescilTarihi",
                "operator": "=",
                "value": "",
                "type": "timestamptz",
            }
        )
        return filters

    def _postprocess_sasi_requested_fields(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        q = (raw_query or "").lower()
        if "sasi" not in q and "şasi" not in q:
            return filters
        has_target = any(
            str(f.get("table", "")) == "Ruhsatlar"
            and str(f.get("column", "")) == "SasiNo"
            for f in filters
        )
        if has_target:
            return filters
        out = list(filters)
        _append_if_missing(out, "Ruhsatlar", "SasiNo", "=", "")
        return out

    def _postprocess_mulkiyet_requested_fields(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        q = normalize_query(raw_query or "").lower()
        out = list(filters)
        if "terkin" in q and ("gunu" in q or "tarihi" in q or "son terkin" in q):
            _append_if_missing(out, "Mulkiyetler", "TerkinTarihi", "=", "")
        if "sonlanma sebebi" in q or ("terkin sebebi" in q and "miras" not in q):
            _append_if_missing(out, "Mulkiyetler", "TerkinSebebi", "=", "")
        return out

    def _postprocess_plate_filters(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        """
        Plaka kodu gecen sorgularda (06dt0724, 34 abc 456 vb.) en az bir
        Ruhsatlar.Plaka filtresi olmasini garanti eder.
        Ayrica "plakasi 34 ile baslayan" gibi il kodu oneki -> Plaka LIKE '34%'.
        """
        q = normalize_query(raw_query or "").lower()

        has_plate_context = any(
            kw in q for kw in ("plaka", "plakali", "plakalı", "arac", "araç", "ruhsat")
        )
        if not has_plate_context:
            return filters

        plate_op = "="
        plate_val = ""

        m_plaka = re.search(
            r"\b(\d{2}\s*[a-z]{1,3}\s*\d{2,4})\b",
            q,
            flags=re.IGNORECASE,
        )
        if m_plaka:
            plate_val = re.sub(r"\s+", "", m_plaka.group(1)).upper()
        else:
            m_prefix = re.search(
                r"plakasi?\s+(\d{2})\s+ile\s+baslayan",
                q,
                flags=re.IGNORECASE,
            )
            if not m_prefix:
                m_prefix = re.search(
                    r"\b(\d{2})\s+ile\s+baslayan",
                    q,
                    flags=re.IGNORECASE,
                )
            if m_prefix:
                plate_op = "LIKE"
                plate_val = f"{m_prefix.group(1)}%"

        if not plate_val:
            return filters

        has_plate_target = any(
            str(f.get("table", "")) == "Ruhsatlar"
            and str(f.get("column", "")) == "Plaka"
            for f in filters
        )
        if has_plate_target:
            return filters

        out = list(filters)
        # Tasit sorusu: Tasinmazlar il/hepsi yanlis pozitif olabiliyor.
        if "arac" in q and plate_val:
            out = [
                f
                for f in out
                if not (
                    str(f.get("table", "")) == "Tasinmazlar"
                    and str(f.get("column", "")) in {"IlAd", "IlceAd", "Mahalle"}
                )
            ]
        out.append(
            {
                "table": "Ruhsatlar",
                "column": "Plaka",
                "operator": plate_op,
                "value": plate_val,
                "type": "text",
            }
        )
        return _coerce_filters_to_schema(out, _load_schema_map())

    def _postprocess_muayene_filters(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        """
        "muayene tarihi biten araçlar" gibi sorgularda LLM bazen alakasiz
        kolon (örn. Tasinmazlar.IlceAd) uydurabiliyor. Bu durumda:
          - Tasinmazlar hedeflerini sil
          - Ruhsatlar.MuayeneGecerlilikTarihi icin <= bugun filtresini zorla
        """
        q = (raw_query or "").lower()
        if "muayene" not in q:
            return filters

        # Sona ermis / gecmis gibi negatif durumlar varsa <= bugun kullan.
        ended = any(
            s in q
            for s in (
                "biten",
                "bitmis",
                "gecikmis",
                "geçikmiş",
                "gecmiş",
                "geçmiş",
                "sonu",
                "sona eren",
                "gecerliligi biten",
                "gecerlilik tarihi",
                "gecerlilik",
            )
        )

        # Bugun tarihini dinamik cek (server timezone).
        today = datetime.date.today().isoformat()  # "YYYY-MM-DD"

        out: List[Dict[str, str]] = []
        seen = set()

        # once Tasinmazlar filtrelerini atalim (arac/muayene sorgusu icin alakasiz).
        for f in filters:
            t = str(f.get("table", ""))
            c = str(f.get("column", ""))
            if t == "Tasinmazlar":
                continue

            # Ruhsatlar.MuayeneGecerlilikTarihi varsa, zorla guncelleyelim.
            if t == "Ruhsatlar" and c == "MuayeneGecerlilikTarihi" and ended:
                f = {**f, "operator": "<=", "value": today, "type": "timestamptz"}
                c = "MuayeneGecerlilikTarihi"

            key = (
                str(f.get("table", "")),
                str(f.get("column", "")),
                str(f.get("operator", "")),
                str(f.get("value", "")),
            )
            if key in seen:
                continue
            seen.add(key)
            out.append(f)

        # Muayene biten icin filtrenin mutlaka olmasini sagla.
        if ended:
            found = any(
                str(f.get("table", "")) == "Ruhsatlar"
                and str(f.get("column", "")) == "MuayeneGecerlilikTarihi"
                for f in out
            )
            if not found:
                out.append(
                    {
                        "table": "Ruhsatlar",
                        "column": "MuayeneGecerlilikTarihi",
                        "operator": "<=",
                        "value": today,
                        "type": "timestamptz",
                    }
                )

        return out

    def _postprocess_date_domain_filters(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        """
        Tarih sorularinda (bakim/sigorta/vergi/garanti/sozlesme) tablo/kolon dogru
        retrieval'da gorunse bile target bos kalabiliyor. Bu durumda sorgu niyetinden
        deterministic olarak tarih filtresi ekler/gunceller.
        """
        q = normalize_query(raw_query).lower()
        today = datetime.date.today().isoformat()

        domain_map = [
            ("bakim", "Bakimlar", "SonrakiBakimTarihi", "BakimTarihi"),
            ("sigorta", "Sigortalar", "BitisTarihi", "BaslangicTarihi"),
            ("vergi", "Vergiler", "SonrakiVergiTarihi", "VergiTarihi"),
            ("garanti", "Garantiler", "BitisTarihi", "BaslangicTarihi"),
            ("sozlesme", "Sozlesmeler", "BitisTarihi", "BaslangicTarihi"),
            ("sözleşme", "Sozlesmeler", "BitisTarihi", "BaslangicTarihi"),
            ("kontrat", "Sozlesmeler", "BitisTarihi", "BaslangicTarihi"),
            ("anlasma", "Sozlesmeler", "BitisTarihi", "BaslangicTarihi"),
            ("anlaşma", "Sozlesmeler", "BitisTarihi", "BaslangicTarihi"),
        ]

        selected: Optional[Tuple[str, str, str]] = None
        for token, table, due_col, event_col in domain_map:
            if token in q:
                selected = (table, due_col, event_col)
                break

        if not selected:
            return filters

        table, due_col, event_col = selected

        ended = any(
            s in q
            for s in (
                "biten",
                "bitmis",
                "bitmiş",
                "gecmis",
                "geçmiş",
                "gecen",
                "geçen",
                "suresi dolmus",
                "süresi dolmuş",
                "dolmus",
                "dolmuş",
            )
        )
        upcoming = any(
            s in q
            for s in (
                "dolacak",
                "dolacağı",
                "dolacagi",
                "bitecek",
                "yaklasan",
                "yaklaşan",
            )
        )
        date_range = _extract_date_range_intent(raw_query)

        if not ended and not date_range and not upcoming:
            return filters

        if date_range:
            target_col = event_col if ("bir yil icinde" in q or "bir yıl içinde" in q) else due_col
            desired_operator = "BETWEEN"
            desired_value = f"{date_range[0]} AND {date_range[1]}"
        elif ended:
            target_col = due_col
            desired_operator = "<="
            desired_value = today
        elif upcoming:
            target_col = due_col
            desired_operator = ">="
            desired_value = today
        else:
            return filters

        out: List[Dict[str, str]] = []
        replaced = False
        for f in filters:
            t = str(f.get("table", ""))
            c = str(f.get("column", ""))
            if t == table and c in {due_col, event_col}:
                if not replaced:
                    out.append(
                        {
                            "table": table,
                            "column": target_col,
                            "operator": desired_operator,
                            "value": desired_value,
                            "type": "timestamptz",
                        }
                    )
                    replaced = True
                continue
            out.append(f)

        if not replaced:
            out.append(
                {
                    "table": table,
                    "column": target_col,
                    "operator": desired_operator,
                    "value": desired_value,
                    "type": "timestamptz",
                }
            )

        return _coerce_filters_to_schema(out, _load_schema_map())

    def _postprocess_clean_and_fill_empty_filters(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        """
        Bos value gelen filters'larda:
          - Mümkünse query'den value türet.
          - Türetilemiyorsa anlamsız boş text filtresini temizle.
        """
        out: List[Dict[str, str]] = []
        q = normalize_query(raw_query or "").lower()
        allow_empty_targets = {
            ("Ruhsatlar", "SasiNo"),
            ("Ruhsatlar", "TescilTarihi"),
            ("Mulkiyetler", "TerkinTarihi"),
            ("Mulkiyetler", "TerkinSebebi"),
        }
        for f in filters:
            t = str(f.get("table", ""))
            c = str(f.get("column", ""))
            typ = str(f.get("type", "")).lower()
            op = str(f.get("operator", "")).upper()
            val = str(f.get("value", "")).strip()

            if not val and op in {"LIKE", "=", "IN"}:
                inferred = _infer_value_for_empty_filter(raw_query, t, c)
                if inferred:
                    # Durum kolonu int: aktif/pasif map.
                    if (t, c) == ("Varliklar", "Durum"):
                        inf_l = inferred.lower()
                        if inf_l in {"aktif", "active"}:
                            inferred = "1"
                        elif inf_l in {"pasif", "inactive"}:
                            inferred = "0"
                    f = {**f, "value": inferred}
                    val = inferred
                else:
                    # Bos value ile filtre anlamsizsa kaldir.
                    if (t, c) in allow_empty_targets and any(k in q for k in ("sasi", "şasi", "tescil", "terkin", "sonlanma")):
                        out.append(f)
                        continue
                    if typ in {"text", "varchar", "character varying", "", "int", "float", "numeric", "double precision"}:
                        continue

            out.append(f)

        return _coerce_filters_to_schema(out, _load_schema_map())

    def _postprocess_pattern_fallbacks(
        filters: List[Dict[str, str]],
        raw_query: str,
    ) -> List[Dict[str, str]]:
        """
        Sorguda kuvvetli bir desen varsa, retrieval/llm hedefi eksik kalsa bile
        deterministic target ekler.
        """
        q = normalize_query(raw_query or "").lower()
        out = list(filters)

        def _capture(pattern: str) -> Optional[str]:
            m = re.search(pattern, q, flags=re.IGNORECASE)
            if not m:
                return None
            v = (m.group(1) or "").strip()
            return v or None

        v = _capture(r"tapu\s+turu\s+([a-z0-9çğıöşü]+)")
        if v:
            _append_if_missing(out, "Tasinmazlar", "TapuTuruAd", "LIKE", v)

        v = _capture(r"varlik\s+tipi\s+([a-z0-9çğıöşü]+)\s+olan")
        if not v:
            v = _capture(r"varlik\s+tipi\s+([a-z0-9çğıöşü]+)")
        if v:
            _append_if_missing(out, "Varliklar", "TipAdi", "LIKE", v)

        v = _capture(r"durumu\s+([a-z0-9çğıöşü]+)\s+varliklar")
        if v:
            mapped = "1" if v in {"aktif", "active"} else ("0" if v in {"pasif", "inactive"} else v)
            _append_if_missing(out, "Varliklar", "Durum", "=", mapped, "int")

        v = _capture(r"vergi\s+tipi\s+([a-z0-9çğıöşü]+)")
        if v:
            _append_if_missing(out, "Vergiler", "VergiTipiAd", "LIKE", v)

        v = _capture(r"garanti\s+tipi\s+([a-z0-9çğıöşü ]+?)\s+olan")
        if not v:
            v = _capture(r"garanti\s+tipi\s+([a-z0-9çğıöşü ]+)")
        if v:
            _append_if_missing(out, "Garantiler", "GarantiTipiAdi", "LIKE", v)

        v = _capture(r"yapi\s+nizami\s+([a-z0-9çğıöşü]+)\s+olan")
        if v:
            _append_if_missing(out, "Imarlar", "YapiNizami", "LIKE", v)

        v = _capture(r"([a-z0-9çğıöşü]+)\s+isimli\s+varlig")
        if v and ("sozlesme" in q or "sözleşme" in q or "kontrat" in q):
            _append_if_missing(out, "Sozlesmeler", "Taraf", "LIKE", v)

        # Sayisal desenler
        m_wc = re.search(r"\b(\d+)\s+den\s+fazla\s+wc", q)
        if m_wc:
            _append_if_missing(out, "Yapilar", "WcSayisi", ">", m_wc.group(1), "int")
        m_at = re.search(r"ana\s+tasinmaz\s+yuz\s+olcumu\s+(\d+)", q)
        if m_at:
            op = _derive_comparison_operator(q) or ">"
            _append_if_missing(out, "Tasinmazlar", "ATYuzOlcumu", op, m_at.group(1), "double precision")
        # "yuz olcumu 100 metrekareden fazla ..." gibi genel yuzolcumu ifadesi
        # tasinmaz/arsa baglaminda default olarak ATYuzOlcumu'na yonlendir.
        m_yuz = re.search(r"yuz\s+olcumu\s+(\d+)", q)
        if m_yuz and any(w in q for w in ("tasinmaz", "arsa", "gayrimenkul", "varlik", "daire")):
            op = _derive_comparison_operator(q) or ">"
            # Genel "yuz olcumu" ifadesinde ana tasinmaz alanini tercih et.
            out = [
                f
                for f in out
                if not (
                    str(f.get("table", "")) == "Tasinmazlar"
                    and str(f.get("column", "")) in {"BBBrutYuzOlcumu", "BBNetYuzOlcumu"}
                )
            ]
            _append_if_missing(out, "Tasinmazlar", "ATYuzOlcumu", op, m_yuz.group(1), "double precision")

        # "kileri olan" / "mutfagi olan" gibi sayisal alanlarda implicit > 0
        if "kileri olan" in q or ("kiler" in q and "olan" in q):
            _append_if_missing(out, "Yapilar", "KilerSayisi", ">", "0", "int")
        if "mutfagi olan" in q or ("mutfak" in q and "olan" in q):
            _append_if_missing(out, "Yapilar", "MutfakSayisi", ">", "0", "int")

        # "2 balkonlu" / normalize sonrasi "2 balkon lu daire" -> Yapilar.BalkonSayisi
        m_balkon = re.search(r"\b(\d+)\s+balkon\s*lu\b", q, flags=re.IGNORECASE)
        if m_balkon:
            _append_if_missing(
                out, "Yapilar", "BalkonSayisi", "=", m_balkon.group(1), "int"
            )

        # "5. katta" / "5 katta" -> Yapilar.KatNo
        m_kat = re.search(r"\b(\d+)\.?\s*katta\b", q)
        if m_kat:
            _append_if_missing(out, "Yapilar", "KatNo", "=", m_kat.group(1))
        elif "katta bulunan" in q:
            _append_if_missing(out, "Yapilar", "KatNo", "LIKE", "%")
        # "3 ve daha fazla kat bulunan yapilar" gibi kaliplar
        m_kat_cmp = re.search(r"\b(\d+)\s+(?:ve\s+)?daha\s+(fazla|az)\s+kat\b", q)
        if m_kat_cmp and any(w in q for w in ("yapi", "yapilar", "bina", "kat bulunan")):
            num = m_kat_cmp.group(1)
            direction = m_kat_cmp.group(2)
            op = ">=" if direction == "fazla" else "<="
            _append_if_missing(out, "Yapilar", "BinaToplamKatSayisi", op, num, "int")

        # "göztepede / sancak mahallesinde" gibi yer adlari
        m_loc = _LOKATIF_YER_RX.search(q)
        if m_loc and any(
            w in q
            for w in ("tasinmaz", "varlik", "gayrimenkul", "arsa", "daire", "mesken")
        ):
            token = m_loc.group(1)
            geo_types = load_il_ilce_name_types()
            geo_kind = None
            for vv in token_variants_for_geo_match(token):
                if vv in geo_types:
                    geo_kind = geo_types[vv]
                    token = vv
                    break
            if geo_kind == "il":
                _append_if_missing(out, "Tasinmazlar", "IlAd", "=", token.capitalize())
            elif geo_kind == "ilce":
                _append_if_missing(out, "Tasinmazlar", "IlceAd", "=", token.capitalize())
            else:
                _append_if_missing(out, "Tasinmazlar", "Mahalle", "LIKE", token)

        # Coklu domain tarih niyeti: "bakimi ve garantisi gelecek ay bitecek"
        if ("gelecek ay" in q or "onumuzdeki ay" in q or "önümüzdeki ay" in q) and "bakim" in q and "garanti" in q:
            next_month = _extract_date_range_intent("onumuzdeki ay") or _extract_date_range_intent(q)
            if next_month:
                rng = f"{next_month[0]} AND {next_month[1]}"
                _append_if_missing(out, "Bakimlar", "SonrakiBakimTarihi", "BETWEEN", rng, "timestamptz")
                _append_if_missing(out, "Garantiler", "BitisTarihi", "BETWEEN", rng, "timestamptz")

        return _coerce_filters_to_schema(out, _load_schema_map())

    def _final_rule_fallback(raw_query: str) -> List[Dict[str, str]]:
        """
        Son emniyet ağı: tüm postprocesslerden sonra hala target boşsa,
        belirgin kalıplardan deterministic target üret.
        """
        q = normalize_query(raw_query or "").lower()
        out: List[Dict[str, str]] = []

        def cap(p: str) -> Optional[str]:
            m = re.search(p, q, flags=re.IGNORECASE)
            return (m.group(1).strip() if m and m.group(1) else None)

        # Tip / kategori kalıpları
        for patt, tbl, col in [
            (r"tapu(?:lar)?\s+turu\s+([a-z0-9çğıöşü]+)", "Tasinmazlar", "TapuTuruAd"),
            (r"varlik(?:lar)?\s+tipi\s+([a-z0-9çğıöşü]+)", "Varliklar", "TipAdi"),
            (r"vergi(?:ler)?\s+tipi\s+([a-z0-9çğıöşü]+)", "Vergiler", "VergiTipiAd"),
            (r"garanti(?:ler)?\s+tipi\s+([a-z0-9çğıöşü ]+)", "Garantiler", "GarantiTipiAdi"),
            (r"mulkiyeti\s+([a-z0-9çğıöşü ]+?)\s+olan(?:lar)?", "Mulkiyetler", "MalikAdSoyad"),
            (r"terkin\s+sebebi\s+([a-z0-9çğıöşü ]+?)\s+olan(?:lar)?", "Mulkiyetler", "TerkinSebebi"),
            (r"hisse\s+tipi\s+([a-z0-9çğıöşü ]+?)\s+olan(?:lar)?", "Mulkiyetler", "HisseTipi"),
            (r"yapi\s+nizami\s+([a-z0-9çğıöşü]+)", "Imarlar", "YapiNizami"),
        ]:
            v = cap(patt)
            if v:
                _append_if_missing(out, tbl, col, "LIKE", v)

        # Durum aktif/pasif
        v = cap(r"durum(?:u)?\s+([a-z0-9çğıöşü]+)\s+varliklar")
        if v:
            _append_if_missing(
                out,
                "Varliklar",
                "Durum",
                "=",
                "1" if v in {"aktif", "active"} else ("0" if v in {"pasif", "inactive"} else v),
                "int",
            )

        # Sayısal kalıplar
        m = re.search(r"ana\s+tasinmaz\s+yuz\s+olcumu\s+(\d+)", q)
        if m:
            _append_if_missing(out, "Tasinmazlar", "ATYuzOlcumu", _derive_comparison_operator(q) or ">", m.group(1), "double precision")
        m = re.search(r"\b(\d+)\s+den\s+fazla\s+wc", q)
        if m:
            _append_if_missing(out, "Yapilar", "WcSayisi", ">", m.group(1), "int")
        m_bk = re.search(r"\b(\d+)\s+balkon\s*lu\b", q, flags=re.IGNORECASE)
        if m_bk:
            _append_if_missing(out, "Yapilar", "BalkonSayisi", "=", m_bk.group(1), "int")
        if "kileri olan" in q:
            _append_if_missing(out, "Yapilar", "KilerSayisi", ">", "0", "int")
        m_bb = re.search(r"\b(\d+)\s+daireden\s+fazla\b", q)
        if m_bb:
            _append_if_missing(out, "Yapilar", "BinaToplamBBSayisi", ">", m_bb.group(1), "int")

        # Kat / konum
        m = re.search(r"\b(\d+)\.?\s*katta\b", q)
        if m:
            _append_if_missing(out, "Yapilar", "KatNo", "=", m.group(1))
        elif "katta bulunan" in q:
            _append_if_missing(out, "Yapilar", "KatNo", "LIKE", "%")
        m = re.search(r"kattaki\s+konum(?:u)?\s+([a-z0-9çğıöşü ]+?)\s+olan", q)
        if m:
            _append_if_missing(out, "Yapilar", "KattakiKonum", "LIKE", m.group(1).strip())

        # Plaka + şasi
        m_pl = re.search(r"\b(\d{2}\s*[a-z]{1,3}\s*\d{2,4})\b", q, flags=re.IGNORECASE)
        if m_pl:
            plate = re.sub(r"\s+", "", m_pl.group(1)).upper()
            _append_if_missing(out, "Ruhsatlar", "Plaka", "=", plate, "text")
            if "sasi" in q or "şasi" in q:
                _append_if_missing(out, "Ruhsatlar", "SasiNo", "=", "", "text")

        # Lokasyon fallback: il/ilce veya mahalle
        m_loc = _LOKATIF_YER_RX.search(q)
        if m_loc and any(w in q for w in ("tasinmaz", "varlik", "arsa", "daire", "mesken")):
            token = m_loc.group(1)
            geo_types = load_il_ilce_name_types()
            kind = None
            for vv in token_variants_for_geo_match(token):
                if vv in geo_types:
                    kind = geo_types[vv]
                    token = vv
                    break
            if kind == "il":
                _append_if_missing(out, "Tasinmazlar", "IlAd", "=", token.capitalize())
            elif kind == "ilce":
                _append_if_missing(out, "Tasinmazlar", "IlceAd", "=", token.capitalize())
            else:
                _append_if_missing(out, "Tasinmazlar", "Mahalle", "LIKE", token)

        # Çoklu tarih niyeti
        if ("gelecek ay" in q or "onumuzdeki ay" in q or "önümüzdeki ay" in q) and "bakim" in q and "garanti" in q:
            dr = _extract_date_range_intent("onumuzdeki ay")
            if dr:
                rng = f"{dr[0]} AND {dr[1]}"
                _append_if_missing(out, "Bakimlar", "SonrakiBakimTarihi", "BETWEEN", rng, "timestamptz")
                _append_if_missing(out, "Garantiler", "BitisTarihi", "BETWEEN", rng, "timestamptz")

        return _coerce_filters_to_schema(out, _load_schema_map())

    if source == "retrieval":
        filters = retrieval_embedding_value_filters(query, max_filters=5)
        # Retrieval top-1 kolonda kaldiginda ada/parsel/ilce/numeric gibi
        # acik sinyalleri deterministik sekilde ekleyelim.
        filters = _augment_filters_from_query(query, _load_schema_map(), filters)
        filters = _postprocess_il_ilce_columns(filters)
        filters = _postprocess_plate_filters(filters, query)
        filters = _postprocess_sasi_requested_fields(filters, query)
        filters = _postprocess_mulkiyet_requested_fields(filters, query)
        filters = _postprocess_tescil_requested_fields(filters, query)
        filters = _postprocess_muayene_filters(filters, query)
        filters = _postprocess_date_domain_filters(filters, query)
        filters = _postprocess_pattern_fallbacks(filters, query)
        filters = _postprocess_clean_and_fill_empty_filters(filters, query)
        return filters or _final_rule_fallback(query)
    if source == "mock":
        filters = llm_filters_generate(query, use_mock=True, debug=debug)
        filters = _postprocess_il_ilce_columns(filters)
        filters = _postprocess_plate_filters(filters, query)
        filters = _postprocess_sasi_requested_fields(filters, query)
        filters = _postprocess_mulkiyet_requested_fields(filters, query)
        filters = _postprocess_tescil_requested_fields(filters, query)
        filters = _postprocess_muayene_filters(filters, query)
        filters = _postprocess_date_domain_filters(filters, query)
        filters = _postprocess_pattern_fallbacks(filters, query)
        filters = _postprocess_clean_and_fill_empty_filters(filters, query)
        return filters or _final_rule_fallback(query)
    filters = llm_filters_generate(query, use_mock=False, debug=debug)
    filters = _postprocess_il_ilce_columns(filters)
    filters = _postprocess_plate_filters(filters, query)
    filters = _postprocess_sasi_requested_fields(filters, query)
    filters = _postprocess_mulkiyet_requested_fields(filters, query)
    filters = _postprocess_tescil_requested_fields(filters, query)
    filters = _postprocess_muayene_filters(filters, query)
    filters = _postprocess_date_domain_filters(filters, query)
    filters = _postprocess_pattern_fallbacks(filters, query)
    filters = _postprocess_clean_and_fill_empty_filters(filters, query)
    return filters or _final_rule_fallback(query)


def run_single_query_demo(
    q: str,
    source: str,
    debug: bool,
    enable_execution_check: bool,
    output_mode: str,
) -> None:
    filters = _generate_filters(q, source=source, debug=debug)
    if output_mode == "targets":
        print(json.dumps(filters, ensure_ascii=False))
        return
    print(f"- query      : {q}")
    print(f"  targets    : {filters}")
    if output_mode in {"sql", "both"}:
        if len(filters) == 1:
            fi = filters[0]
            sql = generate_sql(fi)
            ok, final_sql = validate_and_finalize_sql(
                sql, filter_info=fi, enable_execution_check=enable_execution_check
            )
            print(f"  sql        : {sql}")
            print(f"  valid      : {ok}")
            print(f"  final_sql  : {final_sql}")
        else:
            print("  sql        : (atlandi) coklu target icin SQL uretilmedi.")


def run_demo(
    source: str,
    debug: bool,
    enable_execution_check: bool,
    output_mode: str,
    queries: Optional[List[str]] = None,
) -> None:
    run_queries = queries if queries else DEFAULT_DEMO_QUERIES
    if output_mode != "targets":
        print(f"\nSQL PIPELINE DEMO | source={_source_label(source)}")
        print("-" * 120)
    for q in run_queries:
        run_single_query_demo(
            q, source, debug, enable_execution_check, output_mode
        )
        if output_mode != "targets":
            print("-" * 120)


def run_interactive(
    source: str,
    debug: bool,
    enable_execution_check: bool,
    output_mode: str,
) -> None:
    if output_mode != "targets":
        print(f"\nSQL PIPELINE (etkilesim) | source={_source_label(source)}")
        print("Sorunuzu yazin, Enter ile gonderin. Cikis: exit / quit / q  (veya Ctrl+D)")
        print("-" * 120)
    while True:
        try:
            line = input("Soru> ")
        except EOFError:
            print("\nCikis.")
            break
        q = line.strip()
        if not q:
            continue
        if q.lower() in ("exit", "quit", "q", ":q"):
            print("Cikis.")
            break
        run_single_query_demo(q, source, debug, enable_execution_check, output_mode)
        if output_mode != "targets":
            print("-" * 120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=(
            "Hedef filtre + SQL pipeline CLI. Uc kaynak: retrieval | mock | llm. "
            "Proje kokunden: python -m app.services.hedef_filtre_pipeline [...]"
        ),
    )
    parser.add_argument(
        "--source",
        choices=["retrieval", "mock", "llm"],
        default="retrieval",
        help="Filter uretim yolu (varsayilan: retrieval). "
        "retrieval -> retrieval pipeline'den top-1, "
        "mock -> statik eslesmeler, "
        "llm -> Ollama API",
    )
    parser.add_argument("--mock", action="store_true", help="Kisayol: --source mock")
    parser.add_argument("--debug", action="store_true", help="LLM response detaylari")
    parser.add_argument(
        "--execution",
        action="store_true",
        help="SQLITE_DB_PATH uzerinde execution check calistir",
    )
    parser.add_argument(
        "--output",
        choices=["targets", "sql", "both"],
        default="targets",
        help="Cikti modu: sadece targets, sadece sql veya ikisi",
    )
    parser.add_argument(
        "-q",
        "--query",
        action="append",
        dest="queries",
        metavar="SORU",
        help="Kendi sorunu (tekrarlayarak birden fazla). Verilmezse sabit demo sorgulari calisir.",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Terminalde soru sor-Enter-cevap dongusu (REPL).",
    )
    args = parser.parse_args()
    chosen_source = "mock" if args.mock else args.source
    if args.interactive:
        run_interactive(
            source=chosen_source,
            debug=args.debug,
            enable_execution_check=args.execution,
            output_mode=args.output,
        )
    else:
        run_demo(
            source=chosen_source,
            debug=args.debug,
            enable_execution_check=args.execution,
            output_mode=args.output,
            queries=args.queries,
        )
