"""
FastAPI uygulamasi.

Uclar:
  GET  /                       -> "API ayakta" mesaji
  GET  /health                 -> health check
  POST /normalize-and-embed    -> Asil endpoint. Sorguyu alir, normalize +
                                  embed + retrieval + gate pipeline'indan
                                  gecirir, NormalizeAndEmbedResponse doner.

Not: normalize_and_embed() fonksiyonu hem HTTP endpoint'i hem de normal
bir Python fonksiyonu. scripts/ icindeki CLI araclar bunu uvicorn'suz,
dogrudan import edip cagiriyor (daha hizli ve daha az bagimlilik).
"""

from fastapi import Body, FastAPI, HTTPException
from typing import Dict, List, Tuple
import os
from uuid import uuid4

from dotenv import load_dotenv
import uvicorn

from app.models import (
    NormalizeAndEmbedResponse,
    NormalizeRequest,
    QAGetResponse,
    QASetRequest,
    QASetResponse,
)
from app.services.normalizasyon import normalize_query
from app.services.sorgu_hatti import run_query_pipeline
from app.services.retrieval import (
    load_schema_index,
    score_columns,
    score_tables,
    warm_schema_index,
)
from scripts.sql_pipeline import _generate_filters

load_dotenv()


app = FastAPI(
    title="Query Normalization API",
    description=(
        "Kotu yazilmis Turkce sorulari normalize eder, embedding uretir ve "
        "schema uzerinden top-k ilgili tablo/kolon onerisi doner."
    ),
    version="1.0.0",
)

_QA_STORE: Dict[str, QASetResponse] = {}


def _enrich_targets_with_scores(
    normalized_query: str, targets: List[dict]
) -> Tuple[List[dict], List[dict], List[dict]]:
    """
    QA targets listesine table_score + column_score alanlarini ekler.
    Skorlar retrieval katmanindan alinip target table/column ile eslestirilir.
    """
    idx = load_schema_index()
    all_table_count = max(1, len(idx.get("tables", [])))
    all_column_count = max(1, len(idx.get("columns", [])))

    table_scored, top_table_names, top_table_name = score_tables(
        normalized_query=normalized_query,
        top_k_tables=all_table_count,
    )
    column_scored = score_columns(
        normalized_query=normalized_query,
        top_k_columns=all_column_count,
        top_table_names=top_table_names,
        top_table_name=top_table_name,
    )
    top_tables = [
        {"name": str(x["name"]), "score": float(x["score"])} for x in table_scored[:3]
    ]
    top_columns = [
        {
            "table": str(x["table"]),
            "column": str(x["column"]),
            "type": str(x["type"]),
            "score": float(x["score"]),
        }
        for x in column_scored[:5]
    ]

    table_score_map = {str(x["name"]): float(x["score"]) for x in table_scored}
    column_score_map = {
        (str(x["table"]), str(x["column"])): float(x["score"]) for x in column_scored
    }

    out: List[dict] = []
    for t in targets:
        rec = dict(t)
        table_name = str(rec.get("table", ""))
        column_name = str(rec.get("column", ""))
        rec["table_score"] = table_score_map.get(table_name, 0.0)
        rec["column_score"] = column_score_map.get((table_name, column_name), 0.0)
        out.append(rec)
    return out, top_tables, top_columns


@app.on_event("startup")
def startup_warm_cache() -> None:
    """
    Servis ayaga kalkarken schema embedding'lerini onceden hesapla/yukle.
    Ilk gelen istegin gecikmesi (~30 sn) yerine sunucu acilirken olur.
    """
    warm_schema_index(force_rebuild=False)


@app.get("/")
def root() -> Dict[str, str]:
    return {
        "message": "API ayakta. Swagger icin /docs, health icin /health",
    }


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/normalize-and-embed",
    response_model=NormalizeAndEmbedResponse,
    tags=["normalize"],
    summary="Soru normalize et + embedding + top-k kolon sec",
    description=(
        "Girilen soruyu normalize eder, embedding olusturur ve schema icinden "
        "en alakali tablo/kolonlari skorlayarak dondurur."
    ),
    responses={
        200: {
            "description": "Basarili normalize/embedding sonucu",
            "content": {
                "application/json": {
                    "example": {
                        "original_query": "bakumı yapılan varliklarimi listel",
                        "normalized_query": "bakimi yapilan varliklarimi listele",
                        "provider": "local",
                        "model": "hash-v1",
                        "embedding": [0.0, 0.12, -0.08],
                        "top_tables": [
                            {"name": "Bakimlar", "score": 0.63},
                            {"name": "Varliklar", "score": 0.58},
                        ],
                        "top_columns": [
                            {
                                "table": "Bakimlar",
                                "column": "BakimTarihi",
                                "type": "timestamptz",
                                "score": 0.71,
                            },
                            {
                                "table": "Bakimlar",
                                "column": "BakimTipiAdi",
                                "type": "text",
                                "score": 0.67,
                            },
                        ],
                    }
                }
            },
        }
    },
)
def normalize_and_embed(
    payload: NormalizeRequest = Body(
        ...,
        examples={
            "ornek_1": {
                "summary": "Yazim hatali sorgu",
                "value": {"query": "ruhsat muayene gecerlilk tarhii ne zman"},
            },
            "ornek_2": {
                "summary": "Tapu sorgusu",
                "value": {"query": "tapu ada prsel mahale bilgisi"},
            },
            "ornek_3": {
                "summary": "Vergi sorgusu",
                "value": {"query": "vergi kurumu belediye olanlari getir"},
            },
        },
    )
) -> NormalizeAndEmbedResponse:
    """
    Tek satir: tum pipeline'a delege et.
    Detay icin: app.services.sorgu_hatti.run_query_pipeline.
    """
    return run_query_pipeline(payload.query)


@app.post(
    "/qa/set",
    response_model=QASetResponse,
    tags=["qa"],
    summary="Soru set et ve targets cikar",
    description=(
        "Soru metnini normalize eder, secilen kaynakla (varsayilan: llm) filter "
        "targets listesi uretir ve bir ID ile saklar. Prompt kurallari: "
        "scripts/sql_pipeline.py icindeki _ollama_prompt fonksiyonunda."
    ),
)
def qa_set(
    payload: QASetRequest = Body(
        ...,
        examples={
            "ornek_1": {
                "summary": "Ilce + ada + parsel",
                "value": {
                    "query": "cankaya ilcesindeki 100 ada 15 parseldeki varliklarim",
                    "source": "llm",
                    "debug": False,
                },
            }
        },
    )
) -> QASetResponse:
    src = payload.source.strip().lower()
    if src not in {"llm", "mock", "retrieval"}:
        raise HTTPException(status_code=400, detail="source: llm | mock | retrieval olmalı")

    normalized = normalize_query(payload.query)
    targets = _generate_filters(normalized, source=src, debug=payload.debug)
    targets, top_tables, top_columns = _enrich_targets_with_scores(normalized, targets)

    rec_id = str(uuid4())
    response = QASetResponse(
        id=rec_id,
        query=payload.query,
        normalized_query=normalized,
        targets=targets,
        top_tables=top_tables,
        top_columns=top_columns,
    )
    _QA_STORE[rec_id] = response
    return response


@app.get(
    "/qa/get/{item_id}",
    response_model=QAGetResponse,
    tags=["qa"],
    summary="SET edilmis soru-cevabi getir",
)
def qa_get(item_id: str) -> QAGetResponse:
    item = _QA_STORE.get(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Kayıt bulunamadı")
    return QAGetResponse(**item.model_dump())


if __name__ == "__main__":
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port)
