import argparse
import json
import re
from pathlib import Path
from typing import Dict, List, Tuple


REPLACEMENTS: List[Tuple[str, str]] = [
    ("listeleer", "listeler"),
    ("getirr", "getir"),
    ("gosterr", "goster"),
    ("gösterr", "göster"),
    ("sorgulaa", "sorgula"),
    ("vee ", "ve "),
    ("  ", " "),
]


def clean_question(text: str) -> str:
    q = text.strip()
    q = q.replace("\u00a0", " ")
    q = re.sub(r"\s+", " ", q)

    # Kullanici istegi: sorularda parantezli hicbir yapi kalmasin.
    # Ornek: "(sigorta)", "(>=)", "(dolu olan)", "(bitistarihi <= 2028)".
    q = re.sub(r"\([^)]*\)", "", q)

    # tekrar eden noktalama / soru isaretlerini sadeleştir
    q = re.sub(r"[?]{2,}", "?", q)
    q = re.sub(r"[!]{2,}", "!", q)
    q = re.sub(r"[.]{2,}", ".", q)

    # en az 3 tekrar eden harfi 2'ye dusur (or: "acilll" -> "acill")
    q = re.sub(r"([A-Za-zÇĞİÖŞÜçğıöşü])\1{2,}", r"\1\1", q)

    lowered = q.lower()
    for old, new in REPLACEMENTS:
        if old in lowered:
            pattern = re.compile(re.escape(old), re.IGNORECASE)
            q = pattern.sub(new, q)
            lowered = q.lower()

    # temel spacing temizligi
    q = re.sub(r"\s+([,.;:!?])", r"\1", q)
    q = re.sub(r"([,.;:!?])([^\s])", r"\1 \2", q)
    q = re.sub(r"\(\s*\)", "", q)
    q = re.sub(r"\s+", " ", q).strip()
    return q


def clean_file(input_path: Path, output_path: Path) -> None:
    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(f"{input_path} JSON array degil.")

    changed = 0
    for item in data:
        if not isinstance(item, Dict):
            continue
        question = item.get("question")
        if not isinstance(question, str):
            continue
        cleaned = clean_question(question)
        if cleaned != question:
            changed += 1
            item["question"] = cleaned

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"{input_path.name}: {changed} soru duzeltildi, toplam {len(data)} kayit")
    print(f"Cikti: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Question alanlarini temizle")
    parser.add_argument("--input", required=True, help="Girdi JSON dosyasi")
    parser.add_argument("--output", required=True, help="Cikti JSON dosyasi")
    args = parser.parse_args()

    clean_file(Path(args.input), Path(args.output))


if __name__ == "__main__":
    main()
