from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.price_repo import PriceRepository
from app.schemas.price import LatestPriceOut, MarketSummaryOut, PriceHistoryPoint

router = APIRouter(tags=["Market Prices"])


@router.get("/markets", response_model=list[MarketSummaryOut])
def get_markets(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    repo = PriceRepository(db)
    return repo.list_markets(limit=limit, offset=offset)


@router.get("/prices", response_model=list[LatestPriceOut])
def get_prices(
    market: str | None = Query(default=None),
    item_code: str | None = Query(default=None),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    repo = PriceRepository(db)
    return repo.get_latest_prices(
        market=market, item_code=item_code, q=q, page=page, limit=limit
    )


@router.get("/prices/{item_code}/history", response_model=list[PriceHistoryPoint])
def get_price_history(
    item_code: str,
    market: str | None = Query(default=None),
    dt_from: datetime | None = Query(default=None, alias="from"),
    dt_to: datetime | None = Query(default=None, alias="to"),
    interval: str | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    repo = PriceRepository(db)
    return repo.get_price_history(
        item_code=item_code, market=market, dt_from=dt_from, dt_to=dt_to, limit=limit
    )