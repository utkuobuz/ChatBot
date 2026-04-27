"""
Gold JSON icindeki expected_targets (table, column) ciftlerini app/schema.json ile
karsilastir. Eksik cift varsa listeler, exit code 1.

Kullanim:
  python scripts/validate_gold_schema.py
  python scripts/validate_gold_schema.py data/column_questions_10k.json data/test_sorulari.json
"""

from __future__ import annotations

import json
import os
import sys
from typing import Dict, List, Set, Tuple

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.services.retrieval import load_schema_dict


def _schema_pairs(schema: Dict) -> Set[Tuple[str, str]]:
    out: Set[Tuple[str, str]] = set()
    for tname, meta in schema.items():
        if not isinstance(meta, dict):
            continue
        for col in meta.get("columns", []) or []:
            if isinstance(col, dict) and col.get("name"):
                out.add((tname, str(col["name"])))
    return out


def validate_paths(paths: List[str]) -> int:
    schema = load_schema_dict()
    valid = _schema_pairs(schema)
    exit_code = 0
    for path in paths:
        if not os.path.isfile(path):
            print(f"Eksik dosya: {path}", file=sys.stderr)
            exit_code = 1
            continue
        with open(path, "r", encoding="utf-8") as f:
            gold = json.load(f)
        bad: Set[Tuple[str, str]] = set()
        for row in gold:
            for tgt in row.get("expected_targets", []) or []:
                t, c = tgt.get("table") or "", tgt.get("column") or ""
                if t and c and (t, c) not in valid:
                    bad.add((t, c))
        print(f"{path}: {len(gold)} soru", end="")
        if not bad:
            print("  OK (tum hedefler semada var)")
        else:
            print(f"  HATA: {len(bad)} benzersiz eksik cift")
            for b in sorted(bad):
                print(f"    {b[0]}.{b[1]}")
            exit_code = 1
    return exit_code


def main() -> None:
    root = os.path.dirname(os.path.dirname(__file__))
    default = [
        os.path.join(root, "data", "column_questions_10k.json"),
        os.path.join(root, "data", "test_soruları.json"),
    ]
    args = [a for a in sys.argv[1:] if a]
    paths = args if args else [p for p in default if os.path.isfile(p)]
    if not paths:
        print("Girdi dosyasi yok.", file=sys.stderr)
        sys.exit(1)
    code = validate_paths(paths)
    sys.exit(code)


if __name__ == "__main__":
    main()
