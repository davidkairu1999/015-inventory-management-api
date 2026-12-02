"""Application factory for local inventory management."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Query

from .database import Database
from .http_support import error_response, install_handlers
from .models import (
    MAX_ID,
    ErrorResponse,
    Health,
    Movement,
    MovementCreate,
    NoQuery,
    Page,
    Pagination,
    Product,
    ProductCreate,
    ProductPatch,
)
from .service import InventoryError, InventoryService, utcnow

ProductId = Annotated[int, Path(ge=1, le=MAX_ID)]
PageQuery = Annotated[Pagination, Query()]


def no_query_parameters(query: Annotated[NoQuery, Query()]) -> None:
    """Reject unsupported query parameters through the safe validation handler."""


def create_app(
    database_path: str | FilePath,
    *,
    clock: Callable[[], datetime] = utcnow,
) -> FastAPI:
    database = Database(database_path)
    service = InventoryService(database, clock=clock)
    app = FastAPI(
        title="Project 015 — Inventory Management API",
        version="1.0.0",
        description="Local stock quantities and immutable API movement history.",
        responses={
            status: {"model": ErrorResponse}
            for status in (404, 409, 413, 422, 500, 503)
        },
    )
    app.state.database = database
    app.state.service = service
    install_handlers(app)
    no_query = [Depends(no_query_parameters)]

    @app.exception_handler(InventoryError)
    async def inventory_error(request, error):
        return error_response(
            error.status_code,
            {404: "not_found", 409: "conflict"}[error.status_code],
            error.message,
        )

    @app.get("/health", response_model=Health, dependencies=no_query)
    def health():
        with database.connection() as connection:
            connection.execute("SELECT 1")
        return {"status": "ok"}

    @app.post(
        "/products", response_model=Product, status_code=201, dependencies=no_query
    )
    def create_product(data: ProductCreate):
        return service.create_product(data)

    @app.get("/products", response_model=Page[Product])
    def list_products(query: PageQuery):
        return service.list_products(query)

    @app.get("/products/{product_id}", response_model=Product, dependencies=no_query)
    def get_product(product_id: ProductId):
        return service.get_product(product_id)

    @app.patch("/products/{product_id}", response_model=Product, dependencies=no_query)
    def rename_product(product_id: ProductId, data: ProductPatch):
        return service.rename_product(product_id, data)

    @app.post(
        "/products/{product_id}/movements",
        response_model=Movement,
        status_code=201,
        dependencies=no_query,
    )
    def record_movement(product_id: ProductId, data: MovementCreate):
        return service.record_movement(product_id, data)

    @app.get("/products/{product_id}/movements", response_model=Page[Movement])
    def list_movements(product_id: ProductId, query: PageQuery):
        return service.list_movements(product_id, query)

    return app
