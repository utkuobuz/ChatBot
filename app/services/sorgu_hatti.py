"""
Sorgu boru hatti (uretim pipeline'i).

Akis:
    1. normalize_query      -> yazim duzelt
    2. embed_text           -> vektor uret
    3. score_tables         -> tablolari skorla
    4. decide_table_mode    -> margin gate (single/multi)
    5. score_columns        -> secili tablolar icinde kolonlari skorla
    6. NormalizeAndEmbedResponse -> hepsini paketle

Hem FastAPI endpoint'i (`app/main.py:normalize_and_embed`) hem de CLI
scriptleri (`scripts/run_tests.py`, `scripts/evaluate.py`) bu tek giris
noktasindan gecer.
"""

from typing import List, Tuple

from app.models import NormalizeAndEmbedResponse
from app.services.embedding import embed_text
from app.services.normalizasyon import normalize_query
from app.services.retrieval import (
    get_schema_item_counts,
    score_columns,
    score_tables,
)


# Margin gate esigi. Top-1 ve Top-2 tablo skor farki bu esigin altindaysa
# sorguyu "iki tabloyu da ilgilendiriyor" sayariz. 0.30 degeri 348 sorudaki
# gold set uzerinde yapilan sweep sonucu secildi; detay data/EVAL_REPORT.md.
MARGIN_GATE_THRESHOLD = 0.30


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

    top_columns = score_columns(
        normalized_query=normalized,
        top_k_columns=total_columns,
        top_table_names=selected_tables,
        top_table_name=effective_top_table_name,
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
    )
