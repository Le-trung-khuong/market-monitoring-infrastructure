from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from schemas.price_record import PriceValidationError, parse_utc_iso8601
from sources.base import BaseSource, SourceSchemaError


@dataclass(frozen=True)
class VangTodaySpec:
    item_code: str
    item_name: str
    market: str
    unit: str


# Domestic bullion mappings whose unit on vang.today is confirmed VND/luong (tael).
VANG_TODAY_MAPPING: dict[str, VangTodaySpec] = {
    "SJL1L10": VangTodaySpec(
        item_code="SJC_1L",
        item_name="Vàng miếng SJC 1 lượng",
        market="VN-ALL",
        unit="luong",
    ),
    "DOHNL": VangTodaySpec(
        item_code="DOJI_1L",
        item_name="Vàng miếng DOJI Hà Nội 1 lượng",
        market="VN-HN",
        unit="luong",
    ),
    "DOHCML": VangTodaySpec(
        item_code="DOJI_1L",
        item_name="Vàng miếng DOJI TP.HCM 1 lượng",
        market="VN-HCM",
        unit="luong",
    ),
    "PQHNVM": VangTodaySpec(
        item_code="PNJ_1L",
        item_name="Vàng miếng PNJ Hà Nội 1 lượng",
        market="VN-HN",
        unit="luong",
    ),
}


class VangTodaySource(BaseSource):
    """Adapter for https://www.vang.today/api/prices."""

    source_id = "vang-today"

    def parse_payload(self, payload: Any) -> list[dict[str, Any]]:
        if not isinstance(payload, dict):
            raise SourceSchemaError("vang-today root payload must be a JSON object")

        if payload.get("success") is not True:
            raise SourceSchemaError(
                f"vang-today returned non-success status: {payload.get('success')!r}"
            )

        raw_ts = payload.get("timestamp")
        try:
            observed_at = parse_utc_iso8601(raw_ts, field_name="observed_at")
        except PriceValidationError as exc:
            raise SourceSchemaError(f"vang-today missing/invalid timestamp: {exc}") from exc

        prices = payload.get("prices")
        if not isinstance(prices, dict) or not prices:
            raise SourceSchemaError("vang-today 'prices' must be a non-empty JSON object")

        records: list[dict[str, Any]] = []
        for raw_key, spec in VANG_TODAY_MAPPING.items():
            if raw_key not in prices:
                continue
            entry = prices[raw_key]
            if not isinstance(entry, dict):
                raise SourceSchemaError(
                    f"vang-today entry '{raw_key}' must be a JSON object, got {type(entry).__name__}"
                )
            records.append(
                {
                    "raw_key": raw_key,
                    "item_code": spec.item_code,
                    "item_name": spec.item_name,
                    "market": spec.market,
                    "buy_price": entry.get("buy"),
                    "sell_price": entry.get("sell"),
                    "currency": entry.get("currency"),
                    "unit": spec.unit,
                    "source": self.source_id,
                    "observed_at": observed_at,
                }
            )

        if not records:
            raise SourceSchemaError(
                "vang-today 'prices' contained none of the expected product keys"
            )

        return records
