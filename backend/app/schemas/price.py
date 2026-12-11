from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, Field, field_validator


def _parse_strict_positive_decimal(value: Any, field_name: str) -> Decimal:
    # Từ chối kiểu float thô của JSON để tránh sai số dấu phẩy động
    if isinstance(value, float) or isinstance(value, bool):
        raise ValueError(f"{field_name} must be a decimal string or integer, float is not allowed")
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field_name} must be a valid decimal number")
    if not dec.is_finite() or dec <= 0:
        raise ValueError(f"{field_name} must be greater than 0")
    return dec


class PriceIngestItem(BaseModel):
    item_code: str = Field(..., min_length=1, max_length=64)
    item_name: str | None = Field(default=None, max_length=255)
    market: str = Field(..., min_length=1, max_length=32)
    buy_price: Decimal | None = None
    sell_price: Decimal
    currency: str = Field(..., min_length=1, max_length=16)
    unit: str = Field(..., min_length=1, max_length=32)
    source: str = Field(..., min_length=1, max_length=64)
    observed_at: datetime
    collected_at: datetime

    @field_validator("item_code", "market", "currency", "unit", "source")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, v: str) -> str:
        allowed = {"VND", "USD"}
        upper_v = v.upper()
        if upper_v not in allowed:
            raise ValueError(f"Unsupported currency '{v}'. Allowed: {sorted(allowed)}")
        return upper_v

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, v: str) -> str:
        allowed = {"luong", "chi", "oz"}
        lower_v = v.lower()
        if lower_v not in allowed:
            raise ValueError(f"Unsupported unit '{v}'. Allowed: {sorted(allowed)}")
        return lower_v

    @field_validator("sell_price", mode="before")
    @classmethod
    def validate_sell_price(cls, v: Any) -> Decimal:
        if v is None:
            raise ValueError("sell_price is required")
        return _parse_strict_positive_decimal(v, "sell_price")

    @field_validator("buy_price", mode="before")
    @classmethod
    def validate_buy_price(cls, v: Any) -> Decimal | None:
        if v is None:
            return None
        return _parse_strict_positive_decimal(v, "buy_price")

    @field_validator("observed_at", "collected_at")
    @classmethod
    def validate_utc_timestamp(cls, v: datetime) -> datetime:
        if v.tzinfo is None or v.tzinfo.utcoffset(v) is None:
            raise ValueError("Timestamp must include timezone (UTC ISO-8601, e.g. 2026-12-05T06:00:00Z)")
        return v.astimezone(timezone.utc)


class BatchIngestRequest(BaseModel):
    batch_id: str = Field(..., min_length=1, max_length=128)
    items: list[dict[str, Any]] = Field(..., min_length=1)


class RejectedItemDetail(BaseModel):
    index: int
    item_code: str | None = None
    errors: list[dict[str, str]]


class BatchIngestResponse(BaseModel):
    batch_id: str
    total_received: int
    accepted: int
    duplicate: int
    rejected: int
    rejected_details: list[RejectedItemDetail] = []


class LatestPriceOut(BaseModel):
    item_code: str
    item_name: str
    market: str
    buy_price: str | None
    sell_price: str
    spread: str | None
    currency: str
    unit: str
    source: str
    timestamp: datetime
    change_percent: float | None = None  # Sẽ được tính ở Bước 4


class PriceHistoryPoint(BaseModel):
    timestamp: datetime
    buy_price: str | None
    sell_price: str
    currency: str
    unit: str


class MarketSummaryOut(BaseModel):
    market: str
    category: str
    item_count: int