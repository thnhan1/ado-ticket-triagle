"""FastAPI application entrypoint for local AMS Knowledge Platform."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import AppContainer, router
from app.config import Settings, get_settings
from app.repositories.category_repo import CategoryRepository
from app.repositories.ticket_repo import TicketRepository
from app.repositories.vector_repo import VectorRepository
from app.services.classify_service import ClassifyService
from app.services.embedding_service import EmbedderProtocol, FastEmbedService
from app.services.search_service import SearchService


def build_container(
    settings: Settings | None = None,
    embedder: EmbedderProtocol | None = None,
) -> AppContainer:
    """Wire repositories and services into a single dependency container."""
    cfg = settings or get_settings()
    category_repo = CategoryRepository(cfg.categories_path)
    ticket_repo = TicketRepository(cfg.db_path, synonym_groups=cfg.synonym_groups)
    vector_repo = VectorRepository(cfg.embeddings_path, cfg.ids_path, cfg.meta_path)
    active_embedder = embedder or FastEmbedService(
        model_name=cfg.embedding_model,
        cache_dir=cfg.embedding_cache_dir,
    )
    search_service = SearchService(
        ticket_repo=ticket_repo,
        vector_repo=vector_repo,
        embedder=active_embedder,
        settings=cfg,
    )
    classify_service = ClassifyService(
        search_service=search_service,
        category_repo=category_repo,
        settings=cfg,
    )
    return AppContainer(
        settings=cfg,
        ticket_repo=ticket_repo,
        vector_repo=vector_repo,
        category_repo=category_repo,
        embedder=active_embedder,
        search_service=search_service,
        classify_service=classify_service,
    )


def create_app(
    settings: Settings | None = None,
    embedder: EmbedderProtocol | None = None,
) -> FastAPI:
    """Application factory supporting custom settings/embedder for testing."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if getattr(application.state, "container", None) is None:
            application.state.container = build_container(settings=cfg, embedder=embedder)
        yield

    application = FastAPI(
        title="AMS Knowledge Platform (Local MVP)",
        description=(
            "Local zero-cost hybrid search (BM25 + ONNX Cosine + RRF) and ticket classification "
            "API for AEM / Adobe Managed Services."
        ),
        version=cfg.version,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(router)
    return application


app = create_app()
