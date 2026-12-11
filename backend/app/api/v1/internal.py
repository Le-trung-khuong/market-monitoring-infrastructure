import logging
from datetime import timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.security import verify_internal_api_key
from app.db.session import get_db
from app.models.models import PriceRecord
from app.repositories.price_repo import PriceRepository
from app.schemas.price import (
    BatchIngestRequest,
    BatchIngestResponse,
    PriceIngestItem,
    RejectedItemDetail,
)
from app.services.alert_engine import AlertEngine
from app.services.price_analysis import (
    calculate_change_percent,
    find_baseline_record,
    format_percent_display,
)
from app.websocket.manager import ws_manager

logger = logging.getLogger("market_backend")
router = APIRouter(prefix="/internal", tags=["Internal Ingestion"])


def _to_utc_z(dt) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@router.post(
    "/prices",
    response_model=BatchIngestResponse,
    dependencies=[Depends(verify_internal_api_key)],
)
async def ingest_prices_batch(payload: BatchIngestRequest, db: Session = Depends(get_db)):
    repo = PriceRepository(db)
    accepted_records: list[PriceRecord] = []
    duplicate_count = 0
    rejected_details: list[RejectedItemDetail] = []

    for idx, raw_item in enumerate(payload.items):
        try:
            valid_item = PriceIngestItem.model_validate(raw_item)
        except ValidationError as exc:
            field_errors = [
                {
                    "field": ".".join(str(loc) for loc in err["loc"]),
                    "message": err["msg"],
                }
                for err in exc.errors()
            ]
            rejected_details.append(
                RejectedItemDetail(
                    index=idx,
                    item_code=raw_item.get("item_code") if isinstance(raw_item, dict) else None,
                    errors=field_errors,
                )
            )
            logger.warning(
                "Rejected item in batch=%s index=%s item_code=%s",
                payload.batch_id,
                idx,
                raw_item.get("item_code") if isinstance(raw_item, dict) else "unknown",
            )
            continue

        is_inserted, record = repo.ingest_item(valid_item)
        if is_inserted and record is not None:
            accepted_records.append(record)
            logger.info(
                "Ingested price source=%s item_code=%s market=%s status=accepted",
                valid_item.source,
                valid_item.item_code,
                valid_item.market,
            )
        else:
            duplicate_count += 1
            logger.info(
                "Ingested price source=%s item_code=%s market=%s status=duplicate",
                valid_item.source,
                valid_item.item_code,
                valid_item.market,
            )

    db.commit()

    created_alerts = []
    if accepted_records:
        engine = AlertEngine(db)
        for rec in accepted_records:
            created_alerts.extend(engine.evaluate_for_record(rec))
        db.commit()

    # Phát sự kiện price.updated qua WebSocket cho các bản ghi mới hợp lệ
    for rec in accepted_records:
        spread: Decimal | None = None
        if rec.buy_price is not None:
            spread = rec.sell_price - rec.buy_price

        baseline = find_baseline_record(
            db=db,
            item_code=rec.item_code,
            market=rec.market,
            observed_at=rec.observed_at,
            comparison_window="previous",
            source=rec.source,
        )
        raw_change = calculate_change_percent(
            baseline.sell_price if baseline else None,
            rec.sell_price,
        )

        await ws_manager.broadcast_json(
            {
                "event": "price.updated",
                "data": {
                    "item_code": rec.item_code,
                    "market": rec.market,
                    "buy_price": str(rec.buy_price) if rec.buy_price is not None else None,
                    "sell_price": str(rec.sell_price),
                    "spread": str(spread) if spread is not None else None,
                    "change_percent": format_percent_display(raw_change),
                    "source": rec.source,
                    "timestamp": _to_utc_z(rec.observed_at),
                },
            }
        )

    # Phát sự kiện alert.created qua WebSocket nếu có cảnh báo kích hoạt
    for alert in created_alerts:
        await ws_manager.broadcast_json(
            {
                "event": "alert.created",
                "data": {
                    "alert_id": f"al_{alert.id:04d}",
                    "item_code": alert.item_code,
                    "old_sell_price": str(alert.old_sell_price),
                    "new_sell_price": str(alert.new_sell_price),
                    "change_percent": format_percent_display(alert.change_pct) or 0.0,
                    "direction": "UP" if alert.change_pct >= 0 else "DOWN",
                    "created_at": _to_utc_z(alert.created_at),
                },
            }
        )

    response_body = BatchIngestResponse(
        batch_id=payload.batch_id,
        total_received=len(payload.items),
        accepted=len(accepted_records),
        duplicate=duplicate_count,
        rejected=len(rejected_details),
        rejected_details=rejected_details,
    )

    if len(accepted_records) == 0 and duplicate_count == 0 and len(rejected_details) > 0:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=response_body.model_dump(),
        )

    return response_body