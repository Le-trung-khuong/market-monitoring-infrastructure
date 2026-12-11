from datetime import datetime
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.models import Alert, AlertRule
from app.schemas.alert import AlertOut, AlertRuleCreate, AlertRuleOut
from app.services.price_analysis import format_percent_display

router = APIRouter(tags=["Alerts"])


@router.get("/alerts", response_model=list[AlertOut])
def list_alerts(
    alert_status: str | None = Query(default=None, alias="status"),
    item_code: str | None = Query(default=None),
    dt_from: datetime | None = Query(default=None, alias="from"),
    dt_to: datetime | None = Query(default=None, alias="to"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(Alert)
    if alert_status:
        stmt = stmt.where(Alert.status == alert_status.upper())
    if item_code:
        stmt = stmt.where(Alert.item_code == item_code)
    if dt_from:
        stmt = stmt.where(Alert.created_at >= dt_from)
    if dt_to:
        stmt = stmt.where(Alert.created_at <= dt_to)

    stmt = stmt.order_by(desc(Alert.created_at)).limit(limit).offset((page - 1) * limit)
    alerts = db.execute(stmt).scalars().all()

    return [
        AlertOut(
            id=a.id,
            rule_id=a.rule_id,
            item_code=a.item_code,
            old_sell_price=str(a.old_sell_price),
            new_sell_price=str(a.new_sell_price),
            change_percent=format_percent_display(a.change_pct) or 0.0,
            created_at=a.created_at,
            status=a.status,
        )
        for a in alerts
    ]


@router.get("/alert-rules", response_model=list[AlertRuleOut])
def list_alert_rules(db: Session = Depends(get_db)):
    rules = db.execute(select(AlertRule).order_by(AlertRule.id.asc())).scalars().all()
    return [
        AlertRuleOut(
            id=r.id,
            item_code=r.item_code,
            direction=r.direction,
            threshold_pct=str(r.threshold_pct),
            comparison_window=r.comparison_window,
            cooldown_seconds=r.cooldown_seconds,
            enabled=r.enabled,
        )
        for r in rules
    ]


@router.post("/alert-rules", response_model=AlertRuleOut, status_code=status.HTTP_201_CREATED)
def create_alert_rule(payload: AlertRuleCreate, db: Session = Depends(get_db)):
    rule = AlertRule(
        item_code=payload.item_code.strip() if payload.item_code else None,
        direction=payload.direction,
        threshold_pct=payload.threshold_pct,
        comparison_window=payload.comparison_window,
        cooldown_seconds=payload.cooldown_seconds,
        enabled=payload.enabled,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)

    return AlertRuleOut(
        id=rule.id,
        item_code=rule.item_code,
        direction=rule.direction,
        threshold_pct=str(rule.threshold_pct),
        comparison_window=rule.comparison_window,
        cooldown_seconds=rule.cooldown_seconds,
        enabled=rule.enabled,
    )