"""
ASAMA 3 - Retrieval optimizasyonu

Notlar:
- Tablo aciklamalarini ayirt edici hale getir
- Kolon description embedding kalitesini artir
- Margin gate (0.75-0.85) araligini deneysel optimize et
- Cikti karari:
  - single-table
  - multi-table

Mevcut deney ozeti:
- Denenen threshold degerleri:
  - 0.50
  - 0.65
  - 0.80
- Gozlem:
  - 0.50:
    - "vergi odeme tarihi gecmis kayitlari getir" -> single-table
    - "muayene gecerlilik tarihi yaklasan ruhsatlari bul" -> single-table
    - sinirda sorgular multi-table kaldi
  - 0.65:
    - "vergi odeme tarihi gecmis kayitlari getir" -> multi-table
    - "muayene gecerlilik tarihi yaklasan ruhsatlari bul" -> single-table
    - "tapu ada parsel bilgilerini listele" -> single-table
  - 0.80:
    - sadece cok net sorgular single-table kaldi
    - "vergi odeme tarihi gecmis kayitlari getir" -> multi-table
    - "muayene gecerlilik tarihi yaklasan ruhsatlari bul" -> multi-table
- Gecici yorum:
  - 0.80 fazla kati
  - 0.50 daha pratik gorunuyor
  - 0.65 ara deger olarak tekrar denenebilir
"""

import argparse
import os
import sys
from typing import Dict, List

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.services.normalizasyon import normalize_query
from app.services.retrieval import score_columns, score_tables

RETRIEVAL_TESTLERI: Dict[str, List[str]] = {
    "tek_tablo": [
        "vergi odeme tarihi gecmis kayitlari getir",
        "tapu ada parsel bilgilerini listele",
        "muayene gecerlilik tarihi yaklasan ruhsatlari bul",
    ],
    "sinirda": [
        "sigorta ve ruhsat tarihi yaklasan araclari getir",
        "bakim ve gider kayitlarini birlikte goster",
        "vergi ve odeme bilgilerini listele",
    ],
}

MARGIN_GATE_THRESHOLD = 0.65


def hedef() -> str:
    return "Dogru tablo/kolon retrieval oranini artir."


def _gate_decision(top_tables: List[dict], threshold: float) -> str:
    if len(top_tables) < 2:
        return "single-table"
    margin = top_tables[0]["score"] - top_tables[1]["score"]
    return "single-table" if margin >= threshold else "multi-table"


def run_retrieval_checks(
    kategori: str = "all",
    top_k_tables: int = 3,
    top_k_columns: int = 5,
    threshold: float = MARGIN_GATE_THRESHOLD,
) -> None:
    kategoriler = list(RETRIEVAL_TESTLERI.keys()) if kategori == "all" else [kategori]

    print(f"\nASAMA-3 RETRIEVAL KONTROLU | kategori={kategori}")
    print("-" * 120)

    for kategori_adi in kategoriler:
        print(f"[{kategori_adi}]")
        for soru in RETRIEVAL_TESTLERI[kategori_adi]:
            normalized = normalize_query(soru)
            top_tables, top_table_names, top_table_name = score_tables(
                normalized_query=normalized,
                top_k_tables=top_k_tables,
            )
            top_columns = score_columns(
                normalized_query=normalized,
                top_k_columns=top_k_columns,
                top_table_names=top_table_names,
                top_table_name=top_table_name,
            )
            decision = _gate_decision(top_tables, threshold)
            margin = (
                top_tables[0]["score"] - top_tables[1]["score"]
                if len(top_tables) >= 2
                else top_tables[0]["score"]
            )

            print(f"- raw        : {soru}")
            print(f"  normalized : {normalized}")
            print(f"  top_tables : {top_tables}")
            print(f"  top_cols   : {top_columns[:3]}")
            print(f"  margin     : {margin:.4f}")
            print(f"  threshold  : {threshold:.2f}")
            print(f"  decision   : {decision}")
        print("-" * 120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Asama-3 retrieval kontrol scripti")
    parser.add_argument(
        "kategori",
        nargs="?",
        default="all",
        choices=["all", *sorted(RETRIEVAL_TESTLERI.keys())],
        help="Calistirilacak retrieval kategorisi",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=MARGIN_GATE_THRESHOLD,
        help="Margin gate threshold degeri",
    )
    args = parser.parse_args()
    run_retrieval_checks(args.kategori, threshold=args.threshold)

