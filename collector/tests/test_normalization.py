from __future__ import annotations

import json
import logging
from pathlib import Path

from config import SensitiveDataFilter
from services.normalize_service import NormalizeService


def test_c5_normalize_valid_records_and_preserve_units(tmp_path: Path) -> None:
    raw_records = [
        {
            "item_code": "SJC_1L",
            "item_name": "Vàng miếng SJC 1 lượng",
            "market": "VN-HCM",
            "buy_price": 84500000,
            "sell_price": 87000000,
            "currency": "VND",
            "unit": "luong",
            "source": "vang-today",
            "observed_at": "2026-12-10T19:30:00+07:00",
        },
        {
            "item_code": "XAU_USD_SPOT",
            "item_name": "Vàng thế giới Spot",
            "market": "GLOBAL",
            "buy_price": None,
            "sell_price": 3781.379883,
            "currency": "USD",
            "unit": "oz",
            "source": "gold-api",
            "observed_at": "2026-12-10T06:58:08Z",
        },
        {
            "item_code": "BTMC_NHAN_1C",
            "item_name": "Nhẫn tròn trơn BTMC 1 chỉ",
            "market": "VN-HN",
            "buy_price": "8450000",
            "sell_price": "8620000.5",
            "currency": "VND",
            "unit": "chi",
            "source": "btmc-sample",
            "observed_at": 1796905803,
        },
    ]

    result = NormalizeService().normalize(
        raw_records,
        collected_at="2026-12-10T12:35:00Z",
        quarantine_dir=tmp_path,
    )

    assert result.fetched_count == 3
    assert result.normalized_count == 3
    assert result.rejected_count == 0
    assert result.quarantine_file is None

    sjc, xau, btmc = result.valid_records
    assert sjc.buy_price == "84500000.00"
    assert sjc.sell_price == "87000000.00"
    assert sjc.currency == "VND"
    assert sjc.unit == "luong"
    assert sjc.observed_at == "2026-12-10T12:30:00Z"

    assert xau.buy_price is None
    assert xau.sell_price == "3781.38"
    assert xau.currency == "USD"
    assert xau.unit == "oz"
    assert xau.market == "GLOBAL"

    assert btmc.buy_price == "8450000.00"
    assert btmc.sell_price == "8620000.50"
    assert btmc.unit == "chi"
    assert btmc.observed_at == "2026-12-10T12:30:03Z"


def test_c5_invalid_records_quarantined_and_not_emitted(tmp_path: Path) -> None:
    raw_records = [
        # Missing sell_price
        {
            "item_code": "SJC_1L",
            "item_name": "Vàng miếng SJC 1 lượng",
            "market": "VN-HCM",
            "buy_price": 84500000,
            "sell_price": None,
            "currency": "VND",
            "unit": "luong",
            "source": "vang-today",
            "observed_at": "2026-12-10T12:30:00Z",
        },
        # Thousands separator disallowed
        {
            "item_code": "SJC_1L",
            "item_name": "Vàng miếng SJC 1 lượng",
            "market": "VN-HCM",
            "buy_price": "84,500,000",
            "sell_price": "87000000.00",
            "currency": "VND",
            "unit": "luong",
            "source": "vang-today",
            "observed_at": "2026-12-10T12:30:00Z",
        },
        # Unit/currency mismatch (attempting USD for SJC_1L)
        {
            "item_code": "SJC_1L",
            "item_name": "Vàng miếng SJC 1 lượng",
            "market": "VN-HCM",
            "buy_price": "3000.00",
            "sell_price": "3100.00",
            "currency": "USD",
            "unit": "luong",
            "source": "vang-today",
            "observed_at": "2026-12-10T12:30:00Z",
        },
        # Naive timestamp without timezone
        {
            "item_code": "XAU_USD_SPOT",
            "item_name": "Vàng thế giới Spot",
            "market": "GLOBAL",
            "buy_price": None,
            "sell_price": "3781.38",
            "currency": "USD",
            "unit": "oz",
            "source": "gold-api",
            "observed_at": "2026-12-10T12:30:00",
        },
        # Non-positive sell price
        {
            "item_code": "XAU_USD_SPOT",
            "item_name": "Vàng thế giới Spot",
            "market": "GLOBAL",
            "buy_price": None,
            "sell_price": -10,
            "currency": "USD",
            "unit": "oz",
            "source": "gold-api",
            "observed_at": "2026-12-10T12:30:00Z",
        },
        # Valid sibling still passes
        {
            "item_code": "XAU_USD_SPOT",
            "item_name": "Vàng thế giới Spot",
            "market": "GLOBAL",
            "buy_price": None,
            "sell_price": "3781.38",
            "currency": "USD",
            "unit": "oz",
            "source": "gold-api",
            "observed_at": "2026-12-10T12:30:00Z",
        },
    ]

    result = NormalizeService().normalize(
        raw_records,
        collected_at="2026-12-10T12:35:00Z",
        quarantine_dir=tmp_path,
    )

    assert result.fetched_count == 6
    assert result.normalized_count == 1
    assert result.rejected_count == 5
    assert result.quarantine_file is not None
    assert result.quarantine_file.is_file()

    reasons = [item.reason for item in result.quarantined_records]
    assert reasons == [
        "missing_sell_price",
        "invalid_buy_price",
        "unit_currency_mismatch",
        "invalid_observed_at",
        "non_positive_sell_price",
    ]
    lines = result.quarantine_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 5
    first_entry = json.loads(lines[0])
    assert first_entry["reason"] == "missing_sell_price"


def test_secret_redaction_filter_masks_tokens_and_exceptions() -> None:
    secret = "super-secret-internal-token-12345"
    flt = SensitiveDataFilter(secrets=[secret])

    record_str = logging.LogRecord(
        name="collector.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Failed Authorization: Bearer %s with api_key=%s and X-API-Key: %s",
        args=("abc.def.ghi", "mykey999", "xapikey777"),
        exc_info=None,
    )
    flt.filter(record_str)
    rendered_str = record_str.getMessage()
    assert "abc.def.ghi" not in rendered_str
    assert "mykey999" not in rendered_str
    assert "xapikey777" not in rendered_str
    assert "***REDACTED***" in rendered_str

    record_exc = logging.LogRecord(
        name="collector.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Ingest error: %s",
        args=(RuntimeError(f"bad header token={secret}"),),
        exc_info=None,
    )
    flt.filter(record_exc)
    rendered_exc = record_exc.getMessage()
    assert secret not in rendered_exc
    assert "***REDACTED***" in rendered_exc
