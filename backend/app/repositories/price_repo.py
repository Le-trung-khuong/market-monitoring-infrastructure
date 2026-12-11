from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import desc, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.models import DataSource, MarketItem, PriceRecord
from app.schemas.price import PriceIngestItem
from app.services.price_analysis import (
    calculate_change_percent,
    find_baseline_record,
    format_percent_display,
)


def build_dedupe_key(item: PriceIngestItem) -> str:
    # Không đưa collected_at vào khóa dedupe
    return f"{item.source}|{item.item_code}|{item.market}|{item.observed_at.isoformat()}"


class PriceRepository:
    def __init__(self, db: Session):
        self.db = db

    def ingest_item(self, item: PriceIngestItem) -> tuple[bool, PriceRecord | None]:
        """
        Trả về (is_inserted, record).
        Nếu bản ghi đã tồn tại (trùng dedupe key), trả về (False, None).
        """
        dedupe_key = build_dedupe_key(item)

        stmt = (
            pg_insert(PriceRecord)
            .values(
                item_code=item.item_code,
                market=item.market,
                buy_price=item.buy_price,
                sell_price=item.sell_price,
                source=item.source,
                observed_at=item.observed_at,
                collected_at=item.collected_at,
                dedupe_key=dedupe_key,
            )
            .on_conflict_do_nothing(constraint="uq_price_records_dedupe")
            .returning(PriceRecord)
        )
        inserted_record = self.db.execute(stmt).scalar_one_or_none()
        if inserted_record is None:
            return False, None

        # Cập nhật/tạo danh mục mặt hàng nếu chưa có
        item_stmt = (
            pg_insert(MarketItem)
            .values(
                item_code=item.item_code,
                name=item.item_name or item.item_code,
                category="gold",
                unit=item.unit,
                currency=item.currency,
                is_active=True,
            )
            .on_conflict_do_nothing(index_elements=["item_code"])
        )
        self.db.execute(item_stmt)

        # Cập nhật trạng thái nguồn dữ liệu
        source_stmt = (
            pg_insert(DataSource)
            .values(
                source_code=item.source,
                display_name=item.source,
                status="ACTIVE",
                last_success_at=item.collected_at,
            )
            .on_conflict_do_update(
                index_elements=["source_code"],
                set_={"status": "ACTIVE", "last_success_at": item.collected_at},
            )
        )
        self.db.execute(source_stmt)
        return True, inserted_record

    def list_markets(self, limit: int = 50, offset: int = 0) -> list[dict]:
        stmt = (
            select(
                PriceRecord.market,
                MarketItem.category,
                func.count(func.distinct(PriceRecord.item_code)).label("item_count"),
            )
            .join(MarketItem, PriceRecord.item_code == MarketItem.item_code)
            .group_by(PriceRecord.market, MarketItem.category)
            .order_by(PriceRecord.market)
            .limit(limit)
            .offset(offset)
        )
        rows = self.db.execute(stmt).all()
        return [
            {"market": r.market, "category": r.category, "item_count": r.item_count}
            for r in rows
        ]

    def get_latest_prices(
        self,
        market: str | None = None,
        item_code: str | None = None,
        q: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> list[dict]:
        subq = (
            select(
                PriceRecord.id,
                PriceRecord.item_code,
                PriceRecord.market,
                PriceRecord.buy_price,
                PriceRecord.sell_price,
                PriceRecord.source,
                PriceRecord.observed_at,
            )
            .distinct(PriceRecord.item_code, PriceRecord.market)
            .order_by(PriceRecord.item_code, PriceRecord.market, desc(PriceRecord.observed_at))
            .subquery()
        )

        stmt = (
            select(
                subq.c.item_code,
                MarketItem.name.label("item_name"),
                subq.c.market,
                subq.c.buy_price,
                subq.c.sell_price,
                MarketItem.currency,
                MarketItem.unit,
                subq.c.source,
                subq.c.observed_at,
            )
            .join(MarketItem, subq.c.item_code == MarketItem.item_code)
        )

        if market:
            stmt = stmt.where(subq.c.market == market)
        if item_code:
            stmt = stmt.where(subq.c.item_code == item_code)
        if q:
            pattern = f"%{q.strip()}%"
            stmt = stmt.where(
                (subq.c.item_code.ilike(pattern)) | (MarketItem.name.ilike(pattern))
            )

        stmt = stmt.order_by(subq.c.item_code, subq.c.market).limit(limit).offset((page - 1) * limit)
        rows = self.db.execute(stmt).all()

        results = []
        for r in rows:
            spread: Decimal | None = None
            if r.buy_price is not None:
                spread = r.sell_price - r.buy_price

            baseline = find_baseline_record(
                db=self.db,
                item_code=r.item_code,
                market=r.market,
                observed_at=r.observed_at,
                comparison_window="previous",
                source=r.source,
            )
            raw_change = calculate_change_percent(
                baseline.sell_price if baseline else None,
                r.sell_price,
            )

            results.append(
                {
                    "item_code": r.item_code,
                    "item_name": r.item_name,
                    "market": r.market,
                    "buy_price": str(r.buy_price) if r.buy_price is not None else None,
                    "sell_price": str(r.sell_price),
                    "spread": str(spread) if spread is not None else None,
                    "currency": r.currency,
                    "unit": r.unit,
                    "source": r.source,
                    "timestamp": r.observed_at.astimezone(timezone.utc),
                    "change_percent": format_percent_display(raw_change),
                }
            )
        return results

    def get_price_history(
        self,
        item_code: str,
        market: str | None = None,
        dt_from: datetime | None = None,
        dt_to: datetime | None = None,
        limit: int = 500,
    ) -> list[dict]:
        stmt = (
            select(
                PriceRecord.observed_at,
                PriceRecord.buy_price,
                PriceRecord.sell_price,
                MarketItem.currency,
                MarketItem.unit,
            )
            .join(MarketItem, PriceRecord.item_code == MarketItem.item_code)
            .where(PriceRecord.item_code == item_code)
        )

        if market:
            stmt = stmt.where(PriceRecord.market == market)
        if dt_from:
            stmt = stmt.where(PriceRecord.observed_at >= dt_from)
        if dt_to:
            stmt = stmt.where(PriceRecord.observed_at <= dt_to)

        stmt = stmt.order_by(PriceRecord.observed_at.asc()).limit(limit)
        rows = self.db.execute(stmt).all()

        return [
            {
                "timestamp": r.observed_at.astimezone(timezone.utc),
                "buy_price": str(r.buy_price) if r.buy_price is not None else None,
                "sell_price": str(r.sell_price),
                "currency": r.currency,
                "unit": r.unit,
            }
            for r in rows
        ]