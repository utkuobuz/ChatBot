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
import os
import subprocess
import sys


def _root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_validate(extra_paths: list) -> int:
    script = os.path.join(_root(), "scripts", "validate_gold_schema.py")
    cmd = [sys.executable, script] + extra_paths
    return subprocess.call(cmd)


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
            "  python scripts/evaluate.py --data data/column_questions_10k.json --limit 500 --show-misses 0\n"
            "  python scripts/build_finetune_dataset.py --help\n"
            "  python scripts/sql_pipeline.py --source llm  # veya ollama\n"
        )
    sys.exit(code)


if __name__ == "__main__":
    main()
