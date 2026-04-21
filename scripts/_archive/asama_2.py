"""
ASAMA 2 - Soru duzeltme katmani guclendirme

Notlar:
- Spell correction kalitesini artir (typo map + difflib tuning)
- Hata tiplerine gore test setlerini genislet:
  - kisaltma
  - sesli harf dusmesi
  - birlesik yazim
- Hedef:
  - Dogruluk artsin
  - Sure performansi bozulmasin

Mevcut olcum ozeti:
- Kategoriler:
  - kisaltma
  - sesli_harf_dusmesi
  - birlesik_yazim
  - klavye_hatasi
- Toplam test sorusu: 12
- Ortalama normalization latency: 1.10 ms
- Gozlem:
  - kisaltma, sesli_harf_dusmesi ve klavye_hatasi tarafinda kismi basari var
  - ilk durumda birlesik_yazim orneklerinde duzeltme zayifti
  - birlesik yazim/parcalama iyilestirmesi sonrasi:
    - vergiodemetarihi -> vergiler odeme tarihi
    - bakimfirmasi -> bakim firmasi
    - muayenegecerliliktarihi -> muayene gecerlilik tarihi
    - birlesik_yazim ortalama latency: 1.01 ms
"""

import argparse
import os
import sys
import time
from typing import Dict, List

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.services.normalizasyon import normalize_query


TEST_KATEGORILERI: Dict[str, List[str]] = {
    "kisaltma": [
        "vergi trhsi gecmis kayitlar",
        "tapu ada prsl bilgsi",
        "ruhsat muayne trhi",
    ],
    "sesli_harf_dusmesi": [
        "bakm kaytlari",
        "vrgi odme trhi",
        "sgorta btis trhi",
    ],
    "birlesik_yazim": [
        "vergiodemetarihi gecmis olanlar",
        "bakimfirmasi listesi",
        "muayenegecerliliktarihi yaklasanlar",
    ],
    "klavye_hatasi": [
        "vergı odeme trhsi",
        "ruhsat muayne gecerlk",
        "tapu mahale bylgsi",
    ],
}

GELISTIRME_HEDEFLERI = [
    "Typo map kapsamını kontrollu sekilde genislet",
    "difflib cutoff degerini veriyle optimize et",
    "Normalize edilmis ciktiyi test kategorisine gore olc",
    "Yeni kural eklenince latency etkisini izle",
]


def hedef() -> str:
    return "Yazim hatali sorgu anlama basarisini yukselt."


def test_kategorileri() -> Dict[str, List[str]]:
    return TEST_KATEGORILERI


def gelistirme_hedefleri() -> List[str]:
    return GELISTIRME_HEDEFLERI


def run_normalization_checks(kategori: str = "all") -> None:
    kategori_adlari = (
        list(TEST_KATEGORILERI.keys()) if kategori == "all" else [kategori]
    )

    print(f"\nASAMA-2 NORMALIZASYON KONTROLU | kategori={kategori}")
    print("-" * 120)

    toplam = 0
    sureler: List[float] = []

    for kategori_adi in kategori_adlari:
        print(f"[{kategori_adi}]")
        for soru in TEST_KATEGORILERI[kategori_adi]:
            started = time.perf_counter()
            normalized = normalize_query(soru)
            elapsed_ms = (time.perf_counter() - started) * 1000
            toplam += 1
            sureler.append(elapsed_ms)

            print(f"- raw       : {soru}")
            print(f"  normalized: {normalized}")
            print(f"  latency_ms: {elapsed_ms:.2f}")
        print("-" * 120)

    ortalama = sum(sureler) / len(sureler) if sureler else 0.0
    print("OZET")
    print(f"- Toplam soru: {toplam}")
    print(f"- Ortalama normalization latency (ms): {ortalama:.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Asama-2 normalization kontrol scripti")
    parser.add_argument(
        "kategori",
        nargs="?",
        default="all",
        choices=["all", *sorted(TEST_KATEGORILERI.keys())],
        help="Calistirilacak test kategorisi",
    )
    args = parser.parse_args()
    run_normalization_checks(args.kategori)

