import argparse
import json
import random
import re
from pathlib import Path
from typing import Dict, List, Optional


def load_json_array(path: Path) -> List[Dict]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} bir JSON array olmali.")
    return data


def extract_targets_from_sql(sql_query: str) -> List[Dict[str, str]]:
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


def clean_target_value(value: str) -> str:
    if not isinstance(value, str):
        value = str(value)
    # Ornek: "Trampa (Takas)" -> "Trampa"
    value = re.sub(r"\([^)]*\)", "", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def clean_targets(targets: List[Dict]) -> List[Dict]:
    cleaned: List[Dict] = []
    for t in targets:
        if not isinstance(t, dict):
            continue
        item = dict(t)
        if "value" in item:
            item["value"] = clean_target_value(item["value"])
        cleaned.append(item)
    return cleaned


def row_from_targets(question: str, targets: List[Dict], allow_empty_targets: bool = False) -> Dict[str, str]:
    if not question or not isinstance(targets, list):
        return {}
    if not targets and not allow_empty_targets:
        return {}

    cleaned_targets = clean_targets(targets)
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


def row_from_column_item(item: Dict, allow_empty_targets: bool = False) -> Dict[str, str]:
    question = str(item.get("question", "")).strip()
    expected_targets = item.get("expected_targets")
    return row_from_targets(question, expected_targets, allow_empty_targets=allow_empty_targets)


def row_from_table_item_with_fallback(
    item: Dict,
    question_to_targets: Dict[str, List[Dict]],
    allow_empty_targets: bool = False,
) -> Dict[str, str]:
    question = str(item.get("question", "")).strip()
    if not question:
        return {}

    # Ilk tercih: column dosyasindaki gold expected_targets
    targets = question_to_targets.get(question)
    if targets:
        return row_from_targets(question, targets, allow_empty_targets=allow_empty_targets)

    # Eger eslesme yoksa SQL'den basit regex ile hedef cikarimi dene
    sql_query = str(item.get("sql_query", "")).strip()
    if not sql_query:
        return {}
    extracted = extract_targets_from_sql(sql_query)
    return row_from_targets(question, extracted, allow_empty_targets=allow_empty_targets)


def write_jsonl(path: Path, rows: List[Dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune icin JSONL dataset hazirla")
    parser.add_argument("--table-json", default="data/table_questions_10k.json")
    parser.add_argument("--column-json", default="data/column_questions_10k.json")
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
        help="Ayni question+assistant satirlarini tekilleştir",
    )
    args = parser.parse_args()

    table_items = load_json_array(Path(args.table_json))
    column_items = load_json_array(Path(args.column_json))

    rows: List[Dict] = []
    question_to_targets: Dict[str, List[Dict]] = {}

    for item in column_items:
        row = row_from_column_item(item, allow_empty_targets=args.allow_empty_targets)
        if row:
            rows.append(row)
            q = str(item.get("question", "")).strip()
            question_to_targets[q] = item.get("expected_targets")

    for item in table_items:
        row = row_from_table_item_with_fallback(
            item,
            question_to_targets,
            allow_empty_targets=args.allow_empty_targets,
        )
        if row:
            rows.append(row)

    if not rows:
        raise ValueError("Gecerli satir uretilemedi.")

    if args.dedup:
        # Ayni question + cevap tekrarlarini temizle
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
        write_jsonl(Path(args.single_out), rows)
        print(f"Toplam: {len(rows)}")
        print(f"Tek cikti: {args.single_out}")
        return

    valid_size = max(1, int(len(rows) * args.valid_ratio))
    valid_rows = rows[:valid_size]
    train_rows = rows[valid_size:]

    write_jsonl(Path(args.train_out), train_rows)
    write_jsonl(Path(args.valid_out), valid_rows)

    print(f"Toplam: {len(rows)}")
    print(f"Train: {len(train_rows)} -> {args.train_out}")
    print(f"Valid: {len(valid_rows)} -> {args.valid_out}")


if __name__ == "__main__":
    main()
