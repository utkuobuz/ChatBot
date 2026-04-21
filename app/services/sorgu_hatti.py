from typing import List, Tuple

from app.models import NormalizeAndEmbedResponse
from app.services.embedding import embed_text
from app.services.normalizasyon import normalize_query
from app.services.retrieval import (
    get_schema_item_counts,
    score_columns,
    score_tables,
)


MARGIN_GATE_THRESHOLD = 0.30


def decide_table_mode(
    top_tables: List[dict],
    threshold: float = MARGIN_GATE_THRESHOLD,
) -> Tuple[str, float, List[str]]:
    """
    Margin gate:
    - Top-1 ile Top-2 tablo arasindaki skor farki threshold'tan buyukse single-table.
    - Aksi halde multi-table; iki tablo da kolon secimine dahil edilir.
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
    normalized = normalize_query(user_query)
    provider, model, embedding = embed_text(normalized)
    total_tables, total_columns = get_schema_item_counts()

    top_tables, _all_table_names, top_table_name = score_tables(
        normalized_query=normalized,
        top_k_tables=total_tables,
    )

    table_mode, margin, selected_tables = decide_table_mode(top_tables)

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
