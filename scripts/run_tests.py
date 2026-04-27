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

# argparse    : CLI argumanlarini parse eder (pozisyonel arg, --set vs.)
# os, sys     : dosya yolu ve PYTHONPATH manipulasyonu icin
import argparse
import os
import sys

# __file__ = ".../ara_katman/scripts/run_tests.py"
# os.path.dirname(__file__) = ".../ara_katman/scripts"
# bir ust dirname = ".../ara_katman"  (proje koku)
# Bu satir olmadan `from app...` import'lari calismaz cunku Python scripti
# calistirirken cwd'yi degil, scriptin bulundugu klasoru path'e ekler.
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

# normalize_and_embed: FastAPI endpoint fonksiyonu (app/main.py).
#   Decorator'lu olmasina ragmen siradan bir Python fonksiyonu; dogrudan cagrilabilir.
#   Icinde run_query_pipeline(payload.query) var.
from app.main import normalize_and_embed

# NormalizeRequest: Pydantic modeli (app/models.py).
#   Sadece {"query": "..."} tasir. Endpoint sozlesmesi budur.
from app.models import NormalizeRequest


# -----------------------------------------------------------------------------
# Hazir soru setleri
# -----------------------------------------------------------------------------
# Kucuk smoke-test setleri. Asil degerlendirme data/test_soruları.json uzerinde
# scripts/evaluate.py ile yapilir. TEST_SETS ayrica build_finetune_dataset.py
# tarafindan da fine-tune veri uretiminde kullanilir.
#   basic     : 5 hafif typo'lu soru (hizli kontrol)
#   user_like : 5 duzgun yazilmis soru (ideal girdi benzetimi)
#   noisy_20  : 20 agir typo/kisaltmali zor soru (stress test)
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

    Parametreler:
        query         : Kullanicinin yazdigi ham soru (string).
        top_k_tables  : Terminalde gosterilecek tablo sayisi (default: 3).
        top_k_cols    : Terminalde gosterilecek kolon sayisi (default: 5).

    Cikti:
        Hicbir sey dondurmez. Sadece print yapar.

    Ne yapiyor:
        1) NormalizeRequest(query=query) ile Pydantic istegi olustur.
        2) normalize_and_embed(...) uzerinden PIPELINE'i tetikle.
        3) Donen NormalizeAndEmbedResponse'u parse edip guzel formatta yazdir.
    """
    # ADIM 1-2: Pipeline cagrisi.
    # --------------------------------------------------------------------
    # NormalizeRequest(query=query)
    #   -> Pydantic sinifina bir nesne yaratir. Girdiyi validate eder.
    # normalize_and_embed(payload)
    #   -> app.main.normalize_and_embed fonksiyonu calisir
    #   -> icinde run_query_pipeline(payload.query) cagrisi yapar:
    #        a) normalize_query       (yazim duzelt)
    #        b) embed_text            (vektor uret, E5 veya hash)
    #        c) score_tables          (16 tablonun skor listesi)
    #        d) decide_table_mode     (single-table mi multi-table mi)
    #        e) score_columns         (secili tablolarin kolonlari)
    # Donen nesne r: NormalizeAndEmbedResponse (app/models.py)
    #   - r.original_query    : ham soru (girdinin aynisi)
    #   - r.normalized_query  : duzeltilmis hali
    #   - r.provider, r.model : embedding kaynagi
    #   - r.embedding         : vektor (liste[float])
    #   - r.top_tables        : List[ScoredTable]  -> {name, score}
    #   - r.top_columns       : List[ScoredColumn] -> {table, column, type, score}
    #   - r.table_mode        : "single-table" veya "multi-table"
    #   - r.margin            : top-1 ve top-2 skor farki
    #   - r.selected_tables   : kolon secimine giren tablolar (gate karari)
    r = normalize_and_embed(NormalizeRequest(query=query))

    # ADIM 3: Gorsel ayirac (ayni uzunlukta kullanilacak kol sayisiyla)
    print("-" * 150)

    # ADIM 4: Ust bilgi bloklari.
    # Ham sorgu, normalize hali ve embedding saglayicisi
    print(f"Soru        : {query}")
    print(f"Normalized  : {r.normalized_query}")
    print(f"Provider    : {r.provider} ({r.model})")

    # Mode satiri: gate'in verdigi karar + hangi tablolarin secildigi
    # ', '.join(...) or '-' : liste bos ise '-' bas (daha okunakli)
    print(
        f"Mode        : {r.table_mode}  "
        f"(margin={r.margin:.4f}, selected={', '.join(r.selected_tables) or '-'})"
    )
    sel_cols = [f"{c.table}.{c.column}" for c in r.selected_columns]
    print(
        f"Col mode    : {r.column_mode}  "
        f"(cmargin={r.column_margin:.4f}, selected={', '.join(sel_cols) or '-'})"
    )

    # ADIM 5: TOP TABLOLAR blok'u
    # --------------------------------------------------------------------
    print("Top tablolar:")
    if r.top_tables:
        # r.top_tables listesi zaten skora gore azalan sirada.
        # Sadece ilk N tanesini al (default N=3)
        for t in r.top_tables[:top_k_tables]:
            # t : ScoredTable
            #   t.name   : str (tablo adi, ornegin "Vergiler")
            #   t.score  : float
            #
            # marker : secili tablolari `*` ile isaretle
            # selected_tables gate sonucu olusmus liste
            marker = " *" if t.name in r.selected_tables else "  "

            # :<30s  -> solda hizalanmis, 30 karakter genislik
            # :.4f   -> 4 basamak ondalik
            print(f" {marker} {t.name:<30s} score={t.score:.4f}")
    else:
        # Schema bos olsaydi bu olurdu. Pratikte yasanmaz ama savunmaci kontrol.
        print("  (bos)")

    # ADIM 6: TOP KOLONLAR blok'u
    # --------------------------------------------------------------------
    # Iki farkli format var:
    #   multi-table ise: her tablo icin ayri grup bas (okunmasi kolay).
    #   single-table ise: duz top-K liste.
    print("Top kolonlar:")
    if r.top_columns:
        if r.table_mode == "multi-table" and r.selected_tables:
            # Multi-table: her secili tabloya esit pay ver.
            # top_k_cols // len(selected) => tablo basina pay
            # max(3, ...) => her tabloya en az 3 kolon goster
            # (aksi halde top-1 tablo listeyi kaplar)
            per_table_k = max(3, top_k_cols // max(1, len(r.selected_tables)))

            # Her secili tablo icin:
            for tbl in r.selected_tables:
                # Bu tabloya ait kolonlari filtrele, skor sirasiyla
                # (r.top_columns zaten sirali geldi)
                tbl_cols = [c for c in r.top_columns if c.table == tbl][:per_table_k]

                # Grup basligi
                print(f"  [{tbl}]")

                if not tbl_cols:
                    # Savunmaci: teorik olarak olmaz ama olursa anlasilir mesaj
                    print("    (bu tablo icin uygun kolon bulunamadi)")
                    continue

                # Kolonlari yaz
                for c in tbl_cols:
                    # c : ScoredColumn
                    #   c.table, c.column, c.type, c.score
                    print(f"    - {c.column:<25s} ({c.type:<12s}) score={c.score:.4f}")
        else:
            # Single-table: duz liste, tablo adi da ayri sutunda
            for c in r.top_columns[:top_k_cols]:
                print(f"  - {c.table:<20s} {c.column:<25s} ({c.type:<12s}) score={c.score:.4f}")
    else:
        print("  (bos)")

    # Alt ayirac
    print("-" * 150)


def run_set(name: str) -> None:
    """
    Hazir bir test setini bastan sona calistirir.

    Parametre:
        name : "basic" | "user_like" | "noisy_20"  (TEST_SETS anahtarlari)

    Is akisi:
        1) TEST_SETS[name] listesini al
        2) Her soru icin _print_result cagir
    """
    # TEST_SETS'ten soru listesini al. name gecerli degilse KeyError atar
    # ama argparse bunu zaten choices ile kisitliyor; buraya hatali name gelmez.
    queries = TEST_SETS[name]

    # Ust basliik: hangi set ve kac soru
    print(f"Test set: {name} ({len(queries)} soru)")

    # Her soruyu teker teker yazdir
    for q in queries:
        _print_result(q)


def run_interactive() -> None:
    """
    Sonsuz dongu: kullanicidan soru al, sonucu bas, tekrar.

    Cikis sartlari:
        - Bos satir (sadece Enter)
        - 'exit' / 'quit' / 'q'
        - Ctrl+C (KeyboardInterrupt)
        - Ctrl+Z (Windows) veya Ctrl+D (Linux/Mac) (EOFError)
    """
    # Kullaniciya talimat
    print("Interaktif mod. Cikmak icin 'exit' / 'quit' / bos satir.")

    while True:
        try:
            # input() terminalden satir okur. Kullanici Enter'a basinca doner.
            # .strip() bas/son bosluklari temizler.
            q = input("\nSoru> ").strip()
        except (EOFError, KeyboardInterrupt):
            # Ctrl+C/Ctrl+Z yakalanip temizce cik
            # print() -> yeni satir (yoksa prompt'la ayni hizada kalir)
            print()
            break

        # Bos satir veya cikis kelimesi -> donguden cik
        if not q or q.lower() in {"exit", "quit", "q"}:
            break

        # Gecerli bir soru geldi -> sonucu bas ve dongude kal
        _print_result(q)


def main() -> None:
    """
    CLI giris noktasi. argparse ile argumanlari oku ve uygun moda yonlendir.

    Karar agaci:
        --set X verilmis       -> run_set(X)       (toplu set calistir)
        pozisyonel arg varsa   -> _print_result()  (tek seferlik)
        hicbiri yoksa          -> run_interactive() (prompt ac)
    """
    # argparse.ArgumentParser : komut satiri arg parser
    parser = argparse.ArgumentParser(
        description="Query normalization + retrieval test scripti"
    )

    # Pozisyonel arg: arg ADI "query", nargs="*" = 0 veya daha fazla kelime alir.
    # Boylece shell:  python run_tests.py soru kelimeleri  -> query=["soru","kelimeleri"]
    parser.add_argument(
        "query",
        nargs="*",
        help="Tek seferlik sorgu. Bos birakilirsa interaktif mod acilir.",
    )

    # Opsiyonel arg --set: choices TEST_SETS'in anahtarlarina kisitli.
    # dest="set_name" -> args.set_name olarak erisilir (cunku 'set' Python keyword)
    parser.add_argument(
        "--set",
        dest="set_name",
        choices=list(TEST_SETS.keys()),
        help="Hazir test setlerinden birini calistir: basic / user_like / noisy_20.",
    )

    # Parse et. Hata varsa argparse otomatik help basip cikar.
    args = parser.parse_args()

    # MOD 1: --set verilmis mi?
    if args.set_name:
        run_set(args.set_name)
        return

    # MOD 2: Pozisyonel kelime(ler) verilmis mi?
    if args.query:
        # args.query bir liste (ornegin ["vergi", "odeme", "tarihi"])
        # " ".join ile tek string yapip pipeline'a gonder
        _print_result(" ".join(args.query))
        return

    # MOD 3: Hicbiri yok -> interaktif dongu
    run_interactive()


# Scripti dogrudan `python scripts/run_tests.py` ile calistirdigimizda main() tetikle.
# Baska dosya `from scripts.run_tests import TEST_SETS` gibi import ettiginde bu
# satir atlanir, main() otomatik calismaz.
if __name__ == "__main__":
    main()
