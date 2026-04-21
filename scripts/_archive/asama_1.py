"""
ASAMA 1 - Mevcut hatti sabitle (baseline)

Notlar:
- Akis: normalize -> embedding -> tablo/kolon retrieval
- Olcum metrikleri:
  - Top-1 tablo dogrulugu
  - Top-k kolon dogrulugu
  - Ortalama gecikme (latency)
- Test setleri:
  - basic
  - user_like
  - noisy_20

Mevcut olcum ozeti:
- basic:
  - Top-1 tablo dogrulugu: %100.00
  - Top-5 kolon dogrulugu: %100.00
  - Ortalama latency: 1412.33 ms
- user_like:
  - Ilk olcum: %80.00 tablo / %80.00 kolon
  - "sigorta + bitis/bitecek" kural guclendirmesi sonrasi:
    - Top-1 tablo dogrulugu: %100.00
    - Top-5 kolon dogrulugu: %100.00
    - Ortalama latency: 2721.06 ms
- all regresyon ozeti:
  - basic: 1424.96 ms
  - user_like: 14.27 ms
  - holdout: 12.34 ms
"""

import argparse
import os
import sys
import time
from dataclasses import dataclass
from statistics import mean
from typing import Dict, List, Sequence, Tuple

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed
from app.models import NormalizeRequest
from scripts.run_tests import TEST_SETS

TEST_GROUPS: Dict[str, Sequence[str]] = {
    "dev": ("basic", "user_like"),
    "all": ("basic", "user_like", "holdout"),
}

HOLDOUT_SET = [
    "belediyeye ait vergi kayitlarini tarihine gore getir",
    "araclarin sigorta bitis tarihlerini listele",
    "tapu mahalle ve pafta bilgisini goster",
    "muayenesi yaklasan arac ruhsatlarini bul",
    "bakim maliyeti en yuksek kayitlari getir",
]


@dataclass
class GoldLabel:
    expected_table: str
    expected_columns: Sequence[str]


# Not: Bu alanlar ornek/placeholder olarak baslatildi.
# Gercek metrik icin her soru icin dogru tablo/kolon etiketlerini doldurun.
GOLD_LABELS: Dict[str, Dict[str, GoldLabel]] = {
    "basic": {
        "bakumı yapılan varliklarimi listel": GoldLabel(
            expected_table="Bakimlar",
            expected_columns=("Bakimlar.BakimTarihi", "Bakimlar.BakimTipiAdi"),
        ),
        "sonraki bakim tarihii gecmis olanlari getir": GoldLabel(
            expected_table="Bakimlar",
            expected_columns=("Bakimlar.SonrakiBakimTarihi",),
        ),
        "vergii odeme tarihine gore sirala": GoldLabel(
            expected_table="Vergiler",
            expected_columns=("Vergiler.VergiTarihi", "Vergiler.SonrakiVergiTarihi"),
        ),
        "tapu ada prsel mahale bilgisi": GoldLabel(
            expected_table="Tapular",
            expected_columns=("Tapular.Ada", "Tapular.Parsel", "Tapular.Mahalle"),
        ),
        "ruhsat muayene gecerlilk tarhii ne zman": GoldLabel(
            expected_table="Ruhsatlar",
            expected_columns=("Ruhsatlar.MuayeneGecerlilikTarihi",),
        ),
    },
    "user_like": {
        "Bakımı yaklaşan araçlarımı listeler misin?": GoldLabel(
            expected_table="Bakimlar",
            expected_columns=("Bakimlar.SonrakiBakimTarihi", "Bakimlar.BakimTarihi"),
        ),
        "Vergi ödeme tarihi geçmiş kayıtları göster.": GoldLabel(
            expected_table="Vergiler",
            expected_columns=("Vergiler.VergiTarihi", "Vergiler.SonrakiVergiTarihi"),
        ),
        "Tapuda ada ve parsel bilgilerini getir.": GoldLabel(
            expected_table="Tapular",
            expected_columns=("Tapular.Ada", "Tapular.Parsel"),
        ),
        "Muayene tarihi bitmek üzere olan ruhsatları bul.": GoldLabel(
            expected_table="Ruhsatlar",
            expected_columns=("Ruhsatlar.MuayeneGecerlilikTarihi",),
        ),
        "Sigortası bu ay bitecek varlıklar hangileri?": GoldLabel(
            expected_table="Sigortalar",
            expected_columns=("Sigortalar.BitisTarihi",),
        ),
    },
    "noisy_20": {},
    "holdout": {
        "belediyeye ait vergi kayitlarini tarihine gore getir": GoldLabel(
            expected_table="Vergiler",
            expected_columns=("Vergiler.Kurum", "Vergiler.VergiTarihi"),
        ),
        "araclarin sigorta bitis tarihlerini listele": GoldLabel(
            expected_table="Sigortalar",
            expected_columns=("Sigortalar.BitisTarihi",),
        ),
        "tapu mahalle ve pafta bilgisini goster": GoldLabel(
            expected_table="Tapular",
            expected_columns=("Tapular.Mahalle", "Tapular.Pafta"),
        ),
        "muayenesi yaklasan arac ruhsatlarini bul": GoldLabel(
            expected_table="Ruhsatlar",
            expected_columns=("Ruhsatlar.MuayeneGecerlilikTarihi",),
        ),
        "bakim maliyeti en yuksek kayitlari getir": GoldLabel(
            expected_table="Bakimlar",
            expected_columns=("Bakimlar.TutarTL", "Bakimlar.TutarUSD"),
        ),
    },
}

TEST_SETS = dict(TEST_SETS)
TEST_SETS["holdout"] = HOLDOUT_SET


def hedef() -> str:
    return "Baseline'i sabitle, olcumleri standartlastir."


def _evaluate_query(query: str, top_k_cols: int) -> Tuple[str, List[str], float]:
    started = time.perf_counter()
    response = normalize_and_embed(NormalizeRequest(query=query))
    elapsed_ms = (time.perf_counter() - started) * 1000

    predicted_table = response.top_tables[0].name if response.top_tables else ""
    predicted_cols = [f"{c.table}.{c.column}" for c in response.top_columns[:top_k_cols]]
    return predicted_table, predicted_cols, elapsed_ms


def _calculate_metrics(set_name: str, top_k_cols: int) -> Dict[str, float]:
    queries = TEST_SETS[set_name]
    labels = GOLD_LABELS[set_name]
    table_hits = 0
    column_hits = 0
    measured = 0
    latency_values: List[float] = []

    for idx, query in enumerate(queries, start=1):
        predicted_table, predicted_cols, elapsed_ms = _evaluate_query(query, top_k_cols)
        latency_values.append(elapsed_ms)

        label = labels.get(query)
        if label:
            measured += 1
            if predicted_table == label.expected_table:
                table_hits += 1
            if any(col in predicted_cols for col in label.expected_columns):
                column_hits += 1

    avg_latency = mean(latency_values) if latency_values else 0.0
    table_acc = (table_hits / measured * 100) if measured else 0.0
    col_acc = (column_hits / measured * 100) if measured else 0.0
    return {
        "query_count": float(len(queries)),
        "measured": float(measured),
        "avg_latency": avg_latency,
        "table_acc": table_acc,
        "col_acc": col_acc,
    }


def run_baseline(set_name: str = "basic", top_k_cols: int = 5) -> None:
    queries = TEST_SETS[set_name]
    labels = GOLD_LABELS[set_name]

    print(f"\nASAMA-1 BASELINE RAPORU | set={set_name} | soru={len(queries)} | top_k_cols={top_k_cols}")
    print("-" * 120)

    for idx, query in enumerate(queries, start=1):
        predicted_table, predicted_cols, elapsed_ms = _evaluate_query(query, top_k_cols)

        print(f"{idx:02d}. {query}")
        print(f"    top_table={predicted_table or '-'}")
        print(f"    top_cols={predicted_cols if predicted_cols else '-'}")
        print(f"    latency_ms={elapsed_ms:.2f}")
        print("-" * 120)

    metrics = _calculate_metrics(set_name, top_k_cols)

    print("\nOZET")
    print(f"- Ortalama latency (ms): {metrics['avg_latency']:.2f}")
    print(f"- Top-1 tablo dogrulugu (%): {metrics['table_acc']:.2f}")
    print(f"- Top-{top_k_cols} kolon dogrulugu (%): {metrics['col_acc']:.2f}")
    if metrics["measured"] == 0:
        print("- Uyari: GOLD_LABELS bos. Dogruluk metrikleri icin etiket girisi yapilmali.")
    else:
        print(f"- Etiketli soru sayisi: {int(metrics['measured'])}/{len(queries)}")


def run_regression(group_name: str, top_k_cols: int = 5) -> None:
    set_names = TEST_GROUPS[group_name]
    print(f"\nASAMA-1 REGRESYON OZETI | grup={group_name} | setler={', '.join(set_names)}")
    print("-" * 120)
    for set_name in set_names:
        metrics = _calculate_metrics(set_name, top_k_cols)
        print(
            f"{set_name:<10} | tablo=%{metrics['table_acc']:.2f} | "
            f"kolon=%{metrics['col_acc']:.2f} | latency_ms={metrics['avg_latency']:.2f} | "
            f"etiketli={int(metrics['measured'])}/{int(metrics['query_count'])}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Asama-1 baseline olcum scripti")
    parser.add_argument(
        "set_name",
        nargs="?",
        default="basic",
        choices=sorted(list(TEST_SETS.keys()) + list(TEST_GROUPS.keys())),
        help="Calistirilacak test seti veya set grubu",
    )
    parser.add_argument(
        "--top-k-cols",
        type=int,
        default=5,
        help="Kolon dogrulugu icin top-k degeri",
    )
    args = parser.parse_args()
    if args.set_name in TEST_GROUPS:
        run_regression(group_name=args.set_name, top_k_cols=args.top_k_cols)
    else:
        run_baseline(set_name=args.set_name, top_k_cols=args.top_k_cols)