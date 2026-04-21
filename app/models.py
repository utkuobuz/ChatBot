from pydantic import BaseModel, Field
from typing import List


class NormalizeRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User question in Turkish")


class ScoredTable(BaseModel):
    name: str
    score: float


class ScoredColumn(BaseModel):
    table: str
    column: str
    type: str
    score: float


class NormalizeAndEmbedResponse(BaseModel):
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
