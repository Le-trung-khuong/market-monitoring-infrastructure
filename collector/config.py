from __future__ import annotations

import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from dotenv import load_dotenv

COLLECTOR_DIR = Path(__file__).resolve().parent

DEFAULT_BACKEND_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_INGEST_URL = "/api/v1/internal/prices"
DEFAULT_VANG_TODAY_URL = "https://www.vang.today/api/prices"
DEFAULT_GOLD_API_URL = "https://api.gold-api.com/price/XAU"
DEFAULT_SOURCES = ("vang_today", "gold_api")

_BEARER_PATTERN = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_TOKEN_PARAM_PATTERN = re.compile(
    r"((?:api[_-]?key|token|x-api-key|x-access-token|authorization)\s*[:=]\s*)([^\s,;'\"]+)",
    re.IGNORECASE,
)


class SensitiveDataFilter(logging.Filter):
    """Redact API tokens, Bearer credentials, and keys before logs are emitted."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets = [s for s in secrets if s and len(s) >= 4]

    def update_secrets(self, secrets: Iterable[str]) -> None:
        self._secrets = [s for s in secrets if s and len(s) >= 4]

    def redact_text(self, text: str) -> str:
        masked = _BEARER_PATTERN.sub(r"\1***REDACTED***", text)
        masked = _TOKEN_PARAM_PATTERN.sub(r"\1***REDACTED***", masked)
        for secret in self._secrets:
            if secret in masked:
                masked = masked.replace(secret, "***REDACTED***")
        return masked

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = f"{record.msg} {record.args!r}" if record.args else str(record.msg)
        record.msg = self.redact_text(rendered)
        record.args = None
        if record.exc_text:
            record.exc_text = self.redact_text(record.exc_text)
        return True


class RedactingFormatter(logging.Formatter):
    """Formatter that ensures formatted log lines and tracebacks never leak secrets."""

    def __init__(self, secret_filter: SensitiveDataFilter, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]
        self._secret_filter = secret_filter

    def format(self, record: logging.LogRecord) -> str:
        return self._secret_filter.redact_text(super().format(record))


def _parse_positive_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid float value for {name}: {raw!r}") from exc
    if value <= 0:
        raise ValueError(f"{name} must be > 0, got {value}")
    return value


def _parse_positive_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid integer value for {name}: {raw!r}") from exc
    if value < 1:
        raise ValueError(f"{name} must be >= 1, got {value}")
    return value


def _first_non_empty_env(*names: str, default: str = "") -> str:
    for name in names:
        raw = os.getenv(name)
        if raw is not None and raw.strip():
            return raw.strip()
    return default


def load_env_file(env_file: Path | None = None) -> Path | None:
    """Load .env from explicit path, CWD, or collector directory if present."""
    candidates: list[Path] = []
    if env_file is not None:
        candidates.append(env_file)
    else:
        candidates.append(Path.cwd() / ".env")
        candidates.append(COLLECTOR_DIR / ".env")

    for candidate in candidates:
        if candidate.is_file():
            load_dotenv(dotenv_path=candidate, override=False)
            return candidate
    return None


@dataclass(frozen=True)
class CollectorConfig:
    """Runtime settings for the gold market data collector."""

    backend_base_url: str = DEFAULT_BACKEND_BASE_URL
    ingest_url: str = DEFAULT_INGEST_URL
    internal_api_token: str = ""
    enabled_sources: tuple[str, ...] = DEFAULT_SOURCES
    vang_today_url: str = DEFAULT_VANG_TODAY_URL
    gold_api_url: str = DEFAULT_GOLD_API_URL
    request_timeout_seconds: float = 10.0
    ingest_timeout_seconds: float = 10.0
    max_attempts: int = 3
    backoff_base_seconds: float = 1.0
    max_retry_after_seconds: float = 60.0
    quarantine_dir: Path = COLLECTOR_DIR / "quarantine"
    log_level: str = "INFO"

    @property
    def internal_api_key(self) -> str:
        return self.internal_api_token

    @property
    def resolved_ingest_url(self) -> str:
        target = self.ingest_url.strip() or DEFAULT_INGEST_URL
        if target.startswith(("http://", "https://")):
            return target
        return f"{self.backend_base_url.rstrip('/')}/{target.lstrip('/')}"

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "CollectorConfig":
        load_env_file(env_file)

        raw_sources = os.getenv("COLLECTOR_SOURCES", ",".join(DEFAULT_SOURCES))
        enabled_sources = tuple(
            part.strip().lower() for part in raw_sources.split(",") if part.strip()
        )
        if not enabled_sources:
            raise ValueError("COLLECTOR_SOURCES must specify at least one source")

        raw_quarantine = os.getenv("QUARANTINE_DIR", "quarantine").strip() or "quarantine"
        quarantine_path = Path(raw_quarantine)
        if not quarantine_path.is_absolute():
            quarantine_path = COLLECTOR_DIR / quarantine_path

        max_attempts_raw = os.getenv("MAX_ATTEMPTS")
        if max_attempts_raw is None and os.getenv("MAX_RETRIES") is not None:
            max_attempts = _parse_positive_int("MAX_RETRIES", 3)
        else:
            max_attempts = _parse_positive_int("MAX_ATTEMPTS", 3)

        return cls(
            backend_base_url=_first_non_empty_env(
                "BACKEND_BASE_URL", "API_BASE_URL", default=DEFAULT_BACKEND_BASE_URL
            ),
            ingest_url=_first_non_empty_env("INGEST_URL", default=DEFAULT_INGEST_URL),
            internal_api_token=_first_non_empty_env(
                "INTERNAL_API_KEY", "INTERNAL_API_TOKEN", "API_TOKEN", default=""
            ),
            enabled_sources=enabled_sources,
            vang_today_url=_first_non_empty_env(
                "VANG_TODAY_URL", default=DEFAULT_VANG_TODAY_URL
            ),
            gold_api_url=_first_non_empty_env(
                "GOLD_API_URL", default=DEFAULT_GOLD_API_URL
            ),
            request_timeout_seconds=_parse_positive_float("REQUEST_TIMEOUT_SECONDS", 10.0),
            ingest_timeout_seconds=_parse_positive_float("INGEST_TIMEOUT_SECONDS", 10.0),
            max_attempts=max_attempts,
            backoff_base_seconds=_parse_positive_float("BACKOFF_BASE_SECONDS", 1.0),
            max_retry_after_seconds=_parse_positive_float("MAX_RETRY_AFTER_SECONDS", 60.0),
            quarantine_dir=quarantine_path,
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        )


def configure_logging(
    level: str = "INFO",
    secrets: Iterable[str] = (),
) -> SensitiveDataFilter:
    """Configure collector stdout logging with secret redaction."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger = logging.getLogger("collector")
    root_logger.setLevel(numeric_level)
    root_logger.propagate = False

    secret_filter = SensitiveDataFilter(secrets)

    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = RedactingFormatter(
            secret_filter,
            fmt="%(asctime)sZ %(levelname)s %(name)s - %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        formatter.converter = time.gmtime
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)

    for handler in root_logger.handlers:
        handler.setLevel(numeric_level)
        existing_filters = [f for f in handler.filters if isinstance(f, SensitiveDataFilter)]
        if existing_filters:
            for existing in existing_filters:
                existing.update_secrets(secrets)
        else:
            handler.addFilter(secret_filter)

    return secret_filter
