from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

COLLECTOR_DIR = Path(__file__).resolve().parent.parent
if str(COLLECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(COLLECTOR_DIR))


@pytest.fixture
def vang_today_sample() -> dict[str, Any]:
    sample_path = COLLECTOR_DIR / "fixtures" / "vang_today_raw_sample.json"
    return json.loads(sample_path.read_text(encoding="utf-8"))


@pytest.fixture
def gold_api_sample() -> dict[str, Any]:
    sample_path = COLLECTOR_DIR / "fixtures" / "gold_api_raw_sample.json"
    return json.loads(sample_path.read_text(encoding="utf-8"))
