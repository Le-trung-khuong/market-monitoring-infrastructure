from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.services.price_analysis import parse_comparison_window


class AlertRuleCreate(BaseModel):
    item_code: str | None = Field(default=None, max_length=64)
    direction: Literal["UP", "DOWN", "BOTH"]
    threshold_pct: Decimal = Field(..., gt=Decimal("0"), le=Decimal("1000"))
    comparison_window: str = Field(default="previous", min_length=2, max_length=32)
    cooldown_seconds: int = Field(default=300, ge=0, le=86400)
    enabled: bool = True

    @field_validator("comparison_window")
    @classmethod
    def check_window_format(cls, v: str) -> str:
        parse_comparison_window(v)
        return v.strip().lower()


class AlertRuleOut(BaseModel):
    id: int
    item_code: str | None
    direction: str
    threshold_pct: str
    comparison_window: str
    cooldown_seconds: int
    enabled: bool


class AlertOut(BaseModel):
    id: int
    rule_id: int
    item_code: str
    old_sell_price: str
    new_sell_price: str
    change_percent: float
    created_at: datetime
    status: str