"""Bounded inventory inputs and public response contracts."""

import re
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    field_validator,
)

MAX_QUANTITY = 2**31 - 1
MAX_ID = 2**63 - 1


def clean_text(value):
    if not isinstance(value, str) or not value.isprintable():
        raise ValueError("Text must contain printable characters.")
    return value.strip()


def normalize_sku(value):
    if not isinstance(value, str) or not value.isascii() or not value.isprintable():
        raise ValueError("SKU must contain printable ASCII characters.")
    value = value.strip().upper()
    if re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,31}", value) is None:
        raise ValueError("SKU must use the supported letters, digits and separators.")
    return value


def nonzero_adjustment(value: int) -> int:
    if value == 0:
        raise ValueError("Stock adjustments must be nonzero.")
    return value


Name = Annotated[str, BeforeValidator(clean_text), Field(min_length=1, max_length=200)]
SKU = Annotated[str, BeforeValidator(normalize_sku)]
Quantity = Annotated[StrictInt, Field(ge=0, le=MAX_QUANTITY)]
Identifier = Annotated[StrictInt, Field(ge=1, le=MAX_ID)]
Adjustment = Annotated[
    StrictInt,
    Field(ge=-MAX_QUANTITY, le=MAX_QUANTITY),
    AfterValidator(nonzero_adjustment),
]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoQuery(APIModel):
    """Single-resource and mutation endpoints accept no query parameters."""


class Pagination(APIModel):
    limit: Annotated[int, Field(ge=1, le=100)] = 20
    offset: Annotated[int, Field(ge=0, le=10000)] = 0


class ProductCreate(APIModel):
    sku: SKU
    name: Name
    quantity: Quantity = 0


class ProductPatch(APIModel):
    name: Name


class MovementCreate(APIModel):
    adjustment: Adjustment
    reason: Name


class Timestamped(APIModel):
    created_at: AwareDatetime

    @field_validator("created_at")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        return value.astimezone(UTC)


class Product(Timestamped):
    id: Identifier
    sku: SKU
    name: Name
    quantity: Quantity


class Movement(Timestamped):
    id: Identifier
    product_id: Identifier
    adjustment: Adjustment
    reason: Name
    resulting_quantity: Quantity


class Page[Item](APIModel):
    items: list[Item]
    total: Annotated[StrictInt, Field(ge=0)]
    limit: Annotated[StrictInt, Field(ge=1, le=100)]
    offset: Annotated[StrictInt, Field(ge=0, le=10000)]


class Health(APIModel):
    status: Literal["ok"]


class ErrorDetail(APIModel):
    code: str
    message: str


class ErrorResponse(APIModel):
    error: ErrorDetail
