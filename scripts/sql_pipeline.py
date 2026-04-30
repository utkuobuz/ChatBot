"""
SQL Pipeline:
    structured filter -> SQL uretimi -> dogrulama + fallback

Uc ayri filter uretimi destekler:
    1) retrieval_based_filter_generate(query)  <- en hizli, LLM gerektirmez
    2) mock_llm_filter_generate(query)         <- demo/test
    3) llm_filter_generate(query)              <- Ollama ile gercek LLM

Retrieval-based yol, ara katmanin retrieval'ini (score_tables + score_columns)
kullanip top-1 tablo + kolondan structured filter uretir. Value ve operator
dogrudan sorgudan regex ile cikarilir; LLM latency'si ve maliyet yok.

Akis:
    retrieval_based_filter_generate(q) -> {"table","column","type","operator","value"}
    generate_sql(filter_info)          -> "SELECT ... FROM ... WHERE ...;"
    validate_and_finalize_sql          -> (valid, final_sql)  # fallback dahil
"""

from __future__ import annotations

import argparse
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

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.services.geo_tr import load_il_ilce_tokens, token_variants_for_geo_match
from app.services.normalizasyon import normalize_query
from app.services.retrieval import score_tables
from app.services.sorgu_hatti import run_query_pipeline


# ----------------------------------------------------------------------
# Tip <-> operator eslemesi
# ----------------------------------------------------------------------

TYPE_OPERATOR_MAP: Dict[str, List[str]] = {
    "int": ["=", ">", "<", ">=", "<="],
    "float": ["=", ">", "<", ">=", "<="],
    "text": ["LIKE", "=", "IN"],
    "timestamptz": ["BETWEEN", "=", ">", "<"],
    "date": ["BETWEEN", "=", ">", "<"],
}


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

SCHEMA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "app", "schema.json"
)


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


def _candidate_schema_map(
    query: str,
    schema_map: Dict[str, Dict[str, str]],
    top_k_tables: int = 2,
) -> Dict[str, Dict[str, str]]:
    """LLM prompt buyumesin diye sadece aday tablolari prompt'a koy."""
    normalized = normalize_query(query)
    _, top_table_names, _ = score_tables(
        normalized_query=normalized, top_k_tables=top_k_tables
    )
    allowed = {t: schema_map[t] for t in top_table_names if t in schema_map}
    return allowed or schema_map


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


# ----------------------------------------------------------------------
# Ollama (LLM) entegrasyonu
# ----------------------------------------------------------------------

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_TIMEOUT_SEC = float(os.getenv("OLLAMA_TIMEOUT_SEC", "30"))
OLLAMA_NUM_RETRIES = int(os.getenv("OLLAMA_NUM_RETRIES", "1"))
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "128"))


def _ollama_prompt(query: str, schema_map: Dict[str, Dict[str, str]]) -> str:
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
- Tablo ve kolon secimini SADECE asagidaki schema listesinden yap.
- value alanina SQL tirnak koyma: metin/pattern icin ham string, LIKE icin gerekiyorsa % kullan.
- BETWEEN icin ornek: 2026-01-01 AND 2026-12-31 (tirnaksiz).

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
    return max(1, min(score, 4))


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


def _derive_comparison_operator(query: str) -> Optional[str]:
    """Karsilastirma ipuclarindan ('ustu', 'alti' vb.) operator uretir."""
    q_low = query.lower()
    tokens = set(re.findall(r"\w+", q_low))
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
        number = _extract_number(query)
        if number is not None:
            return number, comparison_op or default_op
        return "", default_op

    # text kolonu ama tirnak yok -> sorgunun son anlam tasiyan kelimelerini
    # cok sakat bir sekilde value yapmak yerine bos birakip LIKE %...% yap.
    return "", default_op


def retrieval_based_filter_generate(query: str) -> Dict[str, str]:
    """
    Retrieval pipeline'ini calistirip top-1 tablo + top-1 kolondan
    structured filter uretir. Value ve operator sorgudan regex ile
    cikarilir.

    Donus: {"table","column","type","operator","value"} veya {}.
    """
    response = run_query_pipeline(query)
    if not response.top_tables or not response.top_columns:
        return {}

    top_table = response.top_tables[0].name
    top_column_candidates = [
        c for c in response.top_columns if c.table == top_table
    ]
    if not top_column_candidates:
        top_column_candidates = response.top_columns
    top_col = top_column_candidates[0]

    value, operator = extract_value_and_operator(query, top_col.type)

    return structured_filter(
        table=top_col.table,
        column=top_col.column,
        column_type=top_col.type,
        value=value,
        operator=operator,
    )


# ----------------------------------------------------------------------
# Mock / LLM tabanli alternatif filter uretimi
# ----------------------------------------------------------------------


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
        for table, cols in schema_map.items():
            for col, ctype in cols.items():
                if keyword in col.lower():
                    return table, col, ctype
        return None

    candidates: List[Dict[str, str]] = []

    def _find_geo_tokens() -> List[str]:
        geo = load_il_ilce_tokens()
        if not geo:
            return []
        found: List[str] = []
        for tok in q.split():
            variants = token_variants_for_geo_match(tok)
            for v in variants:
                if v in geo:
                    found.append(v)
                    break
        # stable dedup
        out_geo: List[str] = []
        seen_geo = set()
        for x in found:
            if x in seen_geo:
                continue
            seen_geo.add(x)
            out_geo.append(x)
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
        geo_value = geo_tokens[0].capitalize()
        has_ilce_col = _find_column_by_keyword("ilce") is not None
        has_il_col = _find_column_by_keyword("il") is not None
        has_ilce_word = re.search(r"\bilce(si|de|den|ye)?\b", q) is not None
        has_il_word = re.search(r"\bil(i|de|den|e)?\b", q) is not None
        # Cankaya ilcesi => Ilce
        if has_ilce_word:
            _append_candidate("ilce", geo_value)
        # Ankara ili => Il
        if has_il_word:
            _append_candidate("il", geo_value)
        # "cankayadaki" gibi lokatif kullanimlarda ilce/il kelimesi gecmeyebilir.
        # Bu durumda ilce kolonu varsa onu tercih et; yoksa il kolonuna dus.
        if not has_ilce_word and not has_il_word:
            if has_ilce_col:
                _append_candidate("ilce", geo_value)
            elif has_il_col:
                _append_candidate("il", geo_value)

    # Plaka ve ruhsat tarihi gibi alanlar icin acik fallback
    m_plaka = re.search(r"\b(\d{2}\s*[a-z]{1,3}\s*\d{2,4})\b", q, flags=re.IGNORECASE)
    if m_plaka and "plaka" in q:
        _append_candidate("plaka", m_plaka.group(1).upper().replace("  ", " ").strip())
    if "ruhsat" in q and "tarih" in q:
        _append_candidate("ruhsat", "tarih")

    merged = _coerce_filters_to_schema(out + candidates, schema_map)
    return merged


def llm_filters_generate(
    query: str, use_mock: bool = False, debug: bool = False
) -> List[Dict[str, str]]:
    schema_map = _load_schema_map()
    normalized_query = normalize_query(query)
    if use_mock:
        one = _coerce_filter_to_schema(mock_llm_filter_generate(normalized_query), schema_map)
        return [one] if one else []

    max_top_k_tables = 6
    min_expected = _estimate_min_filter_count(normalized_query)
    best_so_far: List[Dict[str, str]] = []
    for attempt in range(OLLAMA_NUM_RETRIES + 1):
        allowed_schema_map = _candidate_schema_map(
            normalized_query, schema_map, top_k_tables=min(1 + attempt, max_top_k_tables)
        )
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": _ollama_prompt(normalized_query, allowed_schema_map),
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


def _generate_filters(
    query: str, source: str, debug: bool
) -> List[Dict[str, str]]:
    if source == "retrieval":
        one = retrieval_based_filter_generate(query)
        return [one] if one else []
    if source == "mock":
        return llm_filters_generate(query, use_mock=True, debug=debug)
    return llm_filters_generate(query, use_mock=False, debug=debug)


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
        description="SQL pipeline demo (filter -> sql -> validate)"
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
