"""
Interaktif test scripti (CLI).

Bu script, uvicorn/HTTP sunucusu acmadan **dogrudan** pipeline'i cagirir.
Hizli elle deneme icin idealdir. Uc modu vardir:

    # 1) Interaktif mod: terminalde soru yazip Enter'a bas:
    python scripts/run_tests.py

    # 2) Tek seferlik argumanla:
    python scripts/run_tests.py "bakumi yapilan varliklarimi listel"

    # 3) Hazir test setinden toplu calisma:
    python scripts/run_tests.py --set basic
    python scripts/run_tests.py --set user_like
    python scripts/run_tests.py --set noisy_20

Akis:
    normalize_and_embed(NormalizeRequest(query=...))
        -> app.main.normalize_and_embed
        -> app.services.sorgu_hatti.run_query_pipeline
            -> normalize_query  (normalizasyon.py)
            -> embed_text       (embedding.py)
            -> score_tables     (retrieval.py)
            -> decide_table_mode (sorgu_hatti.py)
            -> score_columns    (retrieval.py)

Cikti: normalize hali, provider/model, single/multi karari, top tablolar ve
top kolonlar (tip dahil).

Not:
    `scripts/` klasoru proje kokunden degil, icinden calistirildiginda da
    calissin diye asagidaki `sys.path.append(...)` satiri ile proje koku
    PYTHONPATH'e ekleniyor.
"""

import argparse
import os
import sys

# Proje koku PYTHONPATH'e ekle (aksi halde `from app...` import'lari hata verir).
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed  # FastAPI endpoint; fonksiyon olarak da cagrilabilir
from app.models import NormalizeRequest


# -----------------------------------------------------------------------------
# Hazir soru setleri
# -----------------------------------------------------------------------------
# Kucuk smoke-test setleri; asil degerlendirme data/test_soruları.json + evaluate.py
# `basic`     : 5 hafif typo'lu
# `user_like` : 5 duzgun yazilmis soru
# `noisy_20`  : 20 agir typo/kisaltmali zor soru
# build_finetune_dataset.py da bu setlere referans veriyor.
TEST_SETS = {
    "basic": [
        "bakumı yapılan varliklarimi listel",
        "sonraki bakim tarihii gecmis olanlari getir",
        "vergii odeme tarihine gore sirala",
        "tapu ada prsel mahale bilgisi",
        "ruhsat muayene gecerlilk tarhii ne zman",
    ],
    "user_like": [
        "Bakımı yaklaşan araçlarımı listeler misin?",
        "Vergi ödeme tarihi geçmiş kayıtları göster.",
        "Tapuda ada ve parsel bilgilerini getir.",
        "Muayene tarihi bitmek üzere olan ruhsatları bul.",
        "Sigortası bu ay bitecek varlıklar hangileri?",
    ],
    "noisy_20": [
        "vergı odeme trhsi gecmis olnlari gstr",
        "bakmda sonrki trh gecn varlklarim hangs",
        "ruhsat muayne gecerlk ne zmn bitiyo",
        "tapu ada prsl pafta bylgsi getir",
        "sigorta btisne 1 ay kalan araclr list",
        "giderlerde tl tutr en yuksek 10 kayit",
        "degerleme rapr trh son 12 ay olnlar",
        "sozlesme bitise 30 gun kalan varmi",
        "garnti frmasi bazli dagilim yap",
        "mulkytte edinme yvmy no bos kaytlar",
        "hukuk dosylrnda konu kira olanlari bul",
        "imar plan notunda konut disi gecenler",
        "yapida oda syisi 4 ustu olanlar",
        "emlak beyan asgri tplm degeri en yksekler",
        "tapu geometriwkt null gelen kayitlar",
        "varlk kulncilarda dogm trhi 1995 sonrasi",
        "bakm firmasi + usd tutariyla liste ver",
        "vergi kurum bldiye olup trhi gecmisler",
        "ruhsatta plka mdl yili birlikte getir",
        "tapuda bbnet yuzolcumu ile bbniteligi goster",
    ],
}


def _print_result(query: str, top_k_tables: int = 3, top_k_cols: int = 5) -> None:
    """
    Tek bir sorgu icin pipeline'i calistirip terminale okunur formatta basar.

    Ne doner:
        Hicbir sey (yazdirir). Donen `r`, NormalizeAndEmbedResponse'tir:
          - r.normalized_query
          - r.provider, r.model
          - r.table_mode, r.margin, r.selected_tables
          - r.top_tables   (skora gore siralanmis tum tablolar)
          - r.top_columns  (skora gore siralanmis tum kolonlar)

    Cikti duzeni:
      - Ust bilgi: ham + normalize soru, provider/model
      - Mode satiri: single-table / multi-table + margin + secili tablolar
      - Top tablolar: secili tablolar * ile isaretli
      - Top kolonlar:
          single-table ise duz liste
          multi-table  ise tablo tablo gruplanmis (per_table_k kolon)
    """
    # Pipeline cagirisi (tum normalize+embed+retrieval+gate burada gerceklesir).
    r = normalize_and_embed(NormalizeRequest(query=query))

    print("-" * 150)
    print(f"Soru        : {query}")
    print(f"Normalized  : {r.normalized_query}")
    print(f"Provider    : {r.provider} ({r.model})")
    print(
        f"Mode        : {r.table_mode}  "
        f"(margin={r.margin:.4f}, selected={', '.join(r.selected_tables) or '-'})"
    )

    print("Top tablolar:")
    if r.top_tables:
        # En iyi K tabloyu goster; selected_tables icindekileri `*` ile isaretle.
        for t in r.top_tables[:top_k_tables]:
            marker = " *" if t.name in r.selected_tables else "  "
            print(f" {marker} {t.name:<30s} score={t.score:.4f}")
    else:
        print("  (bos)")

    print("Top kolonlar:")
    if r.top_columns:
        if r.table_mode == "multi-table" and r.selected_tables:
            # Multi-table modda 2 tablo da yer almali. top_k_cols'u paylastirip
            # her tablodan en az 3 kolon gosteriyoruz (aksi halde tek tablonun
            # kolonlari listeyi kaplayabilir).
            per_table_k = max(3, top_k_cols // max(1, len(r.selected_tables)))
            for tbl in r.selected_tables:
                tbl_cols = [c for c in r.top_columns if c.table == tbl][:per_table_k]
                print(f"  [{tbl}]")
                if not tbl_cols:
                    print("    (bu tablo icin uygun kolon bulunamadi)")
                    continue
                for c in tbl_cols:
                    print(f"    - {c.column:<25s} ({c.type:<12s}) score={c.score:.4f}")
        else:
            # Single-table: duz top-k liste.
            for c in r.top_columns[:top_k_cols]:
                print(f"  - {c.table:<20s} {c.column:<25s} ({c.type:<12s}) score={c.score:.4f}")
    else:
        print("  (bos)")
    print("-" * 150)


def run_set(name: str) -> None:
    """TEST_SETS[name] icindeki tum sorulari sirasiyla _print_result uzerinden calistirir."""
    queries = TEST_SETS[name]
    print(f"Test set: {name} ({len(queries)} soru)")
    for q in queries:
        _print_result(q)


def run_interactive() -> None:
    """
    Sonsuz dongu: kullanicidan soru al, sonucu bas, tekrar et.
    Cikis: bos satir, 'exit'/'quit'/'q', Ctrl+C, veya EOF (Ctrl+Z/Ctrl+D).
    """
    print("Interaktif mod. Cikmak icin 'exit' / 'quit' / bos satir.")
    while True:
        try:
            q = input("\nSoru> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not q or q.lower() in {"exit", "quit", "q"}:
            break
        _print_result(q)


def main() -> None:
    """
    CLI giris noktasi. Argumana gore uc moddan birine yonlendirir:
      --set X  -> TEST_SETS[X] toplu calistir
      pozisyonel arg -> tek sorgu
      hicbir sey yok -> interaktif mod
    """
    parser = argparse.ArgumentParser(description="Query normalization + retrieval test scripti")
    parser.add_argument(
        "query",
        nargs="*",
        help="Tek seferlik sorgu. Bos birakilirsa interaktif mod acilir.",
    )
    parser.add_argument(
        "--set",
        dest="set_name",
        choices=list(TEST_SETS.keys()),
        help="Hazir test setlerinden birini calistir: basic / user_like / noisy_20.",
    )
    args = parser.parse_args()

    if args.set_name:
        run_set(args.set_name)
        return

    if args.query:
        _print_result(" ".join(args.query))
        return

    run_interactive()


if __name__ == "__main__":
    main()
