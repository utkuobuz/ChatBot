import json
import os
import re
from datetime import datetime
from typing import Dict, List, Tuple

from scripts.sql_pipeline import _generate_filters


QUESTIONS = [
    "tapu türü mesken olanları getir",
    "tokat niksarda bulunan varlıklarım neler",
    "erbadaki taşınmazlarımı listele",
    "göztepede bulunan varlıklarımı getir",
    "sancak mahaleesindeki taşınmazlarımı listele",
    "ankarada bulunan abc mevkisindeki varlıklarım neler",
    "10 ada da bulunan taşınmazım hangisi",
    "20 parselde bulunan varlığımı listele",
    "b blokta bulunan taşınmazlarım neler",
    "balkon sayısı 2 den fazla olan varlıklarım",
    "5. katta bulunan varlıklarımı listele",
    "kullanım amacı konut olan taşınmazlarımı listele",
    "ana taşınmaz yüz ölçümü 100mettre kareden fazla olan varlıklarımı getir",
    "brüt metrekaresi 50 metrekareden fazla olan varlıklarımın listesi",
    "net metre karesi 70 metre kare ve daha fazla olan taşınmazlarımı listele",
    "1 den fazla wcsi olan yapılarımı listele",
    "katta bulunan yapılarımı listele",
    "Kattaki konumu ön cephe olan varlıklarımı listele",
    "kullanım türü işyeri olan varlıklarımı listele",
    "cephe sayısı 1 den fazla olan yapılarımı listele",
    "güney cephe olan dairelerimi getir",
    "oda sayısı 2 den fazla olan dairelerimi listele",
    "1 den fazla mutfağı olan dairelerimi listele",
    "kileri olan dairelerimi listele",
    "balkon sayısı 1 den fazla olan dairelerimi listele",
    "yapı kalitesi orta olan varlıklarımı listele",
    "toplam kat sayısı 5 den fazla olan varlıklarımı listele",
    "17 daireden fazla olan varlıklarımı listele",
    "varlık tipi demirbaş olan varlıklarımı listele",
    "durumu aktif varlıklarımı listele",
    "Vergisi bu ay içinde bitecek olan varlıklarımı listele",
    "Vergisi önümüzdeki ay bitecek olan varlıklarımı listele",
    "vergi tipi mtv olan varlıklarımı listele",
    "sonraki vergi tarihi geçmiş olan varlıklarımı listele",
    "bir yıl içinde vergisi ödenmiş varlıklarımı listele",
    "vergi tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir",
    "vergi tutarı 500 dolardan fazla olanları getir",
    "vergi tutarı 1500 eurodan az olan varlıklarımı getir",
    "sözleşme tipi kira olan varlıklarımı listele",
    "sözleşme tipi inşaat sözleşmesi olan varlıklarımı getir",
    "kontrat başlangıç tarihi 1 ay önce olanları getir",
    "abc isimli varlığımın sözleşmesi ne zaman imzalandı",
    "sözleşme bitiş günü bu ay dolacak varlıklarım neler",
    "süresi dolmuş sözleşmelerimi listele",
    "cba kurumuyla olan anlaşmalarımı listele",
    "sözleşme tutarı 1000 tl ve 5000 tl arasında olan sözleşmelerimi getir",
    "sözleşme tutarı 500 dolardan fazla olanları getir",
    "ssözleşme tutarı 1500 eurodan az olan varlıklarımı getir",
    "Sigortası bu ay içinde bitecek olan varlıklarımı listele",
    "Sigortası önümüzdeki ay bitecek olan varlıklarımı listele",
    "sigorta tipi yangın olan varlıklarımı listele",
    "sonraki sigorta tarihi geçmiş olan varlıklarımı listele",
    "bir yıl içinde sigortası yapılmış varlıklarımı listele",
    "sigorta firması APC olan varlıklarımı listele",
    "sigorta tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir",
    "sigorta tutarı 500 dolardan fazla olanları getir",
    "sigorta tutarı 1500 eurodan az olan varlıklarımı getir",
    "Bakımları bu ay içinde bitecek olan varlıklarımı listele",
    "Bakımları önümüzdeki ay bitecek olan varlıklarımı listele",
    "bakım tipi yıllık bakım olan bakımlarımı listele",
    "sonraki bakım tarihi geçmiş olan varlıklarımı listele",
    "bir yıl içinde bakım yapılmış varlıklarımı listele",
    "bakım firması beko olan varlıklarımı listele",
    "bakım tutarı 1000 tl ve 5000 tl arasında olan bakımlarımı getir",
    "bakım tutarı 500 dolardan fazla olanları getir",
    "bakım tutarı 1500 eurodan az olan varlıklarımı getir",
    "değerlemesi 1000 tl yi aşan rapor tutarlarımı listele",
    "değerlemesi 9000 Euro altında olanları listele",
    "değerlesi 3000 dolar ve 5000 dolar arası olanları getir",
    "rapor tarihi 2017 den önce olmuş değerlemeleri listele",
    "rapor tarihi 2006 dan sonra olmuş değerlemeleri listele",
    "satılabilirlik türü satışı zor olan raporlarımı listele",
    "satılabilirlik türü satılabilir olan raporlarımı listele",
    "beyan dönemi 20025-2026 olan beyannamemi getir",
    "garanti tutarı 1000 ve 5000 arasında olan bakımlarımı getir",
    "garanti tutarı 500 dolardan fazla olanları getir",
    "garanti tutarı 1500 eurodan az olan varlıklarımı getir",
    "garanti tipi genişletilmiş garanti olanları getir",
    "garantileri bu ay içinde bitecek olan varlıklarımı listele",
    "garantileri önümüzdeki ay bitecek olan varlıklarımı listele",
    "garatinti tipi yıllık bakım olan bakımlarımı listele",
    "garanti süresi bitmiş olan varlıklarımı listele",
    "bir yıl içinde garanti yapılmış varlıklarımı listele",
    "garanti firması samsung olan varlıklarımı listele",
    "garantisi bitmiş varlıklarımı listele",
    "garantisi önümüzdeki ay bitecek varlıklarımı listele",
    "garantisi geçmiş ay bitmiş olan varlıklarımı listele",
    "gider tutarı 1000 ve 5000 arasında olan giderlerimi getir",
    "gider tutarı 500 dolardan fazla olanları getir",
    "gider tutarı 1500 eurodan az olan varlıklarımı getir",
    "gider tipi resmi kurum olanları getir",
    "yapı nizamı bitişik olan imarlarımı getir",
    "toplam alanı 120 metrekare olan imarımı getir",
    "toplam alanı 1000 dönümden fazla olan imarlı arsamı getir",
    "toplam alanı 1000 dönümden az olan imarlarımı getir",
    "bina derinliği 10 metreden fazla olan yerlerimi getir",
    "mülkiyetimin terkin günü nedir",
    "mülkiyetimin son terkin günü nedir",
    "mülkiyetimin sonlanma sebebi nedir",
    "mülkiyeti Büşra olan varlıkları getir",
    "hisse tipi müşterek olanları getir",
    "Terkin sebebi miras olanları getir",
    "06dt0724 plakalı aracımın sasi numarasını getir",
    "06dt0724 plakalı aracımın tescil tarihini getir",
    "muayene geçerlilik tarihi geçmiş olan araçlarımı getir",
    "model yılı 2000 üstü olan araçlarımı getir",
    "markası ford olan araçlarımı listele",
    "34abc456 plakalı aracımın giderlerini ve bakımlarını getir",
    "ankaradaki 3 balkondan fazla olan taşınmazlarımı listele",
    "yozgatta 10 ada 20 parsel olan arsamı getir",
    "bakımı ve garantisi gelecek ay bitecek olan varlıklarımı getir",
]


def _has_target(targets: List[Dict], table: str, column: str) -> bool:
    for t in targets:
        if t.get("table") == table and t.get("column") == column:
            return True
    return False


def evaluate_status(query: str, targets: List[Dict]) -> Tuple[str, str]:
    if not targets:
        return "HATALI", "Target bos."

    q = query.lower()
    notes = []

    # "nedir/ne zaman/getir" gibi alan-istek sorularinda bazi kolonlarda bos value
    # kabul edilebilir (ornegin plaka + tescil tarihi getir).
    is_field_request = any(x in q for x in ("nedir", "ne zaman", "getir"))
    allowed_empty_value_cols = {
        ("Ruhsatlar", "TescilTarihi"),
        ("Ruhsatlar", "SasiNo"),
        ("Mulkiyetler", "TerkinTarihi"),
        ("Mulkiyetler", "TerkinSebebi"),
    }

    # 1) Genel kalite kontrolleri (operator/type/value tutarliligi)
    for t in targets:
        table = str(t.get("table", ""))
        column = str(t.get("column", ""))
        typ = str(t.get("type", "")).lower()
        op = str(t.get("operator", "")).upper()
        val = str(t.get("value", "")).strip()

        if not val:
            if (table, column) in allowed_empty_value_cols and is_field_request:
                continue
            # LIKE /=/IN + bos value genelde anlamsiz filtre.
            if op in {"LIKE", "=", "IN"}:
                notes.append(f"{table}.{column} icin {op} operatoru bos value ile gelmis.")
            # sayisal tipte bos value da anlamsiz.
            if typ in {"int", "float", "numeric", "double precision"}:
                notes.append(f"{table}.{column} sayisal tipte ama value bos.")

        if op == "LIKE" and typ in {"int", "float", "numeric", "double precision"}:
            notes.append(f"{table}.{column} sayisal tipte LIKE operatoru kullanilmis.")

    # 2) Sayisal karsilastirma niyeti varsa en az bir gecerli sayisal target olmali
    has_number = re.search(r"\d", q) is not None
    # Not: "10 ada", "06dt0724 plaka" gibi sayi gecen ama karsilastirma olmayan
    # ifadeleri yanlis alarm yapmamak icin daha dar tetikleyelim.
    cmp_patterns = [
        r"\bden fazla\b",
        r"\bden az\b",
        r"\bustu\b",
        r"\büstü\b",
        r"\bustunde\b",
        r"\baltinda\b",
        r"\barasi\b",
        r"\barası\b",
        r"\bfazla\b",
        r"\baz\b",
        r"\balt\b",
    ]
    has_cmp_words = any(re.search(p, q) for p in cmp_patterns)
    if has_number and has_cmp_words:
        numeric_ok = False
        for t in targets:
            typ = str(t.get("type", "")).lower()
            op = str(t.get("operator", "")).upper()
            val = str(t.get("value", "")).strip()
            if typ in {"int", "float", "numeric", "double precision"} and val:
                if op in {">", "<", ">=", "<=", "BETWEEN", "="}:
                    numeric_ok = True
                    break
        if not numeric_ok:
            notes.append("Sayisal karsilastirma niyeti var ama gecerli sayisal target yok.")

    if ("bakim" in q or "bakım" in q) and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Bakimlar", "SonrakiBakimTarihi"):
            notes.append("Bakimlar.SonrakiBakimTarihi beklenirdi.")
    if ("sigorta" in q) and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Sigortalar", "BitisTarihi"):
            notes.append("Sigortalar.BitisTarihi beklenirdi.")
    if ("vergi" in q) and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Vergiler", "SonrakiVergiTarihi"):
            notes.append("Vergiler.SonrakiVergiTarihi beklenirdi.")
    if "garanti" in q and ("bu ay" in q or "önümüzdeki ay" in q or "onumuzdeki ay" in q):
        if not _has_target(targets, "Garantiler", "BitisTarihi"):
            notes.append("Garantiler.BitisTarihi beklenirdi.")

    if "tescil tarih" in q and not _has_target(targets, "Ruhsatlar", "TescilTarihi"):
        notes.append("Ruhsatlar.TescilTarihi beklenirdi.")
    if "sasi" in q and not _has_target(targets, "Ruhsatlar", "SasiNo"):
        notes.append("Ruhsatlar.SasiNo beklenirdi.")
    if "balkon say" in q and not _has_target(targets, "Yapilar", "BalkonSayisi"):
        notes.append("Yapilar.BalkonSayisi beklenirdi.")
    if re.search(r"\bparsel\b", q) and not _has_target(targets, "Tasinmazlar", "Parsel"):
        notes.append("Tasinmazlar.Parsel beklenirdi.")
    if re.search(r"\bada\b", q) and not _has_target(targets, "Tasinmazlar", "Ada"):
        notes.append("Tasinmazlar.Ada beklenirdi.")
    if re.search(r"\bplaka(l[ıi])?\b", q) and not _has_target(targets, "Ruhsatlar", "Plaka"):
        notes.append("Ruhsatlar.Plaka beklenirdi.")

    if notes:
        # Tekrarlayan notlari sadeleştir
        uniq = []
        seen = set()
        for n in notes:
            if n not in seen:
                uniq.append(n)
                seen.add(n)
        return "HATALI", " ".join(uniq)

    return "DOGRU", "Heuristic kontrolu gecti."


def run() -> None:
    source = os.getenv("EVAL_SOURCE", "retrieval").strip().lower()
    if source not in {"retrieval", "llm", "mock"}:
        source = "retrieval"

    os.environ.setdefault("OLLAMA_NUM_RETRIES", "0")
    os.environ.setdefault("OLLAMA_TIMEOUT_SEC", "8")

    results = []
    for idx, q in enumerate(QUESTIONS, start=1):
        try:
            targets = _generate_filters(q, source=source, debug=False)
            status, note = evaluate_status(q, targets)
        except Exception as e:
            targets = []
            status = "HATALI"
            note = f"Exception: {e}"
        results.append(
            {
                "idx": idx,
                "question": q,
                "status": status,
                "note": note,
                "targets": targets,
            }
        )

    ok_count = sum(1 for r in results if r["status"] == "DOGRU")
    bad_count = len(results) - ok_count

    lines = []
    lines.append(f"# Ozel Soru Test Raporu ({source.upper()})")
    lines.append("")
    lines.append(f"- Tarih: {datetime.now().isoformat(timespec='seconds')}")
    lines.append(f"- Toplam soru: {len(results)}")
    lines.append(f"- DOGRU: {ok_count}")
    lines.append(f"- HATALI: {bad_count}")
    lines.append("")
    lines.append("## Sonuclar")
    lines.append("")

    for r in results:
        lines.append(f"### {r['idx']}. {r['question']}")
        lines.append(f"- Durum: **{r['status']}**")
        lines.append(f"- Not: {r['note']}")
        lines.append("- Targets:")
        lines.append("```json")
        lines.append(json.dumps(r["targets"], ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append("")

    out_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "reports")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"custom_questions_{source}_report.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(json.dumps({"report_path": out_path, "total": len(results), "ok": ok_count, "bad": bad_count}, ensure_ascii=False))


if __name__ == "__main__":
    run()
