"""Thin FastAPI routes delegating all business logic to service modules."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.config import Settings
from app.repositories.category_repo import CategoryRepository
from app.repositories.ticket_repo import TicketRepository
from app.repositories.vector_repo import VectorRepository
from app.schemas import (
    CategoryDetail,
    CategorySummary,
    ClassifyRequest,
    ClassifyResponse,
    HealthResponse,
    SearchResponse,
    TicketDetail,
)
from app.services.classify_service import ClassifyService
from app.services.embedding_service import EmbedderProtocol
from app.services.search_service import SearchService


@dataclass
class AppContainer:
    settings: Settings
    ticket_repo: TicketRepository
    vector_repo: VectorRepository
    category_repo: CategoryRepository
    embedder: EmbedderProtocol
    search_service: SearchService
    classify_service: ClassifyService


def get_container(request: Request) -> AppContainer:
    container: AppContainer | None = getattr(request.app.state, "container", None)
    if container is None:
        raise HTTPException(status_code=503, detail="Knowledge base container is not initialized.")
    return container


router = APIRouter(prefix="/api/v1", tags=["AMS Knowledge Platform"])


@router.get("/health", response_model=HealthResponse, summary="Service health and index metadata")
def health(container: AppContainer = Depends(get_container)) -> HealthResponse:
    meta_model = container.vector_repo.meta.get("embedding_model") or container.embedder.model_name
    return HealthResponse(
        status="ok",
        version=container.settings.version,
        ticket_count=container.ticket_repo.count_tickets(),
        embedding_model=str(meta_model),
    )


@router.get("/search", response_model=SearchResponse, summary="Hybrid BM25 + Vector RRF search")
def search_tickets(
    q: str = Query(..., min_length=1, description="Symptom search query"),
    limit: int = Query(10, ge=1, le=50, description="Maximum tickets to return"),
    category: str | None = Query(None, description="Optional category ID filter"),
    container: AppContainer = Depends(get_container),
) -> SearchResponse:
    cleaned_q = q.strip()
    if not cleaned_q:
        raise HTTPException(status_code=422, detail="Query parameter 'q' must not be whitespace only.")

    cleaned_cat = category.strip() if category and category.strip() else None
    if cleaned_cat and not container.category_repo.exists(cleaned_cat):
        raise HTTPException(status_code=404, detail=f"Unknown category '{cleaned_cat}'.")

    return container.search_service.search(query=cleaned_q, limit=limit, category=cleaned_cat)


@router.get("/tickets/{ticket_id}", response_model=TicketDetail, summary="Get full ticket details by ID")
def get_ticket(
    ticket_id: str,
    container: AppContainer = Depends(get_container),
) -> TicketDetail:
    ticket = container.ticket_repo.get_by_id(ticket_id.strip())
    if not ticket:
        raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")
    return TicketDetail(**ticket)


@router.get("/categories", response_model=list[CategorySummary], summary="List all categories with ticket counts")
def list_categories(
    container: AppContainer = Depends(get_container),
) -> list[CategorySummary]:
    counts = container.ticket_repo.count_by_category()
    return [
        CategorySummary(
            id=cat["id"],
            name=cat["name"],
            description=cat["description"],
            suggested_skill=cat["suggested_skill"],
            ticket_count=counts.get(cat["id"], 0),
        )
        for cat in container.category_repo.list_all()
    ]


@router.get("/categories/{category_id}", response_model=CategoryDetail, summary="Get category taxonomy details")
def get_category(
    category_id: str,
    container: AppContainer = Depends(get_container),
) -> CategoryDetail:
    cat = container.category_repo.get_by_id(category_id.strip())
    if not cat:
        raise HTTPException(status_code=404, detail=f"Category '{category_id}' not found.")
    counts = container.ticket_repo.count_by_category()
    return CategoryDetail(
        id=cat["id"],
        name=cat["name"],
        description=cat["description"],
        keywords=cat["keywords"],
        suggested_skill=cat["suggested_skill"],
        subcategories=cat["subcategories"],
        ticket_count=counts.get(cat["id"], 0),
    )


@router.post("/classify", response_model=ClassifyResponse, summary="Classify a new ticket by symptoms")
def classify_ticket(
    payload: ClassifyRequest,
    container: AppContainer = Depends(get_container),
) -> ClassifyResponse:
    return container.classify_service.classify(title=payload.title, description=payload.description)
