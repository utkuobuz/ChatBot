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

from fastapi import Body, FastAPI
from typing import Dict
import os

from dotenv import load_dotenv
import uvicorn

from app.models import NormalizeAndEmbedResponse, NormalizeRequest
from app.services.sorgu_hatti import run_query_pipeline
from app.services.retrieval import warm_schema_index

load_dotenv()


app = FastAPI(
    title="Query Normalization API",
    description=(
        "Kotu yazilmis Turkce sorulari normalize eder, embedding uretir ve "
        "schema uzerinden top-k ilgili tablo/kolon onerisi doner."
    ),
    version="1.0.0",
)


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


if __name__ == "__main__":
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port)
