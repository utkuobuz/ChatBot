"""
Gold set uzerinde retrieval (tablo + kolon) degerlendirmesi ve yardimci alt komutlar.

Alt komutlar (ilk arguman):
  python scripts/evaluate.py analyze-json data/eval_report.json
  python scripts/evaluate.py gold-diff [--data ...] [--limit N] [--output-json ...]
  python scripts/evaluate.py custom-questions   # EVAL_SOURCE=retrieval|llm|mock

Varsayilan (alt komut yok): toplu retrieval metrikleri.

Girdi:
    data/test_soruları.json
    Format:
    [
      {
        "level": 1|2|3,
        "question": "...",
        "expected_targets": [
          {"table": "...", "column": "...", "operator": "...", "value": "..."}, ...
        ]
      },
      ...
    ]

Ciktilar:
- Level bazli metrikler:
    - Table recall  : beklenen tablolar top-k_tables icinde mi?
    - Table recall@1: en az bir beklenen tablo top-1 mi?
    - Column recall : (table, column) ikilisi top-k_columns icinde mi?
- Hatali sorular ornegi (--show-misses)
- Opsiyonel: JSON/CSV rapor
"""

import argparse
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Dict, List, Set, Tuple

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed
from app.models import NormalizeRequest


DEFAULT_DATA_PATH = os.path.join("data", "test_soruları.json")


def load_gold(path: str) -> List[Dict]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "column_questions" in data:
        return list(data["column_questions"])
    return list(data)


def extract_expected(row: Dict) -> Tuple[Set[str], Set[Tuple[str, str]]]:
    """Bir sorudan beklenen tablolar ve (tablo, kolon) ikililerini cek."""
    tables: Set[str] = set()
    pairs: Set[Tuple[str, str]] = set()
    for t in row.get("expected_targets", []):
        table = t.get("table", "")
        column = t.get("column", "")
        if table:
            tables.add(table)
        if table and column:
            pairs.add((table, column))
    return tables, pairs


def _gate_mode(top_tables: List, threshold: float) -> str:
    """Evaluator icin post-hoc margin gate (pipeline'daki ile ayni mantik)."""
    if len(top_tables) < 2:
        return "single-table"
    margin = top_tables[0].score - top_tables[1].score
    return "single-table" if margin >= threshold else "multi-table"


def _column_gate_mode(column_margin: float, n_ranked_columns: int, threshold: float) -> str:
    """Kolon margin gate: pipeline'daki decide_column_mode ile ayni post-hoc kural."""
    if n_ranked_columns < 2:
        return "single-column"
    return "single-column" if column_margin >= threshold else "multi-column"


def evaluate(
    gold: List[Dict],
    top_k_tables: int,
    top_k_columns: int,
    show_misses: int,
    sweep_thresholds: List[float] = None,
) -> Dict:
    sweep_thresholds = sweep_thresholds or []

    by_level: Dict[int, Dict[str, List]] = defaultdict(
        lambda: {
            "table_hit_topk": [],
            "table_hit_top1": [],
            "table_recall_ratio": [],
            "column_recall_ratio": [],
            "mode_correct": [],
            "column_mode_correct": [],
            "latency_ms": [],
            "misses": [],
            # threshold -> list[bool]
            "sweep_mode_correct": defaultdict(list),
            "sweep_column_mode_correct": defaultdict(list),
        }
    )

    for row in gold:
        level = int(row.get("level", 0))
        question = row.get("question", "")
        exp_tables, exp_pairs = extract_expected(row)

        t0 = time.perf_counter()
        r = normalize_and_embed(NormalizeRequest(query=question))
        dt_ms = (time.perf_counter() - t0) * 1000.0

        got_tables_topk = {t.name for t in r.top_tables[:top_k_tables]}
        got_top1 = r.top_tables[0].name if r.top_tables else ""
        got_pairs_topk = {(c.table, c.column) for c in r.top_columns[:top_k_columns]}

        table_hit_topk = bool(exp_tables & got_tables_topk)
        table_hit_top1 = got_top1 in exp_tables
        table_recall_ratio = (
            len(exp_tables & got_tables_topk) / len(exp_tables) if exp_tables else 0.0
        )
        column_recall_ratio = (
            len(exp_pairs & got_pairs_topk) / len(exp_pairs) if exp_pairs else 0.0
        )

        expected_mode = "single-table" if len(exp_tables) <= 1 else "multi-table"
        mode_correct = r.table_mode == expected_mode

        expected_column_mode = "single-column" if len(exp_pairs) <= 1 else "multi-column"
        n_ranked = len(r.top_columns)
        column_mode_correct = r.column_mode == expected_column_mode

        bucket = by_level[level]
        bucket["table_hit_topk"].append(table_hit_topk)
        bucket["table_hit_top1"].append(table_hit_top1)
        bucket["table_recall_ratio"].append(table_recall_ratio)
        bucket["column_recall_ratio"].append(column_recall_ratio)
        bucket["mode_correct"].append(mode_correct)
        bucket["column_mode_correct"].append(column_mode_correct)
        bucket["latency_ms"].append(dt_ms)

        for th in sweep_thresholds:
            mode_at_th = _gate_mode(r.top_tables, th)
            bucket["sweep_mode_correct"][th].append(mode_at_th == expected_mode)
            col_at_th = _column_gate_mode(r.column_margin, n_ranked, th)
            bucket["sweep_column_mode_correct"][th].append(col_at_th == expected_column_mode)

        if table_recall_ratio < 1.0 or column_recall_ratio < 1.0:
            miss_table = table_recall_ratio < 1.0
            miss_col = column_recall_ratio < 1.0
            bucket["misses"].append(
                {
                    "level": level,
                    "question": question,
                    "expected_tables": sorted(exp_tables),
                    "got_tables_topk": sorted(got_tables_topk),
                    "got_top1": got_top1,
                    "expected_pairs": sorted([f"{t}.{c}" for t, c in exp_pairs]),
                    "got_pairs_topk": sorted([f"{t}.{c}" for t, c in got_pairs_topk]),
                    "table_recall_ratio": table_recall_ratio,
                    "column_recall_ratio": column_recall_ratio,
                    "miss_table": miss_table,
                    "miss_column": miss_col,
                    "table_mode": r.table_mode,
                    "margin": r.margin,
                    "column_mode": r.column_mode,
                    "column_margin": r.column_margin,
                }
            )

    summary: Dict = {
        "top_k_tables": top_k_tables,
        "top_k_columns": top_k_columns,
        "by_level": {},
        "overall": {},
        "sweep": {},
    }
    overall_buckets = {
        "table_hit_topk": [],
        "table_hit_top1": [],
        "table_recall_ratio": [],
        "column_recall_ratio": [],
        "mode_correct": [],
        "column_mode_correct": [],
        "latency_ms": [],
    }
    overall_sweep: Dict[float, List[bool]] = defaultdict(list)
    overall_sweep_col: Dict[float, List[bool]] = defaultdict(list)

    for level in sorted(by_level.keys()):
        b = by_level[level]
        n = len(b["table_hit_topk"])
        sweep_level = {th: _pct(b["sweep_mode_correct"][th]) for th in sweep_thresholds}
        sweep_col_level = {th: _pct(b["sweep_column_mode_correct"][th]) for th in sweep_thresholds}
        summary["by_level"][level] = {
            "n": n,
            "table_hit@topk": _pct(b["table_hit_topk"]),
            "table_hit@1": _pct(b["table_hit_top1"]),
            "table_recall_ratio": _mean(b["table_recall_ratio"]),
            "column_recall_ratio": _mean(b["column_recall_ratio"]),
            "mode_correct": _pct(b["mode_correct"]),
            "column_mode_correct": _pct(b["column_mode_correct"]),
            "avg_latency_ms": _mean(b["latency_ms"]),
            "misses": b["misses"][:show_misses],
            "misses_total": len(b["misses"]),
            "sweep_mode_correct": sweep_level,
            "sweep_column_mode_correct": sweep_col_level,
        }
        for k in overall_buckets:
            overall_buckets[k].extend(b[k])
        for th in sweep_thresholds:
            overall_sweep[th].extend(b["sweep_mode_correct"][th])
            overall_sweep_col[th].extend(b["sweep_column_mode_correct"][th])

    summary["overall"] = {
        "n": len(overall_buckets["table_hit_topk"]),
        "table_hit@topk": _pct(overall_buckets["table_hit_topk"]),
        "table_hit@1": _pct(overall_buckets["table_hit_top1"]),
        "table_recall_ratio": _mean(overall_buckets["table_recall_ratio"]),
        "column_recall_ratio": _mean(overall_buckets["column_recall_ratio"]),
        "mode_correct": _pct(overall_buckets["mode_correct"]),
        "column_mode_correct": _pct(overall_buckets["column_mode_correct"]),
        "avg_latency_ms": _mean(overall_buckets["latency_ms"]),
    }
    summary["sweep"] = {th: _pct(overall_sweep[th]) for th in sweep_thresholds}
    summary["sweep_column"] = {th: _pct(overall_sweep_col[th]) for th in sweep_thresholds}

    misses_all: List[Dict] = []
    for level in sorted(by_level.keys()):
        misses_all.extend(by_level[level]["misses"])
    summary["misses_full_by_level"] = {
        str(level): list(by_level[level]["misses"]) for level in sorted(by_level.keys())
    }
    summary["misses_total"] = len(misses_all)
    n_tbl = sum(1 for m in misses_all if m.get("miss_table"))
    n_col = sum(1 for m in misses_all if m.get("miss_column"))
    n_both = sum(1 for m in misses_all if m.get("miss_table") and m.get("miss_column"))
    n_tbl_only = sum(
        1 for m in misses_all if m.get("miss_table") and not m.get("miss_column")
    )
    n_col_only = sum(
        1 for m in misses_all if not m.get("miss_table") and m.get("miss_column")
    )
    summary["miss_breakdown"] = {
        "total_recorded": len(misses_all),
        "miss_table_at_least": n_tbl,
        "miss_column_at_least": n_col,
        "miss_both": n_both,
        "table_only_topk": n_tbl_only,
        "column_only_topk": n_col_only,
    }
    return summary


def _pct(xs: List[bool]) -> float:
    if not xs:
        return 0.0
    return 100.0 * sum(1 for x in xs if x) / len(xs)


def _mean(xs: List[float]) -> float:
    if not xs:
        return 0.0
    return sum(xs) / len(xs)


def print_report(summary: Dict, show_misses: int) -> None:
    print("=" * 100)
    print(f"TOP-K tablolar: {summary['top_k_tables']}   TOP-K kolonlar: {summary['top_k_columns']}")
    print("=" * 100)

    header = (
        f"{'Level':<8}{'N':>5}  "
        f"{'Table@1':>9}  {'Table@K':>9}  "
        f"{'TblRecall':>10}  {'ColRecall':>10}  "
        f"{'ModeOK':>8}  {'ColMode':>8}  {'Lat(ms)':>9}"
    )
    print(header)
    print("-" * len(header))
    for level, stats in summary["by_level"].items():
        print(
            f"L{level:<7}{stats['n']:>5}  "
            f"{stats['table_hit@1']:>8.2f}%  {stats['table_hit@topk']:>8.2f}%  "
            f"{stats['table_recall_ratio']*100:>9.2f}%  {stats['column_recall_ratio']*100:>9.2f}%  "
            f"{stats['mode_correct']:>7.2f}%  {stats['column_mode_correct']:>7.2f}%  {stats['avg_latency_ms']:>8.1f}"
        )
    o = summary["overall"]
    print("-" * len(header))
    print(
        f"{'ALL':<8}{o['n']:>5}  "
        f"{o['table_hit@1']:>8.2f}%  {o['table_hit@topk']:>8.2f}%  "
        f"{o['table_recall_ratio']*100:>9.2f}%  {o['column_recall_ratio']*100:>9.2f}%  "
        f"{o['mode_correct']:>7.2f}%  {o['column_mode_correct']:>7.2f}%  {o['avg_latency_ms']:>8.1f}"
    )
    print("=" * 100)

    if summary.get("sweep"):
        print("\nTHRESHOLD SWEEP — tablo ModeOK (%)")
        thresholds = sorted(summary["sweep"].keys())
        print(f"{'Level':<8}" + "".join(f"{f'th={th:.2f}':>10}" for th in thresholds))
        print("-" * (8 + 10 * len(thresholds)))
        for level, stats in summary["by_level"].items():
            row = f"L{level:<7}"
            for th in thresholds:
                row += f"{stats['sweep_mode_correct'][th]:>9.2f}%"
            print(row)
        row = f"{'ALL':<8}"
        for th in thresholds:
            row += f"{summary['sweep'][th]:>9.2f}%"
        print(row)
        print("=" * (8 + 10 * len(thresholds)))

    if summary.get("sweep_column"):
        print("\nTHRESHOLD SWEEP — kolon ColModeOK (%)")
        thresholds = sorted(summary["sweep_column"].keys())
        print(f"{'Level':<8}" + "".join(f"{f'th={th:.2f}':>10}" for th in thresholds))
        print("-" * (8 + 10 * len(thresholds)))
        for level, stats in summary["by_level"].items():
            row = f"L{level:<7}"
            for th in thresholds:
                row += f"{stats['sweep_column_mode_correct'][th]:>9.2f}%"
            print(row)
        row = f"{'ALL':<8}"
        for th in thresholds:
            row += f"{summary['sweep_column'][th]:>9.2f}%"
        print(row)
        print("=" * (8 + 10 * len(thresholds)))

    if show_misses > 0:
        for level, stats in summary["by_level"].items():
            print(f"\n[LEVEL {level}] toplam {stats['misses_total']} kacis (ornek {len(stats['misses'])}):")
            for m in stats["misses"]:
                print(f"  Q    : {m['question']}")
                print(f"  exp  : tables={m['expected_tables']} | pairs={m['expected_pairs']}")
                print(f"  got  : top1={m['got_top1']} | topK={m['got_tables_topk']}")
                print(f"         pairs={m['got_pairs_topk']}")
                print(
                    f"  mode : table={m['table_mode']} (margin={m['margin']:.4f})  "
                    f"col={m['column_mode']} (cmargin={m['column_margin']:.4f})"
                )
                print()



def print_analyze_json_report(json_path: str, sample_questions: int) -> None:
    if not os.path.isfile(json_path):
        print(f"Dosya yok: {json_path}", file=sys.stderr)
        raise SystemExit(1)
    with open(json_path, "r", encoding="utf-8") as f:
        data: Dict[str, Any] = json.load(f)

    o = data.get("overall", {})
    n = o.get("n", 0)
    print("=== GENEL (retrieval) ===")
    print(f"  n={n}")
    if n:
        print(f"  Table@1:        {o.get('table_hit@1', 0):.2f}%")
        print(f"  Table@K:        {o.get('table_hit@topk', 0):.2f}%")
        print(f"  TblRecall (avg): {o.get('table_recall_ratio', 0) * 100:.2f}%")
        print(f"  ColRecall (avg): {o.get('column_recall_ratio', 0) * 100:.2f}%")
        print(f"  ModeOK (tablo):  {o.get('mode_correct', 0):.2f}%")
        print(f"  ColModeOK:       {o.get('column_mode_correct', 0):.2f}%")
        print(f"  Lat (ms):        {o.get('avg_latency_ms', 0):.1f}")

    bd = data.get("miss_breakdown", {})
    if bd and n:
        print("\n=== KACANLAR (top-K tablo/kolon) ===")
        t = bd.get("total_recorded", 0)
        print(f"  Toplam kaçan kayit: {t}  (basari: {(n - t) / n * 100:.2f}%  n={n})")
        print(f"  Tablo top-K eksik:  {bd.get('miss_table_at_least', 0)}")
        print(f"  Kolon top-K eksik:  {bd.get('miss_column_at_least', 0)}")
        print(f"  Ikisi birden:       {bd.get('miss_both', 0)}")
        print(f"  Sadece tablo:       {bd.get('table_only_topk', 0)}")
        print(f"  Sadece kolon:       {bd.get('column_only_topk', 0)}")

    by_level = data.get("by_level", {})
    if by_level:
        print("\n=== SEVIYE BAZINDA ===")
        for lv in sorted(by_level.keys(), key=lambda x: int(x) if str(x).isdigit() else 0):
            s = by_level[lv]
            print(
                f"  L{lv}  n={s.get('n', 0):5}  "
                f"Table@1 {s.get('table_hit@1', 0):6.2f}%  "
                f"ColRecall {s.get('column_recall_ratio', 0) * 100:6.2f}%  "
                f"misses_total {s.get('misses_total', 0)}"
            )

    misses: List[Dict[str, Any]] = []
    mbl = data.get("misses_full_by_level")
    if mbl:
        for _lv, rows in mbl.items():
            misses.extend(rows)

    if misses:
        exp_tables: Counter[str] = Counter()
        exp_pairs_bad: Counter[str] = Counter()
        got_top1: Counter[str] = Counter()
        for m in misses:
            for t in m.get("expected_tables", []):
                exp_tables[str(t)] += 1
            for pair in m.get("expected_pairs", []):
                exp_pairs_bad[str(pair)] += 1
            g = m.get("got_top1")
            if g:
                got_top1[str(g)] += 1

        print("\n=== KACANLARDA EN SIK BEKLENEN TABLO (gold) ===")
        for name, c in exp_tables.most_common(12):
            print(f"  {c:5}  {name}")

        print("\n=== KACANLARDA EN SIK BEKLENEN (tablo.kolon) ===")
        for name, c in exp_pairs_bad.most_common(15):
            print(f"  {c:5}  {name}")

        print("\n=== KACANLARDA TOP-1 CIKAN TABLO (yanlis aday) ===")
        for name, c in got_top1.most_common(12):
            print(f"  {c:5}  {name}")

    if sample_questions and misses:
        print(f"\n=== ORNEK KACAN SORULAR (ilk {sample_questions}) ===")
        for m in misses[:sample_questions]:
            print(f"\nL{m.get('level', '?')}: {m.get('question', '')[:200]}")
            print(f"  exp tables: {m.get('expected_tables')}")
            print(f"  got top1:  {m.get('got_top1')}")
            print(f"  tr/cr:     {m.get('table_recall_ratio', 0):.2f} / {m.get('column_recall_ratio', 0):.2f}")


def gold_diff_row_detail(
    row: Dict[str, Any],
    top_k_tables: int,
    top_k_columns: int,
) -> Dict[str, Any]:
    question = str(row.get("question", ""))
    level = int(row.get("level", 0))
    exp_tables, exp_pairs = extract_expected(row)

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


def main_analyze_json(cli_args: List[str]) -> None:
    p = argparse.ArgumentParser(prog="evaluate.py analyze-json", description="evaluate --output-json rapor ozeti")
    p.add_argument("json_path", help="Ornek: data/eval_report.json")
    p.add_argument("--sample-questions", type=int, default=0)
    args = p.parse_args(cli_args)
    print_analyze_json_report(args.json_path, args.sample_questions)


def main_gold_diff(cli_args: List[str]) -> None:
    p = argparse.ArgumentParser(prog="evaluate.py gold-diff", description="Gold set beklenen vs gelen diff")
    p.add_argument("--data", default=DEFAULT_DATA_PATH)
    p.add_argument("--top-k-tables", type=int, default=3)
    p.add_argument("--top-k-columns", type=int, default=10)
    p.add_argument("--limit", type=int, default=0, help="0 = tumu")
    p.add_argument("--level", type=int, default=0, help="0 = hepsi")
    p.add_argument("--only-misses", action="store_true", help="Sadece kolon/tablo kacisi")
    p.add_argument("--output-json", default="", help="Tam rapor JSON")
    args = p.parse_args(cli_args)

    if not os.path.exists(args.data):
        print(f"HATA: {args.data} bulunamadi")
        sys.exit(1)

    gold = load_gold(args.data)

    if args.level:
        gold = [r for r in gold if int(r.get("level", 0)) == args.level]
    if args.limit:
        gold = gold[: args.limit]

    rows: List[Dict[str, Any]] = []
    for item in gold:
        rec = gold_diff_row_detail(item, args.top_k_tables, args.top_k_columns)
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

# --- ozel soru listesi (eski evaluate_custom_questions.py) ---
CUSTOM_EVAL_QUESTIONS = [
    "tapu türü mesken olanları getir",
    "tokat niksarda bulunan varlıklarım neler",
    "erbadaki taşınmazlarımı listele",
    "göztepede bulunan varlıklarımı getir",
    "sancak mahaleesindeki taşınmazlarımı listele",
    "ankarada bulunan abc mevkisindeki varlıklarım neler",
    "10 ada da bulunan taşınmazım hangisi",
    "20 parselde bulunan varlığımı listele",
    "b blokta bulunan taşınmazlarım neler",
    "balkon sayısı 2 den fazla olan varlıklarım",
    "5. katta bulunan varlıklarımı listele",
    "kullanım amacı konut olan taşınmazlarımı listele",
    "ana taşınmaz yüz ölçümü 100mettre kareden fazla olan varlıklarımı getir",
    "brüt metrekaresi 50 metrekareden fazla olan varlıklarımın listesi",
    "net metre karesi 70 metre kare ve daha fazla olan taşınmazlarımı listele",
    "1 den fazla wcsi olan yapılarımı listele",
    "katta bulunan yapılarımı listele",
    "Kattaki konumu ön cephe olan varlıklarımı listele",
    "kullanım türü işyeri olan varlıklarımı listele",
    "cephe sayısı 1 den fazla olan yapılarımı listele",
    "güney cephe olan dairelerimi getir",
    "oda sayısı 2 den fazla olan dairelerimi listele",
    "1 den fazla mutfağı olan dairelerimi listele",
    "kileri olan dairelerimi listele",
    "balkon sayısı 1 den fazla olan dairelerimi listele",
    "yapı kalitesi orta olan varlıklarımı listele",
    "toplam kat sayısı 5 den fazla olan varlıklarımı listele",
    "17 daireden fazla olan varlıklarımı listele",
    "varlık tipi demirbaş olan varlıklarımı listele",
    "durumu aktif varlıklarımı listele",
    "Vergisi bu ay içinde bitecek olan varlıklarımı listele",
    "Vergisi önümüzdeki ay bitecek olan varlıklarımı listele",
    "vergi tipi mtv olan varlıklarımı listele",
    "sonraki vergi tarihi geçmiş olan varlıklarımı listele",
    "bir yıl içinde vergisi ödenmiş varlıklarımı listele",
    "vergi tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir",
    "vergi tutarı 500 dolardan fazla olanları getir",
    "vergi tutarı 1500 eurodan az olan varlıklarımı getir",
    "sözleşme tipi kira olan varlıklarımı listele",
    "sözleşme tipi inşaat sözleşmesi olan varlıklarımı getir",
    "kontrat başlangıç tarihi 1 ay önce olanları getir",
    "abc isimli varlığımın sözleşmesi ne zaman imzalandı",
    "sözleşme bitiş günü bu ay dolacak varlıklarım neler",
    "süresi dolmuş sözleşmelerimi listele",
    "cba kurumuyla olan anlaşmalarımı listele",
    "sözleşme tutarı 1000 tl ve 5000 tl arasında olan sözleşmelerimi getir",
    "sözleşme tutarı 500 dolardan fazla olanları getir",
    "ssözleşme tutarı 1500 eurodan az olan varlıklarımı getir",
    "Sigortası bu ay içinde bitecek olan varlıklarımı listele",
    "Sigortası önümüzdeki ay bitecek olan varlıklarımı listele",
    "sigorta tipi yangın olan varlıklarımı listele",
    "sonraki sigorta tarihi geçmiş olan varlıklarımı listele",
    "bir yıl içinde sigortası yapılmış varlıklarımı listele",
    "sigorta firması APC olan varlıklarımı listele",
    "sigorta tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir",
    "sigorta tutarı 500 dolardan fazla olanları getir",
    "sigorta tutarı 1500 eurodan az olan varlıklarımı getir",
    "Bakımları bu ay içinde bitecek olan varlıklarımı listele",
    "Bakımları önümüzdeki ay bitecek olan varlıklarımı listele",
    "bakım tipi yıllık bakım olan bakımlarımı listele",
    "sonraki bakım tarihi geçmiş olan varlıklarımı listele",
    "bir yıl içinde bakım yapılmış varlıklarımı listele",
    "bakım firması beko olan varlıklarımı listele",
    "bakım tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir",
    "bakım tutarı 500 dolardan fazla olanları getir",
    "bakım tutarı 1500 eurodan az olan varlıklarımı getir",
    "değerlemesi 1000 tl yi aşan rapor tutarlarımı listele",
    "değerlemesi 9000 Euro altında olanları listele",
    "değerlesi 3000 dolar ve 5000 dolar arası olanları getir",
    "rapor tarihi 2017 den önce olmuş değerlemeleri listele",
    "rapor tarihi 2006 dan sonra olmuş değerlemeleri listele",
    "satılabilirlik türü satışı zor olan raporlarımı listele",
    "satılabilirlik türü satılabilir olan raporlarımı listele",
    "beyan dönemi 20025-2026 olan beyannamemi getir",
    "garanti tutarı 1000 ve 5000 arasında olan bakımlarımı getir",
    "garanti tutarı 500 dolardan fazla olanları getir",
    "garanti tutarı 1500 eurodan az olan varlıklarımı getir",
    "garanti tipi genişletilmiş garanti olanları getir",
    "garantileri bu ay içinde bitecek olan varlıklarımı listele",
    "garantileri önümüzdeki ay bitecek olan varlıklarımı listele",
    "garatinti tipi yıllık bakım olan bakımlarımı listele",
    "garanti süresi bitmiş olan varlıklarımı listele",
    "bir yıl içinde garanti yapılmış varlıklarımı listele",
    "garanti firması samsung olan varlıklarımı listele",
    "garantisi bitmiş varlıklarımı listele",
    "garantisi önümüzdeki ay bitecek varlıklarımı listele",
    "garantisi geçmiş ay bitmiş olan varlıklarımı listele",
    "gider tutarı 1000 ve 5000 arasında olan giderlerimi getir",
    "gider tutarı 500 dolardan fazla olanları getir",
    "gider tutarı 1500 eurodan az olan varlıklarımı getir",
    "gider tipi resmi kurum olanları getir",
    "yapı nizamı bitişik olan imarlarımı getir",
    "toplam alanı 120 metrekare olan imarımı getir",
    "toplam alanı 1000 dönümden fazla olan imarlı arsamı getir",
    "toplam alanı 1000 dönümden az olan imarlarımı getir",
    "bina derinliği 10 metreden fazla olan yerlerimi getir",
    "mülkiyetimin terkin günü nedir",
    "mülkiyetimin son terkin günü nedir",
    "mülkiyetimin sonlanma sebebi nedir",
    "mülkiyeti Büşra olan varlıkları getir",
    "hisse tipi müşterek olanları getir",
    "Terkin sebebi miras olanları getir",
    "06dt0724 plakalı aracımın sasi numarasını getir",
    "06dt0724 plakalı aracımın tescil tarihini getir",
    "muayene geçerlilik tarihi geçmiş olan araçlarımı getir",
    "model yılı 2000 üstü olan araçlarımı getir",
    "markası ford olan araçlarımı listele",
    "34abc456 plakalı aracımın giderlerini ve bakımlarını getir",
    "ankaradaki 3 balkondan fazla olan taşınmazlarımı listele",
    "yozgatta 10 ada 20 parsel olan arsamı getir",
    "bakımı ve garantisi gelecek ay bitecek olan varlıklarımı getir",
]


def _has_target(targets: List[Dict], table: str, column: str) -> bool:
    for t in targets:
        if t.get("table") == table and t.get("column") == column:
            return True
    return False


def evaluate_status(query: str, targets: List[Dict]) -> Tuple[str, str]:
    if not targets:
        return "HATALI", "Target bos."

    q = query.lower()
    notes = []

    # "nedir/ne zaman/getir" gibi alan-istek sorularinda bazi kolonlarda bos value
    # kabul edilebilir (ornegin plaka + tescil tarihi getir).
    is_field_request = any(x in q for x in ("nedir", "ne zaman", "getir"))
    allowed_empty_value_cols = {
        ("Ruhsatlar", "TescilTarihi"),
        ("Ruhsatlar", "SasiNo"),
        ("Mulkiyetler", "TerkinTarihi"),
        ("Mulkiyetler", "TerkinSebebi"),
    }

    # 1) Genel kalite kontrolleri (operator/type/value tutarliligi)
    for t in targets:
        table = str(t.get("table", ""))
        column = str(t.get("column", ""))
        typ = str(t.get("type", "")).lower()
        op = str(t.get("operator", "")).upper()
        val = str(t.get("value", "")).strip()

        if not val:
            if (table, column) in allowed_empty_value_cols and is_field_request:
                continue
            # LIKE /=/IN + bos value genelde anlamsiz filtre.
            if op in {"LIKE", "=", "IN"}:
                notes.append(f"{table}.{column} icin {op} operatoru bos value ile gelmis.")
            # sayisal tipte bos value da anlamsiz.
            if typ in {"int", "float", "numeric", "double precision"}:
                notes.append(f"{table}.{column} sayisal tipte ama value bos.")

        if op == "LIKE" and typ in {"int", "float", "numeric", "double precision"}:
            notes.append(f"{table}.{column} sayisal tipte LIKE operatoru kullanilmis.")

    # 2) Sayisal karsilastirma niyeti varsa en az bir gecerli sayisal target olmali
    has_number = re.search(r"\d", q) is not None
    # Not: "10 ada", "06dt0724 plaka" gibi sayi gecen ama karsilastirma olmayan
    # ifadeleri yanlis alarm yapmamak icin daha dar tetikleyelim.
    cmp_patterns = [
        r"\bden fazla\b",
        r"\bden az\b",
        r"\bustu\b",
        r"\büstü\b",
        r"\bustunde\b",
        r"\baltinda\b",
        r"\barasi\b",
        r"\barası\b",
        r"\bfazla\b",
        r"\baz\b",
        r"\balt\b",
    ]
    has_cmp_words = any(re.search(p, q) for p in cmp_patterns)
    if has_number and has_cmp_words:
        numeric_ok = False
        for t in targets:
            typ = str(t.get("type", "")).lower()
            op = str(t.get("operator", "")).upper()
            val = str(t.get("value", "")).strip()
            if typ in {"int", "float", "numeric", "double precision"} and val:
                if op in {">", "<", ">=", "<=", "BETWEEN", "="}:
                    numeric_ok = True
                    break
        if not numeric_ok:
            notes.append("Sayisal karsilastirma niyeti var ama gecerli sayisal target yok.")

    if ("bakim" in q or "bakım" in q) and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Bakimlar", "SonrakiBakimTarihi"):
            notes.append("Bakimlar.SonrakiBakimTarihi beklenirdi.")
    if ("sigorta" in q) and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Sigortalar", "BitisTarihi"):
            notes.append("Sigortalar.BitisTarihi beklenirdi.")
    if ("vergi" in q) and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Vergiler", "SonrakiVergiTarihi"):
            notes.append("Vergiler.SonrakiVergiTarihi beklenirdi.")
    if "garanti" in q and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Garantiler", "BitisTarihi"):
            notes.append("Garantiler.BitisTarihi beklenirdi.")

    if "tescil tarih" in q and not _has_target(targets, "Ruhsatlar", "TescilTarihi"):
        notes.append("Ruhsatlar.TescilTarihi beklenirdi.")
    if "sasi" in q and not _has_target(targets, "Ruhsatlar", "SasiNo"):
        notes.append("Ruhsatlar.SasiNo beklenirdi.")
    if "balkon say" in q and not _has_target(targets, "Yapilar", "BalkonSayisi"):
        notes.append("Yapilar.BalkonSayisi beklenirdi.")
    if re.search(r"\bparsel\b", q) and not _has_target(targets, "Tasinmazlar", "Parsel"):
        notes.append("Tasinmazlar.Parsel beklenirdi.")
    if re.search(r"\bada\b", q) and not _has_target(targets, "Tasinmazlar", "Ada"):
        notes.append("Tasinmazlar.Ada beklenirdi.")
    if re.search(r"\bplaka(l[ıi])?\b", q) and not _has_target(targets, "Ruhsatlar", "Plaka"):
        notes.append("Ruhsatlar.Plaka beklenirdi.")

    if notes:
        # Tekrarlayan notlari sadeleştir
        uniq = []
        seen = set()
        for n in notes:
            if n not in seen:
                uniq.append(n)
                seen.add(n)
        return "HATALI", " ".join(uniq)

    return "DOGRU", "Heuristic kontrolu gecti."


def run_custom_questions_main() -> None:
    from app.services.hedef_filtre_pipeline import _generate_filters

    source = os.getenv("EVAL_SOURCE", "retrieval").strip().lower()
    if source not in {"retrieval", "llm", "mock"}:
        source = "retrieval"

    os.environ.setdefault("OLLAMA_NUM_RETRIES", "0")
    os.environ.setdefault("OLLAMA_TIMEOUT_SEC", "8")

    results = []
    for idx, q in enumerate(CUSTOM_EVAL_QUESTIONS, start=1):
        try:
            targets = _generate_filters(q, source=source, debug=False)
            status, note = evaluate_status(q, targets)
        except Exception as e:
            targets = []
            status = "HATALI"
            note = f"Exception: {e}"
        results.append(
            {
                "idx": idx,
                "question": q,
                "status": status,
                "note": note,
                "targets": targets,
            }
        )

    ok_count = sum(1 for r in results if r["status"] == "DOGRU")
    bad_count = len(results) - ok_count

    lines = []
    lines.append(f"# Ozel Soru Test Raporu ({source.upper()})")
    lines.append("")
    lines.append(f"- Tarih: {datetime.now().isoformat(timespec='seconds')}")
    lines.append(f"- Toplam soru: {len(results)}")
    lines.append(f"- DOGRU: {ok_count}")
    lines.append(f"- HATALI: {bad_count}")
    lines.append("")
    lines.append("## Sonuclar")
    lines.append("")

    for r in results:
        lines.append(f"### {r['idx']}. {r['question']}")
        lines.append(f"- Durum: **{r['status']}**")
        lines.append(f"- Not: {r['note']}")
        lines.append("- Targets:")
        lines.append("```json")
        lines.append(json.dumps(r["targets"], ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append("")

    out_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "reports")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"custom_questions_{source}_report.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(json.dumps({"report_path": out_path, "total": len(results), "ok": ok_count, "bad": bad_count}, ensure_ascii=False))


def _main_retrieval_eval() -> None:
    parser = argparse.ArgumentParser(description="Gold set retrieval degerlendiricisi")
    parser.add_argument("--data", default=DEFAULT_DATA_PATH)
    parser.add_argument("--top-k-tables", type=int, default=3)
    parser.add_argument("--top-k-columns", type=int, default=10)
    parser.add_argument("--limit", type=int, default=0, help="0 = tum set")
    parser.add_argument("--level", type=int, default=0, help="0 = hepsi, 1|2|3 = filtre")
    parser.add_argument("--show-misses", type=int, default=5, help="Level basina gosterilecek kacis sayisi")
    parser.add_argument("--output-json", default="", help="Rapor JSON cikti yolu (opsiyonel)")
    parser.add_argument(
        "--sweep",
        default="0.10,0.20,0.30,0.40,0.50,0.65,0.80",
        help="Virgulle ayrilmis threshold listesi; mode karari bunlar icin yeniden hesaplanir",
    )
    args = parser.parse_args()

    sweep_thresholds: List[float] = []
    if args.sweep:
        for s in args.sweep.split(","):
            s = s.strip()
            if s:
                try:
                    sweep_thresholds.append(float(s))
                except ValueError:
                    pass

    if not os.path.exists(args.data):
        print(f"HATA: gold set bulunamadi: {args.data}")
        sys.exit(1)

    gold = load_gold(args.data)
    if args.level:
        gold = [r for r in gold if int(r.get("level", 0)) == args.level]
    if args.limit:
        gold = gold[: args.limit]

    print(f"Gold set: {len(gold)} soru yuklendi")
    t0 = time.perf_counter()
    summary = evaluate(
        gold=gold,
        top_k_tables=args.top_k_tables,
        top_k_columns=args.top_k_columns,
        show_misses=args.show_misses,
        sweep_thresholds=sweep_thresholds,
    )
    total_s = time.perf_counter() - t0
    print(f"Toplam sure: {total_s:.1f} s\n")

    print_report(summary, args.show_misses)

    if args.output_json:
        os.makedirs(os.path.dirname(args.output_json) or ".", exist_ok=True)
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"\nRapor yazildi: {args.output_json}")


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "analyze-json":
        main_analyze_json(sys.argv[2:])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "gold-diff":
        main_gold_diff(sys.argv[2:])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "custom-questions":
        run_custom_questions_main()
        return
    _main_retrieval_eval()


if __name__ == "__main__":
    main()
