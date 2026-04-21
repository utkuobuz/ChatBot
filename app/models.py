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
