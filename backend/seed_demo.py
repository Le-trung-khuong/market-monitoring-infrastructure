from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.db.session import SessionLocal
from app.repositories.price_repo import PriceRepository
from app.schemas.price import PriceIngestItem


def seed_historical_replay() -> None:
    db = SessionLocal()
    try:
        repo = PriceRepository(db)
        base_time = datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc)
        sample_prices = [
            ("85000000.00", "87000000.00"),
            ("85200000.00", "87300000.00"),
            ("86000000.00", "88500000.00"),
            ("85500000.00", "87900000.00"),
        ]

        inserted = 0
        for idx, (buy_str, sell_str) in enumerate(sample_prices):
            ts = base_time + timedelta(hours=idx)
            item = PriceIngestItem(
                item_code="SJC_1L",
                item_name="Vàng miếng SJC 1 lượng (DEMO)",
                market="VN-HCM",
                buy_price=Decimal(buy_str),
                sell_price=Decimal(sell_str),
                currency="VND",
                unit="luong",
                source="historical-replay",  # Bắt buộc theo quy ước
                observed_at=ts,
                collected_at=ts + timedelta(seconds=2),
            )
            ok, _ = repo.ingest_item(item)
            if ok:
                inserted += 1

        db.commit()
        print(f"Seeded {inserted} demo records with source='historical-replay'.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_historical_replay()