"""
Fine-tune dataset uretici.

Oncelik: sema + retrieval cache guncel olsun:
  python scripts/prep_pre_llm.py all

Amac:
- NL -> SQL pair'leri uretmek (edge-case varyantlariyla birlikte)
- Cikti: JSONL (prompt, completion)
- Dataset hedefi: 10K-15K+

Akis:
  query -> llm_filter_generate -> generate_sql -> validate_sql
  Fallback: retrieval top-1 tablo/kolonla basit SELECT
"""

import argparse
import json
import os
import random
import sys
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed
from app.models import NormalizeRequest
from scripts.run_tests import TEST_SETS
from scripts.sql_pipeline import (
    fallback_sql,
    generate_sql,
    llm_filter_generate,
    validate_sql,
)


HOLDOUT_SET = [
    "belediyeye ait vergi kayitlarini tarihine gore getir",
    "araclarin sigorta bitis tarihlerini listele",
    "tapu mahalle ve pafta bilgisini goster",
    "muayenesi yaklasan arac ruhsatlarini bul",
    "bakim maliyeti en yuksek kayitlari getir",
]


def hedef() -> str:
    return "Domain-specific fine-tune icin veri temelini hazirla."


def _apply_ascii_keyboard_typos(text: str) -> str:
    # Q klavye kullanimi/seat degisimi gibi ufak bozulmalar
    rep = {
        "ı": "i",
        "ğ": "g",
        "ş": "s",
        "ç": "c",
        "ö": "o",
        "ü": "u",
        "İ": "i",
        "Ğ": "g",
        "Ş": "s",
        "Ç": "c",
        "Ö": "o",
        "Ü": "u",
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def _apply_common_abbrev(text: str) -> str:
    # Sadece az miktarda bozan, normalization ile toparlanacak sekilde
    replacements = [
        ("tarihi", "trhi"),
        ("tarihi", "tarih"),
        ("gecerlilik", "gecerlilkk"),
        ("gecerliligi", "gecerlilgi"),
        ("vergileri", "vergılerı"),
        ("sigortasi", "sgorta"),
        ("yaklasan", "yaklasan"),
    ]
    for a, b in replacements:
        if a in text and random.random() < 0.7:
            text = text.replace(a, b, 1)
    return text


def generate_edgecase_variants(query: str, n: int, seed: int) -> List[str]:
    random.seed(seed)
    variants = [query]
    if n <= 1:
        return variants[:n]

    for i in range(n - 1):
        v = query
        v = _apply_ascii_keyboard_typos(v)
        if random.random() < 0.8:
            v = _apply_common_abbrev(v)
        # Ufak harf silme/ekleme: en sondaki 'i'yi bazen kaldir
        if len(v) > 6 and v.endswith("i") and random.random() < 0.3:
            v = v[:-1]
        variants.append(v)
    # Dedup koru (siralari stable tut)
    out: List[str] = []
    seen = set()
    for v in variants:
        if v not in seen:
            out.append(v)
            seen.add(v)
    return out[:n]


def load_input_queries(input_set: str) -> Sequence[str]:
    if input_set == "holdout":
        return HOLDOUT_SET
    if input_set == "all":
        return [*TEST_SETS["basic"], *TEST_SETS["user_like"], *TEST_SETS["noisy_20"], *HOLDOUT_SET]
    return TEST_SETS[input_set]


def build_one_sql(
    query: str,
    use_mock: bool = False,
    debug: bool = False,
) -> Optional[Tuple[str, Dict[str, str]]]:
    filter_info = llm_filter_generate(query, use_mock=use_mock, debug=debug)

    # Mock/LLM basarisizliginda bile dataset'in bos kalmamasi icin:
    # retrieval ile en ust tablo/kolonu secip WHERE'i basit sekilde dolduruyoruz.
    if not filter_info:
        resp = normalize_and_embed(NormalizeRequest(query=query))
        if resp.top_columns:
            c = resp.top_columns[0]
            col_type = str(c.type)
            if "text" in col_type:
                operator = "LIKE"
                value = "%"
            elif "int" in col_type or col_type in {"float", "numeric"}:
                operator = ">"
                value = "0"
            else:
                operator = "BETWEEN"
                value = "'2000-01-01' AND '2100-01-01'"
            filter_info = {
                "table": c.table,
                "column": c.column,
                "type": c.type,
                "operator": operator,
                "value": value,
            }

    sql = generate_sql(filter_info)
    if not sql:
        sql = fallback_sql(filter_info)
    if not validate_sql(sql):
        return None
    return sql, filter_info


def write_jsonl(path: str, rows: Iterable[Dict[str, str]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Asama-7 NL2SQL fine-tune dataset uretici")
    parser.add_argument(
        "--input-set",
        default="all",
        choices=["basic", "user_like", "noisy_20", "holdout", "all"],
        help="Dataset icin kullanilacak soru seti",
    )
    parser.add_argument(
        "--variants-per-query",
        type=int,
        default=1,
        help="Her sorgu icin edge-case varyant sayisi (1=tek)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Varyant uretimi icin seed",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="Toplam record limiti (hizli deneme icin)",
    )
    parser.add_argument(
        "--use-mock",
        action="store_true",
        help="Ollama yerine mock filter kullan (hizli ama daha dusuk kalite)",
    )
    parser.add_argument(
        "--output",
        default="data/nl2sql_finetune.jsonl",
        help="JSONL cikti dosya yolu",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="LLM raw response'lari yazdir",
    )
    args = parser.parse_args()

    base_queries = load_input_queries(args.input_set)
    print(
        f"\nASAMA-7 DATASET URETIMI | input_set={args.input_set} | base_queries={len(base_queries)} | "
        f"variants_per_query={args.variants_per_query} | limit={args.limit} | use_mock={args.use_mock}"
    )

    rows: List[Dict[str, str]] = []
    seen_pairs = set()

    for qi, q in enumerate(base_queries):
        variants = generate_edgecase_variants(q, args.variants_per_query, seed=args.seed + qi)
        for v in variants:
            sql_and_filter = build_one_sql(v, use_mock=args.use_mock, debug=args.debug)
            if not sql_and_filter:
                continue
            sql, filter_info = sql_and_filter

            prompt = v
            key = (prompt, sql)
            if key in seen_pairs:
                continue
            seen_pairs.add(key)

            rows.append(
                {
                    "prompt": prompt,
                    "completion": sql,
                }
            )
            if len(rows) >= args.limit:
                break
        if len(rows) >= args.limit:
            break

    print(f"Olusturulan record: {len(rows)}")
    write_jsonl(args.output, rows)
    print(f"Cikti yazildi: {args.output}")


if __name__ == "__main__":
    main()

