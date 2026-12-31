import json
from pathlib import Path

import pytest


@pytest.fixture
def sample():
    return json.loads((Path(__file__).parent.parent / "sample_puzzle.json").read_text(encoding="utf-8"))
