"""Pydantic request and response schemas for AMS Knowledge Platform REST API."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class SearchResultItem(BaseModel):
    ticket_id: str
    title: str
    category: str
    subcategory: str | None = None
    root_cause: str
    workaround: str | None = None
    resolution: str
    completed_solution: str | None = None
    score: float
    ticket_url: str | None = None
    ticket_links: list[str] = Field(default_factory=list)
    related_tickets: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    category: str | None = None
    count: int
    results: list[SearchResultItem]


class TicketDetail(BaseModel):
    ticket_id: str
    type: str | None = None
    title: str
    description: str
    category: str
    subcategory: str | None = None
    root_cause: str
    workaround: str | None = None
    resolution: str
    completed_solution: str | None = None
    created: str | None = None
    ticket_url: str | None = None
    ticket_links: list[str] = Field(default_factory=list)
    related_tickets: list[str] = Field(default_factory=list)


class CategorySummary(BaseModel):
    id: str
    name: str
    description: str
    suggested_skill: str
    ticket_count: int


class CategoryDetail(BaseModel):
    id: str
    name: str
    description: str
    keywords: list[str]
    suggested_skill: str
    subcategories: list[str]
    ticket_count: int


class ClassifyRequest(BaseModel):
    title: str = Field(..., description="Short summary or title of the incoming ticket")
    description: str = Field(..., description="Symptom details, logs, or reproduction steps")

    @field_validator("title", "description")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class AlternativeCategory(BaseModel):
    category: str
    suggested_skill: str
    confidence: float


class EvidenceTicket(BaseModel):
    ticket_id: str
    title: str
    category: str
    subcategory: str | None = None
    score: float
    similarity: float
    ticket_url: str | None = None
    ticket_links: list[str] = Field(default_factory=list)


class ClassifyResponse(BaseModel):
    category: str
    subcategory: str | None = None
    suggested_skill: str
    confidence: float
    predicted_categories: list[str] = Field(default_factory=list)
    is_multi_label: bool = False
    alternatives: list[AlternativeCategory]
    evidence: list[EvidenceTicket]
    potential_duplicate: bool = False
    duplicate_ticket_id: str | None = None
    requires_human_review: bool
    review_reasons: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    ticket_count: int
    embedding_model: str
