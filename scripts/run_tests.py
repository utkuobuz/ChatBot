"""
Interaktif test scripti.

Kullanim:
    # Tek sefer calistir, terminalde soru yazip Enter'a bas:
    python scripts/run_tests.py

    # Tek seferlik, argumanla soru ver:
    python scripts/run_tests.py "bakumi yapilan varliklarimi listel"

    # Hazir test setlerinden birini cek (eski davranis):
    python scripts/run_tests.py --set basic
    python scripts/run_tests.py --set user_like
    python scripts/run_tests.py --set noisy_20
"""

import argparse
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.main import normalize_and_embed
from app.models import NormalizeRequest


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
        for t in r.top_tables[:top_k_tables]:
            marker = " *" if t.name in r.selected_tables else "  "
            print(f" {marker} {t.name:<30s} score={t.score:.4f}")
    else:
        print("  (bos)")

    print("Top kolonlar:")
    if r.top_columns:
        if r.table_mode == "multi-table" and r.selected_tables:
            # Her secili tablo icin en iyi k kolonu ayri ayri goster.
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
            for c in r.top_columns[:top_k_cols]:
                print(f"  - {c.table:<20s} {c.column:<25s} ({c.type:<12s}) score={c.score:.4f}")
    else:
        print("  (bos)")
    print("-" * 150)


def run_set(name: str) -> None:
    queries = TEST_SETS[name]
    print(f"Test set: {name} ({len(queries)} soru)")
    for q in queries:
        _print_result(q)


def run_interactive() -> None:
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
    parser = argparse.ArgumentParser(description="Query normalization + retrieval test scripti")
    parser.add_argument("query", nargs="*", help="Tek seferlik sorgu. Bos ise interaktif mod.")
    parser.add_argument("--set", dest="set_name", choices=list(TEST_SETS.keys()), help="Hazir test setlerinden birini calistir.")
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
