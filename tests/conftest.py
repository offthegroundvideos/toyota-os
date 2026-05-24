import json
import sys
from pathlib import Path

import pytest

# Make `ui/server.py` importable as `server` without installation
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ui"))

import server  # noqa: E402


@pytest.fixture(scope="session")
def gold_payloads():
    path = Path(__file__).resolve().parent.parent / "fixtures" / "toyota_os_gold_test_payloads.json"
    return json.loads(path.read_text(encoding="utf-8"))
