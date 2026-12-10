import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.models import PriceRecord

WINDOW_PATTERN = re.compile(r"^(\d+)([mhd])$")


def calculate_change_percent(
    old_sell_price: Decimal | None,
    new_sell_price: Decimal,
) -> Decimal | None:
    """
    Tính % biến động trên sell_price bằng Decimal chính xác.
    Trả về None nếu thiếu baseline hoặc old_sell_price <= 0.
    """
    if old_sell_price is None or old_sell_price <= Decimal("0"):
        return None
    return ((new_sell_price - old_sell_price) / old_sell_price) * Decimal("100")


def format_percent_display(value: Decimal | None) -> float | None:
    """Chỉ làm tròn 2 chữ số thập phân ở bước xuất ra API/hiển thị."""
    if value is None:
        return None
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def parse_comparison_window(window: str) -> timedelta | None:
    """
    Chuyển chuỗi comparison_window thành timedelta.
    - 'previous' -> None (so với bản ghi liền trước)
    - '15m', '1h', '24h', '7d' -> timedelta tương ứng
    """
    normalized = window.strip().lower()
    if normalized == "previous":
        return None

    match = WINDOW_PATTERN.match(normalized)
    if not match:
        raise ValueError(
            f"Invalid comparison_window '{window}'. Use 'previous' or format like '15m', '1h', '24h', '7d'."
        )

    amount = int(match.group(1))
    unit = match.group(2)
    if amount <= 0:
        raise ValueError("comparison_window duration must be greater than 0")

    if unit == "m":
        return timedelta(minutes=amount)
    if unit == "h":
        return timedelta(hours=amount)
    return timedelta(days=amount)


def find_baseline_record(
    db: Session,
    item_code: str,
    market: str,
    observed_at: datetime,
    comparison_window: str = "previous",
    source: str | None = None,
) -> PriceRecord | None:
    """Tìm bản ghi giá gốc (baseline) trước thời điểm observed_at."""
    delta = parse_comparison_window(comparison_window)

    stmt = select(PriceRecord).where(
        PriceRecord.item_code == item_code,
        PriceRecord.market == market,
        PriceRecord.observed_at < observed_at,
        PriceRecord.sell_price > Decimal("0"),
    )
    if source:
        stmt = stmt.where(PriceRecord.source == source)

    if delta is None:
        # Bản ghi liền trước gần nhất
        stmt = stmt.order_by(desc(PriceRecord.observed_at)).limit(1)
    else:
        # Bản ghi đầu tiên trong khoảng [observed_at - delta, observed_at)
        window_start = observed_at - delta
        stmt = (
            stmt.where(PriceRecord.observed_at >= window_start)
            .order_by(PriceRecord.observed_at.asc())
            .limit(1)
        )

    return db.execute(stmt).scalar_one_or_none()