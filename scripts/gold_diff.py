"""
Gold set (test_sorulari.json) uzerinde beklenen vs gelen detay karsilastirmasi.

Cikti: her soru icin normalize metin, tablo/kolon beklenen ve top-k sonuclar,
      tablo modu, margin, recall bayraklari.

Ornek:
  python scripts/gold_diff.py --data data/test_sorulari.json --limit 20
  python scripts/gold_diff.py --output-json data/gold_diff_report.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any, Dict, List, Set, Tuple

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed
from app.models import NormalizeRequest

DEFAULT_DATA = os.path.join("data", "test_soruları.json")


def _expected(row: Dict[str, Any]) -> Tuple[Set[str], Set[Tuple[str, str]]]:
    tables: Set[str] = set()
    pairs: Set[Tuple[str, str]] = set()
    for t in row.get("expected_targets", []) or []:
        table = str(t.get("table", "") or "")
        column = str(t.get("column", "") or "")
        if table:
            tables.add(table)
        if table and column:
            pairs.add((table, column))
    return tables, pairs


def _run_one(
    row: Dict[str, Any],
    top_k_tables: int,
    top_k_columns: int,
) -> Dict[str, Any]:
    question = str(row.get("question", ""))
    level = int(row.get("level", 0))
    exp_tables, exp_pairs = _expected(row)

    t0 = time.perf_counter()
    r = normalize_and_embed(NormalizeRequest(query=question))
    dt_ms = (time.perf_counter() - t0) * 1000.0

    got_tables_topk = [t.name for t in r.top_tables[:top_k_tables]]
    got_tables_set = set(got_tables_topk)
    got_top1 = r.top_tables[0].name if r.top_tables else ""
    got_cols = r.top_columns[:top_k_columns]
    got_pairs_set = {(c.table, c.column) for c in got_cols}

    table_hit_topk = bool(exp_tables & got_tables_set)
    table_hit_top1 = got_top1 in exp_tables
    tbl_recall = (
        len(exp_tables & got_tables_set) / len(exp_tables) if exp_tables else 1.0
    )
    col_recall = len(exp_pairs & got_pairs_set) / len(exp_pairs) if exp_pairs else 1.0

    expected_mode = "single-table" if len(exp_tables) <= 1 else "multi-table"
    mode_ok = r.table_mode == expected_mode

    expected_column_mode = "single-column" if len(exp_pairs) <= 1 else "multi-column"
    column_mode_ok = r.column_mode == expected_column_mode

    missing_tables = sorted(exp_tables - got_tables_set)
    missing_pairs = sorted(f"{t}.{c}" for t, c in (exp_pairs - got_pairs_set))

    return {
        "level": level,
        "question": question,
        "normalized": r.normalized_query,
        "latency_ms": round(dt_ms, 2),
        "expected_mode": expected_mode,
        "table_mode": r.table_mode,
        "margin": r.margin,
        "mode_ok": mode_ok,
        "expected_column_mode": expected_column_mode,
        "column_mode": r.column_mode,
        "column_margin": r.column_margin,
        "column_mode_ok": column_mode_ok,
        "table_hit_topk": table_hit_topk,
        "table_hit_top1": table_hit_top1,
        "table_recall_ratio": round(tbl_recall, 4),
        "column_recall_ratio": round(col_recall, 4),
        "expected_tables": sorted(exp_tables),
        "got_tables_topk": got_tables_topk,
        "got_top1_table": got_top1,
        "expected_pairs": sorted(f"{t}.{c}" for t, c in exp_pairs),
        "got_pairs_topk": [f"{c.table}.{c.column}" for c in got_cols],
        "missing_tables_topk": missing_tables,
        "missing_pairs_topk": missing_pairs,
        "top_columns_detail": [
            {"table": c.table, "column": c.column, "type": c.type, "score": c.score}
            for c in got_cols
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Gold set beklenen vs gelen diff")
    parser.add_argument("--data", default=DEFAULT_DATA)
    parser.add_argument("--top-k-tables", type=int, default=3)
    parser.add_argument("--top-k-columns", type=int, default=10)
    parser.add_argument("--limit", type=int, default=0, help="0 = tumu")
    parser.add_argument("--level", type=int, default=0, help="0 = hepsi")
    parser.add_argument("--only-misses", action="store_true", help="Sadece kolon/tablo kacisi")
    parser.add_argument("--output-json", default="", help="Tam rapor JSON")
    args = parser.parse_args()

    if not os.path.exists(args.data):
        print(f"HATA: {args.data} bulunamadi")
        sys.exit(1)

    with open(args.data, "r", encoding="utf-8") as f:
        gold: List[Dict[str, Any]] = json.load(f)

    if args.level:
        gold = [r for r in gold if int(r.get("level", 0)) == args.level]
    if args.limit:
        gold = gold[: args.limit]

    rows: List[Dict[str, Any]] = []
    for item in gold:
        rec = _run_one(item, args.top_k_tables, args.top_k_columns)
        if args.only_misses and rec["table_recall_ratio"] >= 1.0 and rec["column_recall_ratio"] >= 1.0:
            continue
        rows.append(rec)

    n = len(rows)
    if n:
        avg_col = sum(r["column_recall_ratio"] for r in rows) / n
        avg_tbl = sum(r["table_recall_ratio"] for r in rows) / n
        print(f"Satir: {n}  ort. table_recall={avg_tbl:.3f}  ort. column_recall={avg_col:.3f}")
    for r in rows[:50]:
        flag = "OK" if r["column_recall_ratio"] >= 1.0 and r["table_recall_ratio"] >= 1.0 else "MISS"
        print(
            f"\n[{flag}] L{r['level']} | {r['question'][:80]}{'...' if len(r['question']) > 80 else ''}"
        )
        print(f"  norm : {r['normalized']}")
        print(f"  exp T: {r['expected_tables']} | got T: {r['got_tables_topk']} (top1={r['got_top1_table']})")
        print(f"  miss T: {r['missing_tables_topk']}")
        print(f"  exp P: {r['expected_pairs']}")
        print(f"  got P: {r['got_pairs_topk']}")
        print(f"  miss P: {r['missing_pairs_topk']}")
        print(f"  mode : exp={r['expected_mode']} got={r['table_mode']} margin={r['margin']:.4f}")

    if len(rows) > 50:
        print(f"\n... {len(rows) - 50} satir daha (tam liste icin --output-json kullan)")

    if args.output_json:
        os.makedirs(os.path.dirname(args.output_json) or ".", exist_ok=True)
        out = {
            "meta": {
                "data": args.data,
                "n": len(rows),
                "top_k_tables": args.top_k_tables,
                "top_k_columns": args.top_k_columns,
                "only_misses": args.only_misses,
            },
            "rows": rows,
        }
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print(f"\nYazildi: {args.output_json}")


if __name__ == "__main__":
    main()
