from pathlib import Path

import pytest


@pytest.fixture
def apps_root():
    root = Path(__file__).resolve().parents[3]
    assert (root / "matches" / "domain").is_dir()
    return root
