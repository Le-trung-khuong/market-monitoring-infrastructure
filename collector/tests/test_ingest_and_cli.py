from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import pytest

import main as collector_main
from config import COLLECTOR_DIR, CollectorConfig
from schemas.price_record import IngestBatch, PriceRecord
from services.ingest_client import IngestClient, IngestError
from sources.gold_api import GoldApiSource
from sources.vang_today import VangTodaySource


def _sample_record(observed_at: str = "2026-12-10T12:30:00Z") -> PriceRecord:
    return PriceRecord(
        item_code="XAU_USD_SPOT",
        item_name="Vàng thế giới Spot",
        market="GLOBAL",
        buy_price=None,
        sell_price="3781.38",
        currency="USD",
        unit="oz",
        source="gold-api",
        observed_at=observed_at,
        collected_at="2026-12-10T12:35:00Z",
    )


def test_c6_backend_unavailable_retries_bounded(caplog: pytest.LogCaptureFixture) -> None:
    calls = 0
    sleeps: list[float] = []
    secret_token = "secret-backend-token-xyz"

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.headers["X-API-Key"] == secret_token
        assert request.headers["Content-Type"].startswith("application/json")
        if calls == 1:
            raise httpx.ConnectError("connection refused", request=request)
        return httpx.Response(503, text="Service Unavailable")

    transport = httpx.MockTransport(handler)
    batch = IngestBatch(batch_id="batch_20261210_123500", items=[_sample_record()])

    with caplog.at_level(logging.WARNING, logger="collector"):
        with httpx.Client(transport=transport) as client:
            ingest = IngestClient(
                "http://192.168.10.12:8000/api/v1/internal/prices",
                secret_token,
                max_attempts=3,
                backoff_base_seconds=0.5,
                client=client,
                sleep_fn=sleeps.append,
            )
            with pytest.raises(IngestError, match="HTTP 503 after 3 attempt"):
                ingest.send_batch(batch)

    assert calls == 3
    assert sleeps == [0.5, 1.0]
    assert secret_token not in caplog.text


def test_c6_backend_401_does_not_retry() -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"detail": "Invalid token"})

    transport = httpx.MockTransport(handler)
    batch = IngestBatch(batch_id="batch_20261210_123500", items=[_sample_record()])

    with httpx.Client(transport=transport) as client:
        ingest = IngestClient(
            "http://192.168.10.12:8000/api/v1/internal/prices",
            "wrong-token",
            max_attempts=3,
            client=client,
            sleep_fn=sleeps.append,
        )
        with pytest.raises(IngestError, match="non-retryable HTTP 401"):
            ingest.send_batch(batch)

    assert calls == 1
    assert sleeps == []


def test_c6_missing_token_refuses_send() -> None:
    batch = IngestBatch(batch_id="batch_20261210_123500", items=[_sample_record()])
    ingest = IngestClient("http://127.0.0.1:8000/api/v1/internal/prices", "")
    with pytest.raises(IngestError, match="INTERNAL_API_KEY / INTERNAL_API_TOKEN is missing"):
        ingest.send_batch(batch)


def test_c6_backend_422_validation_error_does_not_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            422,
            json={
                "batch_id": "batch_20261210_123500",
                "total_received": 1,
                "accepted": 0,
                "duplicate": 0,
                "rejected": 1,
                "rejected_details": [],
            },
        )

    batch = IngestBatch(batch_id="batch_20261210_123500", items=[_sample_record()])
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        ingest = IngestClient(
            "http://192.168.133.11:8000/api/v1/internal/prices",
            "valid-key",
            max_attempts=3,
            client=client,
            sleep_fn=lambda _: None,
        )
        with pytest.raises(IngestError, match="non-retryable HTTP 422"):
            ingest.send_batch(batch)

    assert calls == 1


def test_c8_config_supports_backend_and_systemd_env_aliases(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for var in (
        "BACKEND_BASE_URL",
        "API_BASE_URL",
        "INGEST_URL",
        "INTERNAL_API_KEY",
        "INTERNAL_API_TOKEN",
        "API_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)

    env_backend = tmp_path / "backend.env"
    env_backend.write_text(
        "BACKEND_BASE_URL=http://192.168.133.11:8000\n"
        "INGEST_URL=/api/v1/internal/prices\n"
        "INTERNAL_API_KEY=key-from-backend\n",
        encoding="utf-8",
    )
    cfg1 = CollectorConfig.from_env(env_file=env_backend)
    assert cfg1.resolved_ingest_url == "http://192.168.133.11:8000/api/v1/internal/prices"
    assert cfg1.internal_api_key == "key-from-backend"

    for var in ("BACKEND_BASE_URL", "INGEST_URL", "INTERNAL_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    env_systemd = tmp_path / "systemd.env"
    env_systemd.write_text(
        "API_BASE_URL=http://192.168.133.11:8000\n"
        "API_TOKEN=key-from-systemd-template\n",
        encoding="utf-8",
    )
    cfg2 = CollectorConfig.from_env(env_file=env_systemd)
    assert cfg2.resolved_ingest_url == "http://192.168.133.11:8000/api/v1/internal/prices"
    assert cfg2.internal_api_key == "key-from-systemd-template"


def test_c7_idempotent_retry_and_duplicate_run_dedupe_key(
    gold_api_sample: dict[str, Any],
) -> None:
    sent_bodies: list[bytes] = []
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        sent_bodies.append(request.content)
        if calls == 1:
            return httpx.Response(503, text="Temporary failure")
        return httpx.Response(200, json={"accepted": 1, "duplicates": 0})

    batch = IngestBatch(batch_id="batch_20261210_123500", items=[_sample_record()])
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        ingest = IngestClient(
            "http://192.168.10.12:8000/api/v1/internal/prices",
            "tok-1234",
            max_attempts=3,
            backoff_base_seconds=0.1,
            client=client,
            sleep_fn=lambda _: None,
        )
        result = ingest.send_batch(batch)

    assert result.sent_count == 1
    assert len(sent_bodies) == 2
    # Retry transmits exact identical JSON bytes and batch_id.
    assert sent_bodies[0] == sent_bodies[1]
    assert json.loads(sent_bodies[0].decode("utf-8"))["batch_id"] == "batch_20261210_123500"

    # Two runs at different collected_at against unchanged source preserve dedupe_key.
    run1_record = PriceRecord.from_raw(
        {
            "item_code": "XAU_USD_SPOT",
            "item_name": "Vàng thế giới Spot",
            "market": "GLOBAL",
            "buy_price": None,
            "sell_price": gold_api_sample["price"],
            "currency": gold_api_sample["currency"],
            "unit": "oz",
            "source": "gold-api",
            "observed_at": gold_api_sample["updatedAt"],
        },
        collected_at="2026-12-10T12:35:00Z",
    )
    run2_record = PriceRecord.from_raw(
        {
            "item_code": "XAU_USD_SPOT",
            "item_name": "Vàng thế giới Spot",
            "market": "GLOBAL",
            "buy_price": None,
            "sell_price": gold_api_sample["price"],
            "currency": gold_api_sample["currency"],
            "unit": "oz",
            "source": "gold-api",
            "observed_at": gold_api_sample["updatedAt"],
        },
        collected_at="2026-12-10T12:40:00Z",
    )
    assert run1_record.collected_at != run2_record.collected_at
    assert run1_record.dedupe_key == run2_record.dedupe_key == (
        "gold-api",
        "XAU_USD_SPOT",
        "GLOBAL",
        "2026-12-10T06:58:08Z",
    )


def test_c8_config_resolves_default_and_full_ingest_url() -> None:
    cfg_default = CollectorConfig(
        backend_base_url="http://192.168.10.12:8000/",
        ingest_url="/api/v1/internal/prices",
    )
    assert cfg_default.resolved_ingest_url == "http://192.168.10.12:8000/api/v1/internal/prices"

    cfg_full = CollectorConfig(
        backend_base_url="http://127.0.0.1:8000",
        ingest_url="http://10.0.0.5:8000/api/v1/internal/prices",
    )
    assert cfg_full.resolved_ingest_url == "http://10.0.0.5:8000/api/v1/internal/prices"


def test_c8_cli_once_success_partial_and_failure(
    tmp_path: Path,
    vang_today_sample: dict[str, Any],
    gold_api_sample: dict[str, Any],
) -> None:
    config = CollectorConfig(
        internal_api_token="token-test-value",
        quarantine_dir=tmp_path / "quarantine",
    )
    posted_payloads: list[dict[str, Any]] = []

    def backend_handler(request: httpx.Request) -> httpx.Response:
        posted_payloads.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"ok": True})

    fixed_now = lambda: datetime(2026, 12, 10, 12, 35, 0, tzinfo=timezone.utc)

    # Full success: 4 vang-today + 1 gold-api = 5 items
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=vang_today_sample))
        ) as c_vang,
        httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=gold_api_sample))
        ) as c_gold,
        httpx.Client(transport=httpx.MockTransport(backend_handler)) as c_backend,
    ):
        exit_code = collector_main.run_once(
            config,
            sources=[
                VangTodaySource("https://www.vang.today/api/prices", client=c_vang),
                GoldApiSource("https://api.gold-api.com/price/XAU", client=c_gold),
            ],
            ingest_client=IngestClient(
                "http://192.168.10.12:8000/api/v1/internal/prices",
                "token-test-value",
                client=c_backend,
            ),
            now_fn=fixed_now,
        )

    assert exit_code == collector_main.EXIT_OK
    assert len(posted_payloads) == 1
    assert posted_payloads[0]["batch_id"] == "batch_20261210_123500"
    assert len(posted_payloads[0]["items"]) == 5

    # Partial failure: 1 source fails, 1 source succeeds -> exit code 2
    posted_payloads.clear()
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(500, text="down"))
        ) as c_vang_down,
        httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=gold_api_sample))
        ) as c_gold,
        httpx.Client(transport=httpx.MockTransport(backend_handler)) as c_backend,
    ):
        partial_code = collector_main.run_once(
            config,
            sources=[
                VangTodaySource(
                    "https://www.vang.today/api/prices",
                    max_attempts=1,
                    client=c_vang_down,
                ),
                GoldApiSource("https://api.gold-api.com/price/XAU", client=c_gold),
            ],
            ingest_client=IngestClient(
                "http://192.168.10.12:8000/api/v1/internal/prices",
                "token-test-value",
                client=c_backend,
            ),
            now_fn=fixed_now,
        )

    assert partial_code == collector_main.EXIT_PARTIAL
    assert len(posted_payloads) == 1
    assert len(posted_payloads[0]["items"]) == 1

    # Total source failure -> exit code 1, nothing posted
    posted_payloads.clear()
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(500, text="down"))
        ) as c_down,
        httpx.Client(transport=httpx.MockTransport(backend_handler)) as c_backend,
    ):
        fail_code = collector_main.run_once(
            config,
            sources=[
                GoldApiSource(
                    "https://api.gold-api.com/price/XAU",
                    max_attempts=1,
                    client=c_down,
                )
            ],
            ingest_client=IngestClient(
                "http://192.168.10.12:8000/api/v1/internal/prices",
                "token-test-value",
                client=c_backend,
            ),
            now_fn=fixed_now,
        )

    assert fail_code == collector_main.EXIT_ERROR
    assert posted_payloads == []


def test_c9_replay_enforces_historical_replay_source(tmp_path: Path) -> None:
    # Even if fixture declares a live source name, --replay must override it.
    custom_fixture = tmp_path / "custom_replay.json"
    custom_fixture.write_text(
        json.dumps(
            [
                {
                    "item_code": "SJC_1L",
                    "item_name": "Vàng miếng SJC 1 lượng",
                    "market": "VN-HCM",
                    "buy_price": "132000000.00",
                    "sell_price": "135500000.00",
                    "currency": "VND",
                    "unit": "luong",
                    "source": "vang-today",
                    "observed_at": "2026-12-05T06:00:00Z",
                }
            ]
        ),
        encoding="utf-8",
    )

    received: list[dict[str, Any]] = []
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda r: (
                received.append(json.loads(r.content.decode("utf-8"))),
                httpx.Response(200, json={"ok": True}),
            )[1]
        )
    ) as c_backend:
        code = collector_main.run_replay(
            CollectorConfig(
                internal_api_token="tok-replay",
                quarantine_dir=tmp_path / "quarantine",
            ),
            str(custom_fixture),
            ingest_client=IngestClient(
                "http://192.168.10.12:8000/api/v1/internal/prices",
                "tok-replay",
                client=c_backend,
            ),
        )

    assert code == collector_main.EXIT_OK
    assert len(received) == 1
    assert received[0]["items"][0]["source"] == "historical-replay"


def test_c9_cli_replay_gold_spike_sample_fixture(tmp_path: Path) -> None:
    fixture_path = COLLECTOR_DIR / "fixtures" / "gold_spike_sample.json"
    received_batches: list[dict[str, Any]] = []

    with httpx.Client(
        transport=httpx.MockTransport(
            lambda r: (
                received_batches.append(json.loads(r.content.decode("utf-8"))),
                httpx.Response(200, json={"ok": True}),
            )[1]
        )
    ) as c_backend:
        code = collector_main.run_replay(
            CollectorConfig(
                internal_api_token="tok-replay",
                quarantine_dir=tmp_path / "quarantine",
            ),
            str(fixture_path),
            ingest_client=IngestClient(
                "http://192.168.10.12:8000/api/v1/internal/prices",
                "tok-replay",
                client=c_backend,
            ),
            now_fn=lambda: datetime(2026, 12, 10, 12, 40, 0, tzinfo=timezone.utc),
        )

    assert code == collector_main.EXIT_OK
    assert len(received_batches) == 4
    batch_ids = [b["batch_id"] for b in received_batches]
    assert len(set(batch_ids)) == 4
    assert batch_ids[0] == "batch_20261210_124000"

    all_items = [item for batch in received_batches for item in batch["items"]]
    assert len(all_items) == 8
    assert all(item["source"] == "historical-replay" for item in all_items)
    xau_items = [item for item in all_items if item["item_code"] == "XAU_USD_SPOT"]
    assert len(xau_items) == 4
    assert all(item["buy_price"] is None for item in xau_items)
