"""
ASAMA 4 - LLM query rewrite (opsiyonel)

Notlar:
- LLM rewrite adimini opsiyonel bir flag ile ac/kapat
- Embedding oncesi/sonrasi konumunu A/B test et
- Prompt tasarimi:
  - kisa
  - domain odakli
  - kontrollu
- Fail-safe:
  - LLM basarisizsa normalize metinle devam et

Mevcut durum:
- Uretim pipeline'inda LLM rewrite henuz aktif degil
- Mevcut akis: normalize -> embedding -> retrieval
- Bu asamada hedef:
  - LLM katmanini kontrollu sekilde denemek
  - Rewrite varsa/yoksa cikti farkini gozlemlemek
  - Fail-safe davranisini bastan tanimlamak
- Ilk deney ozeti:
  - Rewrite acikken belirsiz niyetli sorular yeniden yazildi
  - Rewrite kapaliyken ayni sorular ham haliyle kaldi
  - Net/SQL'e yakin sorularda rewrite atlandi
  - Fail-safe karari:
    - rewrite gerekli ama servis yoksa normalize ile devam
"""

import argparse
from typing import Dict, List

LLM_REWRITE_TESTLERI: Dict[str, List[str]] = {
    "niyet_belirsiz": [
        "vergiyi ne zaman oderiz",
        "bakim zamani gelenler hangileri",
        "sigortasi yakinda dolacak olanlar",
    ],
    "daha_sql_vari": [
        "vergi tarihi gecmis olan kayitlari getir",
        "bakim firmasi ve tutari listele",
        "muayene gecerlilik tarihi yaklasan ruhsatlari bul",
    ],
}

PROMPT_ILKELERI = [
    "Anlami degistirme",
    "Yeni tablo/kolon uydurma",
    "Sorguyu kisa ve acik hale getir",
    "Mumkunse filtre niyetini koru",
]


def hedef() -> str:
    return "Niyet netlestirme ile eslestirme kalitesini artir."


def rewrite_gerekli_mi(soru: str) -> bool:
    ipuclari = ["ne zaman", "hangileri", "yakinda", "gelenler", "olanlar"]
    lowered = soru.lower()
    return any(ipucu in lowered for ipucu in ipuclari)


def mock_rewrite_query(soru: str) -> str:
    mocked = {
        "vergiyi ne zaman oderiz": "vergi odeme tarihi ilgili kayitlari getir",
        "bakim zamani gelenler hangileri": "bakim tarihi yaklasan kayitlari getir",
        "sigortasi yakinda dolacak olanlar": "sigorta bitis tarihi yaklasan kayitlari getir",
    }
    return mocked.get(soru, soru)


def run_rewrite_checks(kategori: str = "all", rewrite_enabled: bool = True) -> None:
    kategoriler = list(LLM_REWRITE_TESTLERI.keys()) if kategori == "all" else [kategori]

    print(
        f"\nASAMA-4 LLM REWRITE KONTROLU | kategori={kategori} | rewrite_enabled={rewrite_enabled}"
    )
    print("-" * 120)

    for kategori_adi in kategoriler:
        print(f"[{kategori_adi}]")
        for soru in LLM_REWRITE_TESTLERI[kategori_adi]:
            gerekli = rewrite_gerekli_mi(soru)
            rewrite_sonucu = mock_rewrite_query(soru) if rewrite_enabled and gerekli else soru
            print(f"- raw            : {soru}")
            print(f"  rewrite_gerekli: {gerekli}")
            print(f"  rewrite_sonucu : {rewrite_sonucu}")
            print(f"  fail_safe      : {'normalize ile devam' if gerekli else 'rewrite atlandi'}")
        print("-" * 120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Asama-4 LLM rewrite kontrol scripti")
    parser.add_argument(
        "kategori",
        nargs="?",
        default="all",
        choices=["all", *sorted(LLM_REWRITE_TESTLERI.keys())],
        help="Calistirilacak rewrite kategorisi",
    )
    parser.add_argument(
        "--disable-rewrite",
        action="store_true",
        help="Mock rewrite adimini kapat",
    )
    args = parser.parse_args()
    run_rewrite_checks(kategori=args.kategori, rewrite_enabled=not args.disable_rewrite)

