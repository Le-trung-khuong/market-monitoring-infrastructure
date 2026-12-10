import logging
import secrets
from fastapi import Header, HTTPException, status

from app.core.config import settings

logger = logging.getLogger("market_backend")


def verify_internal_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.INTERNAL_API_KEY):
        logger.warning("Rejected internal API request: missing or invalid X-API-Key")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing internal API key",
        )