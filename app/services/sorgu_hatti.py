"""
Sorgu boru hatti (uretim pipeline'i).

Akis:
    1. normalize_query      -> yazim duzelt
    2. embed_text           -> vektor uret
    3. score_tables         -> tablolari skorla
    4. decide_table_mode    -> margin gate (single/multi tablo)
    5. score_columns        -> secili tablolar icinde kolonlari skorla
    6. decide_column_mode   -> kolon margin gate (ham skor, kota oncesi)
    7. apply_per_table_quota -> top-k pencere kotasi
    8. NormalizeAndEmbedResponse -> hepsini paketle

Hem FastAPI endpoint'i (`app/main.py:normalize_and_embed`) hem de CLI
scriptleri (`scripts/run_tests.py`, `scripts/evaluate.py`) bu tek giris
noktasindan gecer.
"""

from typing import List, Tuple

from app.models import NormalizeAndEmbedResponse, ScoredColumn
from app.services.embedding import embed_text
from app.services.normalizasyon import normalize_query
from app.services.retrieval import (
    apply_per_table_quota,
    get_schema_item_counts,
    score_columns,
    score_tables,
)


# Margin gate esigi. Top-1 ve Top-2 tablo skor farki bu esigin altindaysa
# sorguyu "iki tabloyu da ilgilendiriyor" sayariz. 0.30 degeri 348 sorudaki
# gold set uzerinde yapilan sweep sonucu secildi; detay data/EVAL_REPORT.md.
MARGIN_GATE_THRESHOLD = 0.30

# Kolon margin gate: top-1 ile top-2 kolon skorlari yakin ise sorgu birden fazla
# kolon filtresi gerektiriyor olabilir. Baslangic olarak tablo gate ile ayni esik;
# kalibrasyon icin data/column_questions_10k.json + scripts/evaluate.py.
COLUMN_MARGIN_GATE_THRESHOLD = 0.30

# Multi-table modda her secili tabloya top-N kolon penceresinde garanti
# edilen minimum kolon sayisi. 0 yaparsan kota devre disi kalir.
MIN_COLUMNS_PER_SELECTED_TABLE = 2

# Kota penceresi. Evaluator'in top_k_columns degeriyle ayni olmali (10).
COLUMN_QUOTA_WINDOW = 10


def decide_table_mode(
    top_tables: List[dict],
    threshold: float = MARGIN_GATE_THRESHOLD,
) -> Tuple[str, float, List[str]]:
    """
    Margin gate: sorgunun tek mi yoksa iki tabloyu mu ilgilendirdigine karar verir.

    Args:
        top_tables: score_tables()'in dondurdugu sirali liste
                    ({"name": str, "score": float}, ...).
        threshold:  top-1 ve top-2 arasinda beklenen minimum skor farki.

    Returns:
        (mode, margin, selected_tables)
        - mode            : "single-table" veya "multi-table"
        - margin          : top-1 ve top-2 skor farki (bilgi amacli)
        - selected_tables : kolon secimine girecek tablo(lar)
                            single-table -> [top1]
                            multi-table  -> [top1, top2]
    """
    if not top_tables:
        return "single-table", 0.0, []
    if len(top_tables) == 1:
        return "single-table", top_tables[0]["score"], [top_tables[0]["name"]]

    margin = top_tables[0]["score"] - top_tables[1]["score"]
    if margin >= threshold:
        return "single-table", margin, [top_tables[0]["name"]]
    return "multi-table", margin, [top_tables[0]["name"], top_tables[1]["name"]]


def decide_column_mode(
    scored_columns: List[dict],
    threshold: float = COLUMN_MARGIN_GATE_THRESHOLD,
) -> Tuple[str, float, List[dict]]:
    """
    Margin gate (kolon): ham score_columns ciktisinda top-1 vs top-2 farki.

    Kota (apply_per_table_quota) siralamayi bozabilecegi icin bu karar
    kotadan *onceki* tam skor listesi uzerinde verilir.

    Returns:
        (mode, column_margin, selected_raw)
        - mode: "single-column" -> yalnizca [top1]; "multi-column" -> [top1, top2]
        - column_margin: top-1 skor - top-2 skor
        - selected_raw: {"table","column","type","score"} listesi (1 veya 2 oge)
    """
    if not scored_columns:
        return "single-column", 0.0, []
    if len(scored_columns) == 1:
        return "single-column", float(scored_columns[0]["score"]), [scored_columns[0]]

    margin = float(scored_columns[0]["score"]) - float(scored_columns[1]["score"])
    if margin >= threshold:
        return "single-column", margin, [scored_columns[0]]
    return "multi-column", margin, [scored_columns[0], scored_columns[1]]


def _dicts_to_scored_columns(raw: List[dict]) -> List[ScoredColumn]:
    out: List[ScoredColumn] = []
    for d in raw:
        out.append(
            ScoredColumn(
                table=str(d["table"]),
                column=str(d["column"]),
                type=str(d.get("type", "")),
                score=float(d["score"]),
            )
        )
    return out


def run_query_pipeline(user_query: str) -> NormalizeAndEmbedResponse:
    """
    Kullanici sorgusunu alip tam pipeline'i calistirir ve yapilandirilmis
    cevabi doner. Disa acik tek fonksiyon.

    Icinde yaptigi sira:
      1) normalizasyon (typo, TR->ASCII, domain eslemeleri)
      2) embedding (E5 semantic veya hash fallback)
      3) tablo skorlama (sem + lex + boost'lar)
      4) margin gate (single vs multi-table karari)
      5) kolon skorlama (secili tablolara gore)
      6) kolon margin gate (ham liste; kota uygulanmadan)
    """
    normalized = normalize_query(user_query)
    provider, model, embedding = embed_text(normalized)
    total_tables, total_columns = get_schema_item_counts()

    # Tum tablolari skorla (siralanmis liste doner). top_k=total olmasi,
    # sonradan margin gate'e doru veriyi verebilmek icin.
    top_tables, _all_table_names, top_table_name = score_tables(
        normalized_query=normalized,
        top_k_tables=total_tables,
    )

    table_mode, margin, selected_tables = decide_table_mode(top_tables)

    # Multi-table modda top-1'e ekstra +0.22 bonus verme; iki tablo da esit
    # sansli olsun diye effective_top_table_name'i bos birakiyoruz.
    effective_top_table_name = top_table_name if table_mode == "single-table" else ""

    scored_columns_raw = score_columns(
        normalized_query=normalized,
        top_k_columns=total_columns,
        top_table_names=selected_tables,
        top_table_name=effective_top_table_name,
    )

    column_mode, column_margin, selected_raw = decide_column_mode(scored_columns_raw)
    selected_columns_models = _dicts_to_scored_columns(selected_raw)

    # Top-10 kolon penceresinde, top-3 tablonun her birine minimum kolon
    # garantisi uygula. Bu hem margin gate'in kacirdigi multi-table
    # durumlarini (mode=single ama gercek ikinci tablo top-3'te) hem de
    # multi-table durumlarda gercek ikinci tablo top-3'te iken quota ile
    # temsil edilmesini saglar.
    top_columns = scored_columns_raw
    if MIN_COLUMNS_PER_SELECTED_TABLE > 0 and top_tables:
        quota_tables = [t["name"] for t in top_tables[:3]]
        top_columns = apply_per_table_quota(
            sorted_columns=scored_columns_raw,
            selected_tables=quota_tables,
            min_per_table=MIN_COLUMNS_PER_SELECTED_TABLE,
            window=COLUMN_QUOTA_WINDOW,
        )

    return NormalizeAndEmbedResponse(
        original_query=user_query,
        normalized_query=normalized,
        provider=provider,
        model=model,
        embedding=embedding,
        top_tables=top_tables,
        top_columns=top_columns,
        table_mode=table_mode,
        margin=round(margin, 6),
        selected_tables=selected_tables,
        column_mode=column_mode,
        column_margin=round(column_margin, 6),
        selected_columns=selected_columns_models,
    )
