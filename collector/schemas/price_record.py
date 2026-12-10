from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

ALLOWED_MARKETS = frozenset({"VN-HCM", "VN-HN", "VN-DN", "VN-ALL", "GLOBAL"})
ALLOWED_CURRENCIES = frozenset({"VND", "USD"})
ALLOWED_UNITS = frozenset({"oz", "luong", "chi"})

ITEM_SPEC_MAP: dict[str, dict[str, Any]] = {
    "XAU_USD_SPOT": {
        "currency": "USD",
        "unit": "oz",
        "markets": frozenset({"GLOBAL"}),
    },
    "SJC_1L": {
        "currency": "VND",
        "unit": "luong",
        "markets": frozenset({"VN-HCM", "VN-HN", "VN-DN", "VN-ALL"}),
    },
    "DOJI_1L": {
        "currency": "VND",
        "unit": "luong",
        "markets": frozenset({"VN-HCM", "VN-HN", "VN-DN", "VN-ALL"}),
    },
    "PNJ_1L": {
        "currency": "VND",
        "unit": "luong",
        "markets": frozenset({"VN-HCM", "VN-HN", "VN-DN", "VN-ALL"}),
    },
    "SJC_1C": {
        "currency": "VND",
        "unit": "chi",
        "markets": frozenset({"VN-HCM", "VN-HN", "VN-DN", "VN-ALL"}),
    },
    "BTMC_NHAN_1C": {
        "currency": "VND",
        "unit": "chi",
        "markets": frozenset({"VN-HCM", "VN-HN", "VN-DN", "VN-ALL"}),
    },
}

_TWO_DECIMALS = Decimal("0.01")
_ZERO = Decimal("0.00")


class PriceValidationError(ValueError):
    """Raised when a raw price record cannot satisfy the ingest contract."""

    def __init__(self, reason: str, detail: str) -> None:
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}")


def format_utc_iso8601(dt: datetime) -> str:
    """Format an aware datetime as UTC ISO-8601 with trailing 'Z'."""
    if dt.tzinfo is None:
        raise PriceValidationError("naive_timestamp", "Timestamp must include timezone")
    utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc_iso8601(value: Any, *, field_name: str = "timestamp") -> str:
    """Parse Unix epoch seconds/ms or timezone-aware ISO-8601 string into UTC '...Z'."""
    if value is None or isinstance(value, bool):
        raise PriceValidationError(
            f"invalid_{field_name}", f"{field_name} is missing or boolean"
        )

    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)) or value <= 0:
            raise PriceValidationError(
                f"invalid_{field_name}", f"{field_name} numeric timestamp invalid: {value!r}"
            )
        epoch_seconds = float(value) / 1000.0 if abs(value) >= 1_000_000_000_000 else float(value)
        try:
            dt = datetime.fromtimestamp(epoch_seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError) as exc:
            raise PriceValidationError(
                f"invalid_{field_name}", f"{field_name} epoch out of range: {value!r}"
            ) from exc
        return format_utc_iso8601(dt)

    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise PriceValidationError(f"invalid_{field_name}", f"{field_name} is empty")
        # Python 3.10 datetime.fromisoformat does not accept trailing 'Z'
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise PriceValidationError(
                f"invalid_{field_name}", f"Unparseable {field_name}: {value!r}"
            ) from exc
        if dt.tzinfo is None:
            raise PriceValidationError(
                f"invalid_{field_name}", f"{field_name} must include timezone offset or Z"
            )
        return format_utc_iso8601(dt)

    raise PriceValidationError(
        f"invalid_{field_name}", f"Unsupported type for {field_name}: {type(value).__name__}"
    )


def format_positive_decimal(
    value: Any,
    *,
    field_name: str = "price",
    allow_none: bool = False,
) -> str | None:
    """Format numeric/string value as positive 2-decimal string without separators."""
    if value is None:
        if allow_none:
            return None
        raise PriceValidationError(f"missing_{field_name}", f"{field_name} is required")

    if isinstance(value, bool):
        raise PriceValidationError(f"invalid_{field_name}", f"{field_name} cannot be boolean")

    if isinstance(value, float) and not math.isfinite(value):
        raise PriceValidationError(f"invalid_{field_name}", f"{field_name} is not finite")

    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise PriceValidationError(f"invalid_{field_name}", f"{field_name} is empty")
        if "," in text or any(ch.isspace() for ch in text):
            raise PriceValidationError(
                f"invalid_{field_name}",
                f"{field_name} contains disallowed separator/whitespace: {value!r}",
            )
        raw_str = text
    elif isinstance(value, (int, float, Decimal)):
        raw_str = str(value)
    else:
        raise PriceValidationError(
            f"invalid_{field_name}",
            f"Unsupported type for {field_name}: {type(value).__name__}",
        )

    try:
        dec = Decimal(raw_str)
    except InvalidOperation as exc:
        raise PriceValidationError(
            f"invalid_{field_name}", f"Invalid decimal for {field_name}: {value!r}"
        ) from exc

    if not dec.is_finite() or dec <= 0:
        raise PriceValidationError(
            f"non_positive_{field_name}", f"{field_name} must be > 0, got {value!r}"
        )

    quantized = dec.quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)
    if quantized <= _ZERO:
        raise PriceValidationError(
            f"non_positive_{field_name}", f"{field_name} rounds to <= 0: {value!r}"
        )
    return f"{quantized:.2f}"


def generate_batch_id(at: datetime | None = None) -> str:
    """Generate batch_YYYYMMDD_HHMMSS identifier in UTC."""
    ts = at.astimezone(timezone.utc) if at is not None else datetime.now(timezone.utc)
    return ts.strftime("batch_%Y%m%d_%H%M%S")


@dataclass(frozen=True)
class PriceRecord:
    """Validated market price record matching POST /api/v1/internal/prices."""

    item_code: str
    item_name: str
    market: str
    buy_price: str | None
    sell_price: str
    currency: str
    unit: str
    source: str
    observed_at: str
    collected_at: str

    @property
    def dedupe_key(self) -> tuple[str, str, str, str]:
        """Backend idempotency key: source + item_code + market + observed_at."""
        return (self.source, self.item_code, self.market, self.observed_at)

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_code": self.item_code,
            "item_name": self.item_name,
            "market": self.market,
            "buy_price": self.buy_price,
            "sell_price": self.sell_price,
            "currency": self.currency,
            "unit": self.unit,
            "source": self.source,
            "observed_at": self.observed_at,
            "collected_at": self.collected_at,
        }

    @classmethod
    def from_raw(
        cls,
        raw: dict[str, Any],
        *,
        collected_at: str,
        force_source: str | None = None,
    ) -> "PriceRecord":
        if not isinstance(raw, dict):
            raise PriceValidationError("invalid_record_type", "Record must be a mapping")

        item_code = str(raw.get("item_code") or "").strip()
        if item_code not in ITEM_SPEC_MAP:
            raise PriceValidationError("unknown_item_code", f"Unsupported item_code: {item_code!r}")

        item_name = str(raw.get("item_name") or "").strip()
        if not item_name:
            raise PriceValidationError("missing_item_name", "item_name is required")

        market = str(raw.get("market") or "").strip()
        if market not in ALLOWED_MARKETS:
            raise PriceValidationError("invalid_market", f"Unsupported market: {market!r}")

        currency = str(raw.get("currency") or "").strip().upper()
        if currency not in ALLOWED_CURRENCIES:
            raise PriceValidationError("invalid_currency", f"Unsupported currency: {currency!r}")

        unit = str(raw.get("unit") or "").strip().lower()
        if unit not in ALLOWED_UNITS:
            raise PriceValidationError("invalid_unit", f"Unsupported unit: {unit!r}")

        spec = ITEM_SPEC_MAP[item_code]
        if currency != spec["currency"] or unit != spec["unit"]:
            raise PriceValidationError(
                "unit_currency_mismatch",
                f"{item_code} requires {spec['currency']}/{spec['unit']}, got {currency}/{unit}",
            )
        if market not in spec["markets"]:
            raise PriceValidationError(
                "market_mismatch",
                f"{item_code} does not allow market {market!r}",
            )

        source_val = force_source if force_source is not None else raw.get("source")
        source = str(source_val or "").strip()
        if not source:
            raise PriceValidationError("missing_source", "source is required")

        buy_price = format_positive_decimal(
            raw.get("buy_price"), field_name="buy_price", allow_none=True
        )
        sell_price = format_positive_decimal(
            raw.get("sell_price"), field_name="sell_price", allow_none=False
        )
        assert sell_price is not None

        observed_at = parse_utc_iso8601(raw.get("observed_at"), field_name="observed_at")
        validated_collected_at = parse_utc_iso8601(collected_at, field_name="collected_at")

        return cls(
            item_code=item_code,
            item_name=item_name,
            market=market,
            buy_price=buy_price,
            sell_price=sell_price,
            currency=currency,
            unit=unit,
            source=source,
            observed_at=observed_at,
            collected_at=validated_collected_at,
        )


@dataclass(frozen=True)
class QuarantinedRecord:
    """Rejected raw record retained for diagnostics without being sent to Backend."""

    source: str
    reason: str
    detail: str
    raw_record: Any
    quarantined_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "reason": self.reason,
            "detail": self.detail,
            "quarantined_at": self.quarantined_at,
            "raw_record": self.raw_record,
        }


@dataclass(frozen=True)
class IngestBatch:
    """Batch request payload sent to POST /api/v1/internal/prices."""

    batch_id: str
    items: list[PriceRecord]

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "items": [item.to_dict() for item in self.items],
        }
