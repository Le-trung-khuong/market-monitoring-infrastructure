import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.models.models import Alert, AlertRule, PriceRecord
from app.services.price_analysis import calculate_change_percent, find_baseline_record

logger = logging.getLogger("market_backend")


def evaluate_rule_condition(
    change_percent: Decimal,
    direction: str,
    threshold_pct: Decimal,
) -> tuple[bool, str | None]:
    """
    Kiểm tra mức biến động có vượt ngưỡng và đúng chiều quy tắc không.
    Trả về (is_triggered, actual_direction).
    """
    dir_upper = direction.upper()
    if dir_upper == "UP":
        if change_percent >= threshold_pct:
            return True, "UP"
        return False, None

    if dir_upper == "DOWN":
        if change_percent <= -threshold_pct:
            return True, "DOWN"
        return False, None

    if dir_upper == "BOTH":
        if change_percent >= threshold_pct:
            return True, "UP"
        if change_percent <= -threshold_pct:
            return True, "DOWN"
        return False, None

    return False, None


class AlertEngine:
    def __init__(self, db: Session):
        self.db = db

    def _is_in_cooldown(self, rule_id: int, item_code: str, cooldown_seconds: int, now: datetime) -> bool:
        if cooldown_seconds <= 0:
            return False

        stmt = (
            select(Alert)
            .where(Alert.rule_id == rule_id, Alert.item_code == item_code)
            .order_by(desc(Alert.created_at))
            .limit(1)
        )
        last_alert = self.db.execute(stmt).scalar_one_or_none()
        if last_alert is None:
            return False

        elapsed = (now - last_alert.created_at).total_seconds()
        return elapsed < cooldown_seconds

    def evaluate_for_record(self, record: PriceRecord) -> list[Alert]:
        """Đánh giá toàn bộ rule đang bật cho một bản ghi giá vừa được lưu mới."""
        rules_stmt = select(AlertRule).where(
            AlertRule.enabled.is_(True),
            or_(AlertRule.item_code.is_(None), AlertRule.item_code == record.item_code),
        )
        rules = self.db.execute(rules_stmt).scalars().all()

        created_alerts: list[Alert] = []
        now_utc = datetime.now(timezone.utc)

        for rule in rules:
            baseline = find_baseline_record(
                db=self.db,
                item_code=record.item_code,
                market=record.market,
                observed_at=record.observed_at,
                comparison_window=rule.comparison_window,
                source=record.source,
            )
            if baseline is None:
                continue

            change_pct = calculate_change_percent(baseline.sell_price, record.sell_price)
            if change_pct is None:
                continue

            triggered, actual_dir = evaluate_rule_condition(
                change_percent=change_pct,
                direction=rule.direction,
                threshold_pct=rule.threshold_pct,
            )
            if not triggered:
                continue

            if self._is_in_cooldown(rule.id, record.item_code, rule.cooldown_seconds, now_utc):
                logger.info(
                    "Alert suppressed by cooldown rule_id=%s item_code=%s",
                    rule.id,
                    record.item_code,
                )
                continue

            alert = Alert(
                rule_id=rule.id,
                item_code=record.item_code,
                old_sell_price=baseline.sell_price,
                new_sell_price=record.sell_price,
                change_pct=change_pct,
                created_at=now_utc,
                status="OPEN",
            )
            self.db.add(alert)
            self.db.flush()
            created_alerts.append(alert)

            logger.info(
                "Alert created alert_id=%s rule_id=%s item_code=%s direction=%s change_pct=%.2f%%",
                alert.id,
                rule.id,
                record.item_code,
                actual_dir,
                change_pct,
            )

        return created_alerts