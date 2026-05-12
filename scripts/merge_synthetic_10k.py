"""Regenerate data/synthetic_questions_10k.json from legacy column + table 10k JSON files."""
from __future__ import annotations

import json
import os
import sys


def main() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    col_p = os.path.join(root, "data", "column_questions_10k.json")
    tab_p = os.path.join(root, "data", "table_questions_10k.json")
    out_p = os.path.join(root, "data", "synthetic_questions_10k.json")
    if not os.path.isfile(col_p) or not os.path.isfile(tab_p):
        print("Girdi yok: column_questions_10k.json ve table_questions_10k.json ikisi de data/ altinda olmali.", file=sys.stderr)
        sys.exit(1)
    with open(col_p, "r", encoding="utf-8") as f:
        col = json.load(f)
    with open(tab_p, "r", encoding="utf-8") as f:
        tab = json.load(f)
    out = {"version": 1, "column_questions": col, "table_questions": tab}
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print("Yazildi:", out_p)


if __name__ == "__main__":
    main()
