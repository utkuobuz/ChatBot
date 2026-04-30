"""
Pydantic veri semalari.

- NormalizeRequest            : POST body ({"query": "..."})
- ScoredTable / ScoredColumn  : skorlanmis tablo/kolon kaydi
- NormalizeAndEmbedResponse   : endpoint'in donus tipi
"""

from pydantic import BaseModel, Field
from typing import List


class NormalizeRequest(BaseModel):
    """Kullanicinin POST ettigi tek alanli istek."""

    query: str = Field(..., min_length=1, description="Turkce kullanici sorgusu")


class ScoredTable(BaseModel):
    """Bir tablonun skorlanmis hali."""

    name: str
    score: float


class ScoredColumn(BaseModel):
    """Bir kolonun skorlanmis hali (tip bilgisi dahil)."""

    table: str
    column: str
    type: str
    score: float


class NormalizeAndEmbedResponse(BaseModel):
    """
    Endpoint ve pipeline donus tipi.

    Alanlar:
      original_query    : kullanicinin ham sorgusu
      normalized_query  : yazim duzeltilmis hali
      provider / model  : hangi embedding kaynagi kullanildi
      embedding         : sorgu vektoru
      top_tables        : skora gore tum tablolar (istemci istedigi kadar kesebilir)
      top_columns       : skora gore kolonlar
      table_mode        : margin gate karari
      margin            : top-1 ile top-2 skor farki
      selected_tables   : kolon secimine giren tablolar (gate sonucu)
      column_mode       : kolon margin gate (tek net kolon vs iki kolon yakin)
      column_margin     : top-1 ve top-2 kolon skor farki (ham siralama, kota oncesi)
      selected_columns  : gate'in sectigi 1 veya 2 (table, column, ...) kaydi
    """

    original_query: str
    normalized_query: str
    provider: str
    model: str
    embedding: List[float]
    top_tables: List[ScoredTable]
    top_columns: List[ScoredColumn]
    table_mode: str = Field("single-table", description="'single-table' veya 'multi-table'")
    margin: float = Field(0.0, description="Top-1 ve Top-2 tablo skor farki")
    selected_tables: List[str] = Field(default_factory=list, description="Kolon secimine giren tablolar")
    column_mode: str = Field("single-column", description="'single-column' veya 'multi-column'")
    column_margin: float = Field(
        0.0,
        description="Top-1 ve Top-2 kolon skor farki (quota oncesi); tek-kolon semasinda anlamsiz",
    )
    selected_columns: List[ScoredColumn] = Field(
        default_factory=list,
        description="Kolon gate: birincil kolon(lar), skor siralamasina gore",
    )


class FilterTarget(BaseModel):
    """Soru icinden cikarilan tek filter hedefi."""

    table: str
    column: str
    operator: str
    value: str
    type: str = ""
    table_score: float = 0.0
    column_score: float = 0.0


class QASetRequest(BaseModel):
    """Swagger'dan soru set etmek icin istek modeli."""

    query: str = Field(..., min_length=1, description="Kullanici sorusu")
    source: str = Field(
        default="llm",
        description="Filter uretim kaynagi: llm | mock | retrieval",
    )
    debug: bool = Field(
        default=False,
        description="LLM debug loglarini ac (olasi ham parse bilgisi)",
    )


class QASetResponse(BaseModel):
    """SET sonrasi donus modeli."""

    id: str
    query: str
    normalized_query: str
    targets: List[FilterTarget]
    top_tables: List[ScoredTable] = Field(
        default_factory=list,
        description="Retrieval skoruna gore ilk tablolar (varsayilan: top 3)",
    )
    top_columns: List[ScoredColumn] = Field(
        default_factory=list,
        description="Retrieval skoruna gore ilk kolonlar (varsayilan: top 5)",
    )


class QAGetResponse(QASetResponse):
    """GET ile kayitli soru-cevap donus modeli."""

    pass
