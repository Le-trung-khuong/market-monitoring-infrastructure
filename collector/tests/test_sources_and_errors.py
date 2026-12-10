from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from typing import Any

import httpx
import pytest

from services.fetch_service import FetchService
from sources.base import SourceFetchError, SourceSchemaError
from sources.gold_api import GoldApiSource
from sources.vang_today import VangTodaySource


def test_c1_vang_today_valid_sample(vang_today_sample: dict[str, Any]) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json=vang_today_sample)
    )
    with httpx.Client(transport=transport) as client:
        source = VangTodaySource("https://www.vang.today/api/prices", client=client)
        result = source.fetch()

    assert result.source_id == "vang-today"
    assert len(result.raw_records) == 4
    by_code = {(r["item_code"], r["market"]): r for r in result.raw_records}
    assert ("SJC_1L", "VN-ALL") in by_code
    assert ("DOJI_1L", "VN-HN") in by_code
    assert ("DOJI_1L", "VN-HCM") in by_code
    assert ("PNJ_1L", "VN-HN") in by_code
    assert by_code[("SJC_1L", "VN-ALL")]["observed_at"] == "2026-12-10T12:30:03Z"
    assert by_code[("SJC_1L", "VN-ALL")]["unit"] == "luong"


def test_c1_gold_api_valid_sample(gold_api_sample: dict[str, Any]) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json=gold_api_sample)
    )
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource("https://api.gold-api.com/price/XAU", client=client)
        result = source.fetch()

    assert result.source_id == "gold-api"
    assert len(result.raw_records) == 1
    item = result.raw_records[0]
    assert item["item_code"] == "XAU_USD_SPOT"
    assert item["market"] == "GLOBAL"
    assert item["buy_price"] is None
    assert item["sell_price"] == 3781.379883
    assert item["currency"] == "USD"
    assert item["unit"] == "oz"
    assert item["observed_at"] == "2026-12-10T06:58:08Z"


def test_c2_invalid_json_raises_schema_error() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            text="<html><body>Error</body></html>",
            headers={"Content-Type": "text/html"},
        )
    )
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource("https://api.gold-api.com/price/XAU", client=client)
        with pytest.raises(SourceSchemaError, match="invalid JSON"):
            source.fetch()


def test_c2_vang_today_schema_changed() -> None:
    changed_payload = {"success": True, "timestamp": 1796905803, "prices": {"UNKNOWN": {}}}
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json=changed_payload)
    )
    with httpx.Client(transport=transport) as client:
        source = VangTodaySource("https://www.vang.today/api/prices", client=client)
        with pytest.raises(SourceSchemaError, match="expected product keys"):
            source.fetch()


def test_c2_gold_api_schema_changed() -> None:
    changed_payload = {"symbol": "XAG", "currency": "USD", "updatedAt": "2026-12-10T06:58:08Z"}
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json=changed_payload)
    )
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource("https://api.gold-api.com/price/XAU", client=client)
        with pytest.raises(SourceSchemaError, match="missing required keys"):
            source.fetch()


def test_c2_fetch_service_isolates_schema_failure(gold_api_sample: dict[str, Any]) -> None:
    bad_transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"bad": True}))
    good_transport = httpx.MockTransport(lambda req: httpx.Response(200, json=gold_api_sample))
    with httpx.Client(transport=bad_transport) as bad_client, httpx.Client(
        transport=good_transport
    ) as good_client:
        vang = VangTodaySource("https://www.vang.today/api/prices", client=bad_client)
        gold = GoldApiSource("https://api.gold-api.com/price/XAU", client=good_client)
        result = FetchService().fetch_all(
            [vang, gold],
            now_fn=lambda: datetime(2026, 12, 10, 12, 35, 0, tzinfo=timezone.utc),
        )

    assert len(result.failed_sources) == 1
    assert result.failed_sources[0].source_id == "vang-today"
    assert len(result.succeeded_sources) == 1
    assert result.succeeded_sources[0].source_id == "gold-api"
    assert len(result.raw_records) == 1


def test_c3_timeout_bounded_retry_then_fail() -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timed out", request=request)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource(
            "https://api.gold-api.com/price/XAU",
            max_attempts=3,
            backoff_base_seconds=1.0,
            client=client,
            sleep_fn=sleeps.append,
        )
        with pytest.raises(SourceFetchError, match="failed after 3 attempt"):
            source.fetch()

    assert calls == 3
    assert sleeps == [1.0, 2.0]


def test_c3_http_500_recovers_then_succeeds(gold_api_sample: dict[str, Any]) -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(500, text="Internal Server Error")
        return httpx.Response(200, json=gold_api_sample)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource(
            "https://api.gold-api.com/price/XAU",
            max_attempts=3,
            backoff_base_seconds=0.5,
            client=client,
            sleep_fn=sleeps.append,
        )
        result = source.fetch()

    assert calls == 3
    assert sleeps == [0.5, 1.0]
    assert len(result.raw_records) == 1


def test_c3_http_500_exhausts_bounded_retries() -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(502, text="Bad Gateway")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource(
            "https://api.gold-api.com/price/XAU",
            max_attempts=3,
            backoff_base_seconds=1.0,
            client=client,
            sleep_fn=sleeps.append,
        )
        with pytest.raises(SourceFetchError, match="HTTP 502 after 3 attempt"):
            source.fetch()

    assert calls == 3
    assert sleeps == [1.0, 2.0]


def test_c4_rate_limit_respects_retry_after_seconds(gold_api_sample: dict[str, Any]) -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "5"})
        return httpx.Response(200, json=gold_api_sample)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource(
            "https://api.gold-api.com/price/XAU",
            max_attempts=3,
            backoff_base_seconds=1.0,
            max_retry_after_seconds=30.0,
            client=client,
            sleep_fn=sleeps.append,
        )
        result = source.fetch()

    assert calls == 2
    assert sleeps == [5.0]
    assert len(result.raw_records) == 1


def test_c4_rate_limit_respects_retry_after_http_date(gold_api_sample: dict[str, Any]) -> None:
    calls = 0
    sleeps: list[float] = []
    retry_target = datetime.now(timezone.utc) + timedelta(seconds=4)
    http_date = format_datetime(retry_target, usegmt=True)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": http_date})
        return httpx.Response(200, json=gold_api_sample)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource(
            "https://api.gold-api.com/price/XAU",
            max_attempts=3,
            max_retry_after_seconds=30.0,
            client=client,
            sleep_fn=sleeps.append,
        )
        source.fetch()

    assert calls == 2
    assert len(sleeps) == 1
    assert 1.0 <= sleeps[0] <= 5.0


def test_c4_rate_limit_excessive_retry_after_fails_fast() -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"Retry-After": "3600"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        source = GoldApiSource(
            "https://api.gold-api.com/price/XAU",
            max_attempts=3,
            max_retry_after_seconds=60.0,
            client=client,
            sleep_fn=sleeps.append,
        )
        with pytest.raises(SourceFetchError, match="exceeds max_retry_after_seconds"):
            source.fetch()

    assert calls == 1
    assert sleeps == []


def test_c4_non_429_client_error_does_not_retry() -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(403, text="Forbidden")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        source = VangTodaySource(
            "https://www.vang.today/api/prices",
            max_attempts=3,
            client=client,
            sleep_fn=sleeps.append,
        )
        with pytest.raises(SourceFetchError, match="non-retryable HTTP 403"):
            source.fetch()

    assert calls == 1
    assert sleeps == []
