"""
SQL Pipeline:
    structured filter (LLM/mock) -> SQL uretimi -> dogrulama + fallback

Eski aşama_5 + aşama_6 + aşama_8 dosyalari bu tek dosyada birlesti.

Akis:
    llm_filter_generate(query) -> {"table","column","type","operator","value"}
    generate_sql(filter_info)  -> "SELECT ... FROM ... WHERE ...;"
    validate_and_finalize_sql  -> (valid, final_sql)   # fallback dahil
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sqlite3
import sys
from difflib import get_close_matches
from functools import lru_cache
from typing import Dict, List, Optional, Tuple
from urllib import error, request

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.services.normalizasyon import normalize_query
from app.services.retrieval import score_tables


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


def uygun_operatorler(column_type: str) -> List[str]:
    return TYPE_OPERATOR_MAP.get(column_type, ["="])


def varsayilan_operator(column_type: str) -> str:
    operators = uygun_operatorler(column_type)
    if column_type == "text":
        return "LIKE"
    if column_type in {"timestamptz", "date"}:
        return "BETWEEN"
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
    operator = result.get("operator", varsayilan_operator(true_type))
    if operator not in uygun_operatorler(true_type):
        operator = varsayilan_operator(true_type)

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
    return f"""Sen bir NL2SQL ara katmaninda structured filter ureten asistansin.
Sadece gecerli JSON dondur. Aciklama ekleme.

JSON semasi:
{{
  "table": "string",
  "column": "string",
  "type": "text|float|int|timestamptz|date",
  "operator": "string",
  "value": "string"
}}

Kurallar:
- Sadece tek filter uret.
- type ile uyumlu operator sec.
- text icin tercihen LIKE kullan.
- tarih icin tercihen BETWEEN kullan.
- Tablo ve kolon secimini SADECE asagidaki schema listesinden yap.

Schema:
{_schema_for_prompt(schema_map)}

Sorgu: {query}
"""


def _try_parse_json_object(text: str) -> Optional[dict]:
    if not text:
        return None
    cleaned = text.strip().replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return None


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


def llm_filter_generate(
    query: str, use_mock: bool = False, debug: bool = False
) -> Dict[str, str]:
    schema_map = _load_schema_map()
    if use_mock:
        return _coerce_filter_to_schema(mock_llm_filter_generate(query), schema_map)

    max_top_k_tables = 4
    for attempt in range(OLLAMA_NUM_RETRIES + 1):
        allowed_schema_map = _candidate_schema_map(
            query, schema_map, top_k_tables=min(1 + attempt, max_top_k_tables)
        )
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": _ollama_prompt(query, allowed_schema_map),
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
        result = _try_parse_json_object(raw_response)
        if debug and result is None:
            print(f"[DEBUG] raw_response={raw_response[:600]!r}")
            print(f"[DEBUG] allowed_tables={list(allowed_schema_map.keys())}")
        if not isinstance(result, dict):
            continue

        cleaned = {
            "table": str(result.get("table", "")),
            "column": str(result.get("column", "")),
            "type": str(result.get("type", "")),
            "operator": str(result.get("operator", "")),
            "value": str(result.get("value", "")),
        }
        coerced = _coerce_filter_to_schema(
            cleaned, schema_map, allowed_schema_map=allowed_schema_map
        )
        if debug:
            print(f"[DEBUG] parsed={cleaned}")
            print(f"[DEBUG] coerced={coerced}")
        return coerced

    return {}


# ----------------------------------------------------------------------
# SQL uretimi
# ----------------------------------------------------------------------

def generate_sql(filter_info: Dict[str, str]) -> str:
    if not filter_info:
        return ""
    table = filter_info["table"]
    column = filter_info["column"]
    operator = filter_info["operator"]
    value = filter_info["value"]

    if operator == "LIKE":
        pattern = value if "%" in value else f"%{value}%"
        return f"SELECT * FROM {table} WHERE {column} LIKE '{pattern}';"
    if operator == "BETWEEN":
        return f"SELECT * FROM {table} WHERE {column} BETWEEN {value};"
    return f"SELECT * FROM {table} WHERE {column} {operator} {value};"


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
    "belediye vergilerini getir",
    "10000 tl ustu bakimlari getir",
    "2026 icinde muayene tarihi dolacak ruhsatlar",
]


def run_demo(use_mock: bool, debug: bool, enable_execution_check: bool) -> None:
    print(f"\nSQL PIPELINE DEMO | mock={use_mock}")
    print("-" * 120)
    for q in DEFAULT_DEMO_QUERIES:
        fi = llm_filter_generate(q, use_mock=use_mock, debug=debug)
        sql = generate_sql(fi)
        ok, final_sql = validate_and_finalize_sql(
            sql, filter_info=fi, enable_execution_check=enable_execution_check
        )
        print(f"- query      : {q}")
        print(f"  filter     : {fi}")
        print(f"  sql        : {sql}")
        print(f"  valid      : {ok}")
        print(f"  final_sql  : {final_sql}")
        print("-" * 120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SQL pipeline demo (filter + sql + validate)")
    parser.add_argument("--mock", action="store_true", help="Ollama yerine mock filter")
    parser.add_argument("--debug", action="store_true", help="LLM response detaylari")
    parser.add_argument(
        "--execution",
        action="store_true",
        help="SQLITE_DB_PATH uzerinde execution check calistir",
    )
    args = parser.parse_args()
    run_demo(
        use_mock=args.mock,
        debug=args.debug,
        enable_execution_check=args.execution,
    )
