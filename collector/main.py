from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

COLLECTOR_DIR = Path(__file__).resolve().parent
if str(COLLECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(COLLECTOR_DIR))

from config import CollectorConfig, configure_logging  # noqa: E402
from schemas.price_record import (  # noqa: E402
    IngestBatch,
    PriceRecord,
    format_utc_iso8601,
    generate_batch_id,
)
from services.fetch_service import FetchService, build_sources  # noqa: E402
from services.ingest_client import IngestClient, IngestError  # noqa: E402
from services.normalize_service import NormalizeService  # noqa: E402
from sources.base import BaseSource  # noqa: E402

REPLAY_SOURCE_ID = "historical-replay"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_PARTIAL = 2


def _build_ingest_client(config: CollectorConfig) -> IngestClient:
    return IngestClient(
        ingest_url=config.resolved_ingest_url,
        internal_api_token=config.internal_api_token,
        timeout_seconds=config.ingest_timeout_seconds,
        max_attempts=config.max_attempts,
        backoff_base_seconds=config.backoff_base_seconds,
        max_retry_after_seconds=config.max_retry_after_seconds,
    )


def _log_run_summary(
    logger: logging.Logger,
    *,
    mode: str,
    started_at: str,
    finished_at: str,
    sources: Sequence[str],
    fetched: int,
    normalized: int,
    sent: int,
    rejected: int,
    duration_ms: float,
    exit_code: int,
    max_latency_seconds: float | None = None,
) -> None:
    logger.info(
        "Run summary mode=%s started_at=%s finished_at=%s sources=%s "
        "fetched=%d normalized=%d sent=%d rejected=%d max_latency_s=%s "
        "duration_ms=%.2f exit_code=%d",
        mode,
        started_at,
        finished_at,
        ",".join(sources) if sources else "none",
        fetched,
        normalized,
        sent,
        rejected,
        f"{max_latency_seconds:.2f}" if max_latency_seconds is not None else "n/a",
        duration_ms,
        exit_code,
    )


def _resolve_fixture_path(raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_file():
        return candidate
    relative_to_collector = COLLECTOR_DIR / candidate
    if relative_to_collector.is_file():
        return relative_to_collector
    return candidate


def _load_replay_items(fixture_path: Path) -> list[dict[str, Any]]:
    if not fixture_path.is_file():
        raise FileNotFoundError(f"Replay fixture file not found: {fixture_path}")

    raw_text = fixture_path.read_text(encoding="utf-8")
    data = json.loads(raw_text)

    if isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("items"), list):
        items = data["items"]
    else:
        raise ValueError(
            "Replay fixture must be a JSON array or an object containing an 'items' array"
        )

    if not items:
        raise ValueError("Replay fixture contains no items")
    return items


def _group_records_for_replay(records: list[PriceRecord]) -> list[list[PriceRecord]]:
    grouped: dict[str, list[PriceRecord]] = defaultdict(list)
    for record in records:
        grouped[record.observed_at].append(record)
    return [grouped[ts] for ts in sorted(grouped.keys())]


def run_once(
    config: CollectorConfig,
    *,
    dry_run: bool = False,
    sources: Sequence[BaseSource] | None = None,
    ingest_client: IngestClient | None = None,
    now_fn: Callable[[], datetime] | None = None,
) -> int:
    logger = logging.getLogger("collector.main")
    clock = now_fn or (lambda: datetime.now(timezone.utc))
    started_mono = time.monotonic()
    started_at = format_utc_iso8601(clock())

    active_sources = list(sources) if sources is not None else build_sources(config)
    source_names = [src.source_id for src in active_sources]

    fetched_count = 0
    normalized_count = 0
    sent_count = 0
    rejected_count = 0
    max_latency_seconds: float | None = None
    exit_code = EXIT_ERROR

    try:
        fetch_result = FetchService().fetch_all(active_sources, now_fn=clock)
        fetched_count = len(fetch_result.raw_records)

        norm_result = NormalizeService().normalize(
            fetch_result.raw_records,
            collected_at=fetch_result.collected_at,
            quarantine_dir=config.quarantine_dir,
        )
        normalized_count = norm_result.normalized_count
        rejected_count = norm_result.rejected_count
        max_latency_seconds = norm_result.max_latency_seconds

        if not norm_result.valid_records:
            logger.error(
                "No valid records normalized (failed_sources=%d, rejected=%d)",
                len(fetch_result.failed_sources),
                rejected_count,
            )
            exit_code = EXIT_ERROR
            return exit_code

        batch = IngestBatch(
            batch_id=generate_batch_id(clock()),
            items=norm_result.valid_records,
        )

        if dry_run:
            print(json.dumps(batch.to_dict(), ensure_ascii=False, indent=2))
            exit_code = EXIT_PARTIAL if fetch_result.failed_sources else EXIT_OK
            return exit_code

        client = ingest_client or _build_ingest_client(config)
        ingest_result = client.send_batch(batch)
        sent_count = ingest_result.sent_count
        exit_code = EXIT_PARTIAL if fetch_result.failed_sources else EXIT_OK
        return exit_code
    except IngestError as exc:
        logger.error("Backend ingest failed: %s", exc)
        exit_code = EXIT_ERROR
        return exit_code
    finally:
        finished_at = format_utc_iso8601(clock())
        duration_ms = round((time.monotonic() - started_mono) * 1000.0, 2)
        _log_run_summary(
            logger,
            mode="once",
            started_at=started_at,
            finished_at=finished_at,
            sources=source_names,
            fetched=fetched_count,
            normalized=normalized_count,
            sent=sent_count,
            rejected=rejected_count,
            duration_ms=duration_ms,
            exit_code=exit_code,
            max_latency_seconds=max_latency_seconds,
        )


def run_replay(
    config: CollectorConfig,
    fixture_arg: str,
    *,
    dry_run: bool = False,
    replay_delay_seconds: float = 0.0,
    ingest_client: IngestClient | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    now_fn: Callable[[], datetime] | None = None,
) -> int:
    logger = logging.getLogger("collector.main")
    clock = now_fn or (lambda: datetime.now(timezone.utc))
    started_mono = time.monotonic()
    started_at = format_utc_iso8601(clock())

    fetched_count = 0
    normalized_count = 0
    sent_count = 0
    rejected_count = 0
    max_latency_seconds: float | None = None
    exit_code = EXIT_ERROR

    try:
        fixture_path = _resolve_fixture_path(fixture_arg)
        raw_items = _load_replay_items(fixture_path)
        fetched_count = len(raw_items)

        collected_at = format_utc_iso8601(clock())
        norm_result = NormalizeService().normalize(
            raw_items,
            collected_at=collected_at,
            force_source=REPLAY_SOURCE_ID,
            quarantine_dir=config.quarantine_dir,
        )
        normalized_count = norm_result.normalized_count
        rejected_count = norm_result.rejected_count
        max_latency_seconds = norm_result.max_latency_seconds

        if not norm_result.valid_records:
            logger.error("Replay fixture produced 0 valid records (rejected=%d)", rejected_count)
            exit_code = EXIT_ERROR
            return exit_code

        groups = _group_records_for_replay(norm_result.valid_records)
        base_dt = clock()
        batches = [
            IngestBatch(
                batch_id=generate_batch_id(base_dt + timedelta(seconds=idx)),
                items=group,
            )
            for idx, group in enumerate(groups)
        ]

        if dry_run:
            print(
                json.dumps(
                    [batch.to_dict() for batch in batches],
                    ensure_ascii=False,
                    indent=2,
                )
            )
            exit_code = EXIT_OK
            return exit_code

        client = ingest_client or _build_ingest_client(config)
        for idx, batch in enumerate(batches):
            if idx > 0 and replay_delay_seconds > 0:
                sleep_fn(replay_delay_seconds)
            result = client.send_batch(batch)
            sent_count += result.sent_count

        exit_code = EXIT_OK
        return exit_code
    except (FileNotFoundError, json.JSONDecodeError, ValueError, IngestError) as exc:
        logger.error("Replay failed: %s", exc)
        exit_code = EXIT_ERROR
        return exit_code
    finally:
        finished_at = format_utc_iso8601(clock())
        duration_ms = round((time.monotonic() - started_mono) * 1000.0, 2)
        _log_run_summary(
            logger,
            mode="replay",
            started_at=started_at,
            finished_at=finished_at,
            sources=[REPLAY_SOURCE_ID],
            fetched=fetched_count,
            normalized=normalized_count,
            sent=sent_count,
            rejected=rejected_count,
            duration_ms=duration_ms,
            exit_code=exit_code,
            max_latency_seconds=max_latency_seconds,
        )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Gold market data collector for Ubuntu Server multi-node monitor.",
    )
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--once",
        action="store_true",
        help="Run a single fetch-normalize-ingest cycle and exit.",
    )
    mode_group.add_argument(
        "--replay",
        metavar="FIXTURE_PATH",
        help="Replay a historical/demo fixture JSON with source='historical-replay'.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and normalize data without sending HTTP POST to Backend.",
    )
    parser.add_argument(
        "--replay-delay",
        type=float,
        default=0.0,
        help="Optional delay in seconds between replay timestamp batches (default: 0.0).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.replay_delay < 0:
        parser.error("--replay-delay must be >= 0")

    try:
        config = CollectorConfig.from_env()
    except ValueError as exc:
        configure_logging("INFO")
        logging.getLogger("collector.main").error("Configuration error: %s", exc)
        return EXIT_ERROR

    configure_logging(config.log_level, secrets=[config.internal_api_token])

    if args.once:
        return run_once(config, dry_run=args.dry_run)
    return run_replay(
        config,
        args.replay,
        dry_run=args.dry_run,
        replay_delay_seconds=args.replay_delay,
    )


if __name__ == "__main__":
    raise SystemExit(main())
