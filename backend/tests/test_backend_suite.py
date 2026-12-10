from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.session import Base, get_db
from app.main import app
from app.services.price_analysis import calculate_change_percent

# Dùng database riêng để chạy test an toàn
TEST_DATABASE_URL = settings.DATABASE_URL.rsplit("/", 1)[0] + "/market_monitor_test"
test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_clean_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()


client = TestClient(app)
VALID_HEADERS = {"X-API-Key": settings.INTERNAL_API_KEY}


# B1: Valid ingest
def test_b1_valid_ingest():
    payload = {
        "batch_id": "batch_b1_001",
        "items": [
            {
                "item_code": "SJC_1L",
                "item_name": "Vàng miếng SJC 1 lượng",
                "market": "VN-HCM",
                "buy_price": "84500000.00",
                "sell_price": "87000000.00",
                "currency": "VND",
                "unit": "luong",
                "source": "sjc-public-xml",
                "observed_at": "2026-12-05T06:00:00Z",
                "collected_at": "2026-12-05T06:00:04Z",
            },
            {
                "item_code": "XAU_USD_SPOT",
                "item_name": "Vàng thế giới Spot",
                "market": "GLOBAL",
                "buy_price": None,
                "sell_price": "2650.50",
                "currency": "USD",
                "unit": "oz",
                "source": "gold-market-api",
                "observed_at": "2026-12-05T06:00:00Z",
                "collected_at": "2026-12-05T06:00:04Z",
            },
        ],
    }
    res = client.post("/api/v1/internal/prices", json=payload, headers=VALID_HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert data["accepted"] == 2
    assert data["duplicate"] == 0
    assert data["rejected"] == 0

    prices_res = client.get("/api/v1/prices?item_code=SJC_1L")
    assert prices_res.status_code == 200
    assert prices_res.json()[0]["spread"] == "2500000.0000"


# B2: Invalid payload
def test_b2_invalid_payload_rejected():
    payload = {
        "batch_id": "batch_b2_invalid",
        "items": [
            {
                "item_code": "SJC_1L",
                "market": "VN-HCM",
                "buy_price": "84500000.00",
                "sell_price": "-100",          # Giá âm -> lỗi
                "currency": "EUR",           # Currency không hỗ trợ -> lỗi
                "unit": "gram",              # Unit không hỗ trợ -> lỗi
                "source": "sjc-public-xml",
                "observed_at": "not-a-date", # Timestamp sai -> lỗi
                "collected_at": "2026-12-05T06:00:04Z",
            }
        ],
    }
    res = client.post("/api/v1/internal/prices", json=payload, headers=VALID_HEADERS)
    assert res.status_code == 422
    data = res.json()
    assert data["accepted"] == 0
    assert data["rejected"] == 1
    assert len(data["rejected_details"][0]["errors"]) >= 4


# B3: Duplicate idempotency
def test_b3_duplicate_idempotent():
    payload = {
        "batch_id": "batch_b3_dup",
        "items": [
            {
                "item_code": "SJC_1L",
                "market": "VN-HCM",
                "buy_price": "84500000.00",
                "sell_price": "87000000.00",
                "currency": "VND",
                "unit": "luong",
                "source": "sjc-public-xml",
                "observed_at": "2026-12-05T06:00:00Z",
                "collected_at": "2026-12-05T06:00:04Z",
            }
        ],
    }
    r1 = client.post("/api/v1/internal/prices", json=payload, headers=VALID_HEADERS)
    assert r1.json()["accepted"] == 1

    # Đổi collected_at và batch_id nhưng giữ nguyên 4 khóa dedup -> vẫn phải là duplicate
    payload["batch_id"] = "batch_b3_retry"
    payload["items"][0]["collected_at"] = "2026-12-05T06:01:00Z"
    r2 = client.post("/api/v1/internal/prices", json=payload, headers=VALID_HEADERS)
    assert r2.status_code == 200
    assert r2.json()["accepted"] == 0
    assert r2.json()["duplicate"] == 1


# B4: Price math unit tests
def test_b4_price_math():
    # Tăng 8%
    assert calculate_change_percent(Decimal("100000.00"), Decimal("108000.00")) == Decimal("8.00")
    # Giảm 5%
    assert calculate_change_percent(Decimal("100000.00"), Decimal("95000.00")) == Decimal("-5.00")
    # Không đổi (0%)
    assert calculate_change_percent(Decimal("100000.00"), Decimal("100000.00")) == Decimal("0.00")
    # Thiếu baseline hoặc giá gốc <= 0
    assert calculate_change_percent(None, Decimal("100000.00")) is None
    assert calculate_change_percent(Decimal("0"), Decimal("100000.00")) is None
    assert calculate_change_percent(Decimal("-50"), Decimal("100000.00")) is None


# B5: Alert threshold, direction & cooldown
def test_b5_alert_threshold_and_cooldown():
    rule_res = client.post(
        "/api/v1/alert-rules",
        json={
            "item_code": "SJC_1L",
            "direction": "UP",
            "threshold_pct": "3.0",
            "comparison_window": "previous",
            "cooldown_seconds": 300,
            "enabled": True,
        },
    )
    assert rule_res.status_code == 201

    # Mốc 1: 100,000,000 (chưa có baseline -> không alert)
    client.post(
        "/api/v1/internal/prices",
        headers=VALID_HEADERS,
        json={
            "batch_id": "b5_1",
            "items": [{
                "item_code": "SJC_1L", "market": "VN-HCM",
                "sell_price": "100000000.00", "currency": "VND", "unit": "luong",
                "source": "sjc", "observed_at": "2026-12-05T06:00:00Z", "collected_at": "2026-12-05T06:00:01Z",
            }],
        },
    )
    # Mốc 2: tăng 5% -> vượt ngưỡng 3% -> tạo 1 alert
    client.post(
        "/api/v1/internal/prices",
        headers=VALID_HEADERS,
        json={
            "batch_id": "b5_2",
            "items": [{
                "item_code": "SJC_1L", "market": "VN-HCM",
                "sell_price": "105000000.00", "currency": "VND", "unit": "luong",
                "source": "sjc", "observed_at": "2026-12-05T06:01:00Z", "collected_at": "2026-12-05T06:01:01Z",
            }],
        },
    )
    # Mốc 3: tăng tiếp 5% ngay sau đó -> bị chặn bởi cooldown 300s
    client.post(
        "/api/v1/internal/prices",
        headers=VALID_HEADERS,
        json={
            "batch_id": "b5_3",
            "items": [{
                "item_code": "SJC_1L", "market": "VN-HCM",
                "sell_price": "110250000.00", "currency": "VND", "unit": "luong",
                "source": "sjc", "observed_at": "2026-12-05T06:02:00Z", "collected_at": "2026-12-05T06:02:01Z",
            }],
        },
    )

    alerts = client.get("/api/v1/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["change_percent"] == 5.0


# B6: History API filtering & ordering
def test_b6_history_api_order_and_filter():
    timestamps = ["2026-12-05T08:00:00Z", "2026-12-05T06:00:00Z", "2026-12-05T07:00:00Z"]
    for i, ts in enumerate(timestamps):
        client.post(
            "/api/v1/internal/prices",
            headers=VALID_HEADERS,
            json={
                "batch_id": f"b6_{i}",
                "items": [{
                    "item_code": "DOJI_1L", "market": "VN-HN",
                    "sell_price": f"{85000000 + i * 100000}.00", "currency": "VND", "unit": "luong",
                    "source": "doji", "observed_at": ts, "collected_at": ts,
                }],
            },
        )

    res = client.get(
        "/api/v1/prices/DOJI_1L/history",
        params={"from": "2026-12-05T06:00:00Z", "to": "2026-12-05T07:30:00Z"},
    )
    assert res.status_code == 200
    points = res.json()
    assert len(points) == 2
    # Phải sắp xếp tăng dần theo thời gian (06:00 trước 07:00)
    assert points[0]["timestamp"].startswith("2026-12-05T06:00:00")
    assert points[1]["timestamp"].startswith("2026-12-05T07:00:00")


# B7: WebSocket broadcast & disconnect resilience
def test_b7_websocket_events_and_disconnect():
    client.post(
        "/api/v1/alert-rules",
        json={
            "item_code": "SJC_1L", "direction": "BOTH",
            "threshold_pct": "1.0", "comparison_window": "previous", "cooldown_seconds": 0,
        },
    )
    client.post(
        "/api/v1/internal/prices",
        headers=VALID_HEADERS,
        json={
            "batch_id": "b7_init",
            "items": [{
                "item_code": "SJC_1L", "market": "VN-HCM",
                "sell_price": "80000000.00", "currency": "VND", "unit": "luong",
                "source": "sjc", "observed_at": "2026-12-05T06:00:00Z", "collected_at": "2026-12-05T06:00:01Z",
            }],
        },
    )

    with client.websocket_connect("/ws/prices") as ws1:
        # Mở ws2 rồi đóng đột ngột để kiểm tra ws1 không bị ảnh hưởng
        ws2 = client.websocket_connect("/ws/prices")
        ws2.__enter__()
        ws2.__exit__(None, None, None)

        client.post(
            "/api/v1/internal/prices",
            headers=VALID_HEADERS,
            json={
                "batch_id": "b7_jump",
                "items": [{
                    "item_code": "SJC_1L", "market": "VN-HCM",
                    "sell_price": "82000000.00", "currency": "VND", "unit": "luong",
                    "source": "sjc", "observed_at": "2026-12-05T06:05:00Z", "collected_at": "2026-12-05T06:05:01Z",
                }],
            },
        )

        ev1 = ws1.receive_json()
        ev2 = ws1.receive_json()
        assert ev1["event"] == "price.updated"
        assert ev2["event"] == "alert.created"


# B8: DB outage & recovery
def test_b8_db_outage_and_recovery():
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("Connection refused"))
        def close(self):
            pass

    def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    health_down = client.get("/health")
    assert health_down.status_code == 503
    assert health_down.json()["database"] == "down"

    prices_down = client.get("/api/v1/prices")
    assert prices_down.status_code == 503

    # Khôi phục DB -> hệ thống hoạt động lại bình thường
    app.dependency_overrides[get_db] = override_get_db
    health_up = client.get("/health")
    assert health_up.status_code == 200
    assert health_up.json()["database"] == "up"


# B9: Security & no secret leak in logs
def test_b9_security_and_log_safety(caplog):
    res_missing = client.post("/api/v1/internal/prices", json={"batch_id": "x", "items": []})
    assert res_missing.status_code == 401

    res_wrong = client.post(
        "/api/v1/internal/prices",
        json={"batch_id": "x", "items": []},
        headers={"X-API-Key": "wrong-key-123"},
    )
    assert res_wrong.status_code == 401
    assert settings.INTERNAL_API_KEY not in caplog.text