from __future__ import annotations

from typing import Any

from sources.base import BaseSource, SourceSchemaError


class GoldApiSource(BaseSource):
    """Adapter for https://api.gold-api.com/price/XAU."""

    source_id = "gold-api"
    _REQUIRED_KEYS = ("symbol", "price", "currency", "updatedAt")

    def parse_payload(self, payload: Any) -> list[dict[str, Any]]:
        if not isinstance(payload, dict):
            raise SourceSchemaError("gold-api root payload must be a JSON object")

        missing = [key for key in self._REQUIRED_KEYS if key not in payload]
        if missing:
            raise SourceSchemaError(
                f"gold-api payload missing required keys: {', '.join(missing)}"
            )

        symbol = str(payload.get("symbol") or "").strip().upper()
        if symbol != "XAU":
            raise SourceSchemaError(f"gold-api unexpected symbol: {payload.get('symbol')!r}")

        return [
            {
                "raw_key": "XAU",
                "item_code": "XAU_USD_SPOT",
                "item_name": "Vàng thế giới Spot",
                "market": "GLOBAL",
                "buy_price": None,
                "sell_price": payload.get("price"),
                "currency": payload.get("currency"),
                "unit": "oz",
                "source": self.source_id,
                "observed_at": payload.get("updatedAt"),
            }
        ]
