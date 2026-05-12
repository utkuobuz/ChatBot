"""
Fine-tune ve LLM SQL katmanina gecmeden once retrieval tarafini hazirlar.

  python scripts/prep_pre_llm.py validate   # gold -> schema tutarliligi
  python scripts/prep_pre_llm.py warm     # schema index + embedding cache yenile
  python scripts/prep_pre_llm.py all        # validate + warm (varsayilan)

LLM / fine-tune icin tipik sira:
  1) Bu script (all)
  2) python scripts/build_finetune_dataset.py ...  veya kendi JSONL uretiminiz
  3) Fine-tune / Ollama / API — app anahtarlarini .env ile verin
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Dict, List, Set, Tuple


def _root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _schema_pairs(schema: Dict) -> Set[Tuple[str, str]]:
    out: Set[Tuple[str, str]] = set()
    for tname, meta in schema.items():
        if not isinstance(meta, dict):
            continue
        for col in meta.get("columns", []) or []:
            if isinstance(col, dict) and col.get("name"):
                out.add((tname, str(col["name"])))
    return out


def validate_gold_paths(paths: List[str]) -> int:
    """Gold JSON expected_targets (table, column) ciftlerini schema ile karsilastir."""
    sys.path.insert(0, _root())
    from app.services.retrieval import load_schema_dict

    schema = load_schema_dict()
    valid = _schema_pairs(schema)
    exit_code = 0
    for path in paths:
        if not os.path.isfile(path):
            print(f"Eksik dosya: {path}", file=sys.stderr)
            exit_code = 1
            continue
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict) and "column_questions" in raw:
            gold = list(raw["column_questions"])
            label = f"{path} (column_questions)"
        else:
            gold = list(raw)
            label = path
        bad: Set[Tuple[str, str]] = set()
        for row in gold:
            for tgt in row.get("expected_targets", []) or []:
                t, c = tgt.get("table") or "", tgt.get("column") or ""
                if t and c and (t, c) not in valid:
                    bad.add((t, c))
        print(f"{label}: {len(gold)} soru", end="")
        if not bad:
            print("  OK (tum hedefler semada var)")
        else:
            print(f"  HATA: {len(bad)} benzersiz eksik cift")
            for b in sorted(bad):
                print(f"    {b[0]}.{b[1]}")
            exit_code = 1
    return exit_code


def run_validate(extra_paths: list[str]) -> int:
    root = _root()
    default = [
        os.path.join(root, "data", "synthetic_questions_10k.json"),
        os.path.join(root, "data", "test_soruları.json"),
    ]
    paths = list(extra_paths) if extra_paths else [p for p in default if os.path.isfile(p)]
    if not paths:
        print("Girdi dosyasi yok.", file=sys.stderr)
        return 1
    return validate_gold_paths(paths)


def run_warm() -> None:
    sys.path.insert(0, _root())
    from app.services.retrieval import get_schema_item_counts, warm_schema_index

    warm_schema_index(force_rebuild=True)
    n_tbl, n_col = get_schema_item_counts()
    print(f"Schema index hazir: {n_tbl} tablo, {n_col} kolon.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "command",
        nargs="?",
        default="all",
        choices=["validate", "warm", "all"],
        help="validate | warm | hepsi (varsayilan: all)",
    )
    p.add_argument(
        "paths",
        nargs="*",
        help="validate icin ek gold JSON yollari (bos: varsayilan setler)",
    )
    args = p.parse_args()

    code = 0
    if args.command in ("validate", "all"):
        code = run_validate(args.paths)
        if code != 0 and args.command == "all":
            sys.exit(code)
    if args.command in ("warm", "all") and code == 0:
        run_warm()

    if args.command == "all" and code == 0:
        print(
            "\nSonraki adim ornekleri:\n"
            "  python scripts/evaluate.py --data data/synthetic_questions_10k.json --limit 500 --show-misses 0\n"
            "  python scripts/build_finetune_dataset.py --help\n"
            "  python -m app.services.hedef_filtre_pipeline --source llm  # veya ollama\n"
        )
    sys.exit(code)


if __name__ == "__main__":
    main()
