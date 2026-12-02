from __future__ import annotations

from typing import Any

import pytest

from debitlab.lab.collections import run_seed
from debitlab.models import fraud


@pytest.fixture(scope="session")
def seed1() -> dict[str, Any]:
    return run_seed(1)


@pytest.fixture(scope="session")
def fraud1() -> dict[str, Any]:
    return fraud.run(1)
