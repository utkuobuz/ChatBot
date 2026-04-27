"""
Gold set uzerinde retrieval (tablo + kolon) degerlendirmesi.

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
import sys
import time
from collections import defaultdict
from typing import Dict, List, Set, Tuple

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed
from app.models import NormalizeRequest


DEFAULT_DATA_PATH = os.path.join("data", "test_soruları.json")


def load_gold(path: str) -> List[Dict]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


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


def main() -> None:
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


if __name__ == "__main__":
    main()
