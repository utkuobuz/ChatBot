"""
Fine-tune dataset uretici.

Oncelik: sema + retrieval cache guncel olsun:
  python scripts/prep_pre_llm.py all

NL -> SQL (prompt/completion JSONL):
  python scripts/build_finetune_dataset.py --input-set all ...

Hedef filtresi (messages JSONL); varsayilan tek dosya:
  python scripts/build_finetune_dataset.py targets --synthetic-json data/synthetic_questions_10k.json

Istege bagli ayri dosyalar:
  python scripts/build_finetune_dataset.py targets --table-json data/x.json --column-json data/y.json

Akis (sql modu):
  query -> llm_filter_generate -> generate_sql -> validate_sql
  (Uygulama: `app.services.hedef_filtre_pipeline`)
  Fallback: retrieval top-1 tablo/kolonla basit SELECT
"""

import argparse
import json
import os
import random
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed
from app.models import NormalizeRequest
from scripts.run_tests import TEST_SETS
from app.services.hedef_filtre_pipeline import (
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


# --- targets: chat/messages JSONL (eski prepare_finetune_jsonl.py) ---


def _load_json_array(path: Path) -> List[Dict]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} bir JSON array olmali.")
    return data


def _extract_targets_from_sql(sql_query: str) -> List[Dict[str, str]]:
    targets: List[Dict[str, str]] = []
    pattern = re.compile(
        r"([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\s*(=|>=|<=|>|<|LIKE)\s*"
        r"('(?:''|[^'])*'|[0-9]+(?:\.[0-9]+)?|TRUE|FALSE)",
        re.IGNORECASE,
    )
    for match in pattern.finditer(sql_query):
        table, column, operator, value = match.groups()
        cleaned_value = value.strip()
        if cleaned_value.startswith("'") and cleaned_value.endswith("'"):
            cleaned_value = cleaned_value[1:-1].replace("''", "'")
        targets.append(
            {
                "table": table,
                "column": column,
                "operator": operator.upper(),
                "value": cleaned_value,
            }
        )
    return targets


def _clean_target_value(value: str) -> str:
    if not isinstance(value, str):
        value = str(value)
    value = re.sub(r"\([^)]*\)", "", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _clean_targets(targets: List[Dict]) -> List[Dict]:
    cleaned: List[Dict] = []
    for t in targets:
        if not isinstance(t, dict):
            continue
        item = dict(t)
        if "value" in item:
            item["value"] = _clean_target_value(item["value"])
        cleaned.append(item)
    return cleaned


def _row_from_targets(question: str, targets: List[Dict], allow_empty_targets: bool = False) -> Dict:
    if not question or not isinstance(targets, list):
        return {}
    if not targets and not allow_empty_targets:
        return {}

    cleaned_targets = _clean_targets(targets)
    target_text = json.dumps(cleaned_targets, ensure_ascii=False, separators=(",", ":"))
    return {
        "messages": [
            {
                "role": "system",
                "content": "Kullanici sorusundan filtre hedeflerini cikart. Sadece JSON listesi dondur; aciklama yazma.",
            },
            {"role": "user", "content": question},
            {"role": "assistant", "content": target_text},
        ]
    }


def _row_from_column_item(item: Dict, allow_empty_targets: bool = False) -> Dict:
    question = str(item.get("question", "")).strip()
    expected_targets = item.get("expected_targets")
    return _row_from_targets(question, expected_targets, allow_empty_targets=allow_empty_targets)


def _row_from_table_item_with_fallback(
    item: Dict,
    question_to_targets: Dict[str, List[Dict]],
    allow_empty_targets: bool = False,
) -> Dict:
    question = str(item.get("question", "")).strip()
    if not question:
        return {}

    targets = question_to_targets.get(question)
    if targets:
        return _row_from_targets(question, targets, allow_empty_targets=allow_empty_targets)

    sql_query = str(item.get("sql_query", "")).strip()
    if not sql_query:
        return {}
    extracted = _extract_targets_from_sql(sql_query)
    return _row_from_targets(question, extracted, allow_empty_targets=allow_empty_targets)


def _write_targets_jsonl(path: Path, rows: List[Dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main_targets_jsonl(cli_args: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Fine-tune icin hedef (filtre) JSONL - messages formati",
    )
    parser.add_argument(
        "--synthetic-json",
        default="data/synthetic_questions_10k.json",
        help="column_questions + table_questions anahtarli birlestirilmis JSON",
    )
    parser.add_argument(
        "--table-json",
        default="",
        help="Ayri tablo soru dosyasi (--column-json ile birlikte)",
    )
    parser.add_argument(
        "--column-json",
        default="",
        help="Ayri kolon soru dosyasi (--table-json ile birlikte)",
    )
    parser.add_argument("--train-out", default="data/finetune_targets_train.jsonl")
    parser.add_argument("--valid-out", default="data/finetune_targets_valid.jsonl")
    parser.add_argument("--valid-ratio", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--single-out",
        default="",
        help="Verilirse train/valid ayirmadan tek JSONL dosyasi uretir",
    )
    parser.add_argument(
        "--allow-empty-targets",
        action="store_true",
        help="Target cikaramadiginda [] ile satiri koru (tum sorulari saklamak icin)",
    )
    parser.add_argument(
        "--dedup",
        action="store_true",
        help="Ayni question+assistant satirlarini tekillestir",
    )
    args = parser.parse_args(cli_args if cli_args is not None else [])

    if args.table_json and args.column_json:
        table_items = _load_json_array(Path(args.table_json))
        column_items = _load_json_array(Path(args.column_json))
    else:
        syn_path = Path(args.synthetic_json)
        if not syn_path.is_file():
            raise SystemExit(
                f"Birlestirilmis dosya bulunamadi: {syn_path}\n"
                "  Olusturmak icin: python scripts/merge_synthetic_10k.py (legacy iki JSON gerekir)\n"
                "  veya --table-json ve --column-json ile iki ayri dosya verin."
            )
        blob = json.loads(syn_path.read_text(encoding="utf-8"))
        if not isinstance(blob, dict) or "column_questions" not in blob or "table_questions" not in blob:
            raise SystemExit(f"{syn_path} beklenen format: {{'column_questions': [...], 'table_questions': [...]}}")
        column_items = list(blob["column_questions"])
        table_items = list(blob["table_questions"])

    rows: List[Dict] = []
    question_to_targets: Dict[str, List[Dict]] = {}

    for item in column_items:
        row = _row_from_column_item(item, allow_empty_targets=args.allow_empty_targets)
        if row:
            rows.append(row)
            q = str(item.get("question", "")).strip()
            question_to_targets[q] = item.get("expected_targets")

    for item in table_items:
        row = _row_from_table_item_with_fallback(
            item,
            question_to_targets,
            allow_empty_targets=args.allow_empty_targets,
        )
        if row:
            rows.append(row)

    if not rows:
        raise ValueError("Gecerli satir uretilemedi.")

    if args.dedup:
        dedup_rows: List[Dict] = []
        seen = set()
        for row in rows:
            user_msg = row["messages"][1]["content"]
            assistant_msg = row["messages"][2]["content"]
            key = (user_msg, assistant_msg)
            if key in seen:
                continue
            seen.add(key)
            dedup_rows.append(row)
        rows = dedup_rows

    random.Random(args.seed).shuffle(rows)

    if args.single_out:
        _write_targets_jsonl(Path(args.single_out), rows)
        print(f"Toplam: {len(rows)}")
        print(f"Tek cikti: {args.single_out}")
        return

    valid_size = max(1, int(len(rows) * args.valid_ratio))
    valid_rows = rows[:valid_size]
    train_rows = rows[valid_size:]

    _write_targets_jsonl(Path(args.train_out), train_rows)
    _write_targets_jsonl(Path(args.valid_out), valid_rows)

    print(f"Toplam: {len(rows)}")
    print(f"Train: {len(train_rows)} -> {args.train_out}")
    print(f"Valid: {len(valid_rows)} -> {args.valid_out}")


def main_sql_dataset() -> None:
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


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "targets":
        main_targets_jsonl(sys.argv[2:])
        return
    main_sql_dataset()


if __name__ == "__main__":
    main()

