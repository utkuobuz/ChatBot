"""
column_questions_10k (veya evaluate.py --output-json) ciktisini inceler.

Kullanim:
  python scripts/analyze_column_eval.py data/column_10k_eval_full.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from typing import Any, Dict, List


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("json_path", help="evaluate.py --output-json ile uretilmis rapor")
    p.add_argument(
        "--sample-questions",
        type=int,
        default=0,
        help="Her kategoriden ornek soru sayisi (0 = gosterme)",
    )
    args = p.parse_args()

    if not os.path.isfile(args.json_path):
        print(f"Dosya yok: {args.json_path}", file=sys.stderr)
        sys.exit(1)

    with open(args.json_path, "r", encoding="utf-8") as f:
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
    if bd:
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

    if args.sample_questions and misses:
        print(f"\n=== ORNEK KACAN SORULAR (ilk {args.sample_questions}) ===")
        for m in misses[: args.sample_questions]:
            print(f"\nL{m.get('level', '?')}: {m.get('question', '')[:200]}")
            print(f"  exp tables: {m.get('expected_tables')}")
            print(f"  got top1:  {m.get('got_top1')}")
            print(f"  tr/cr:     {m.get('table_recall_ratio', 0):.2f} / {m.get('column_recall_ratio', 0):.2f}")


if __name__ == "__main__":
    main()
