from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from hephaestus.api import app, get_departments, get_desk
from hephaestus.desk import FixItDesk
from hephaestus.model import Ticket
from hephaestus.storage import MemoryReportStorage


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(
            2026, 1, 1, tzinfo=UTC
        )

    def __call__(self) -> datetime:
        return self.now

    def advance(self, days: int) -> None:
        self.now += timedelta(days=days)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def departments() -> pd.DataFrame:
    return pd.DataFrame({
        "department": [
            "trash", "streets", "lights_signs",
            "trees_parks", "nuisance",
        ],
        "display_name": [
            "Trash & Recycling",
            "Streets & Sidewalks",
            "Lights & Signs",
            "Trees & Parks",
            "Nuisance & Safety",
        ],
        "sla_days": [2, 5, 14, 10, 5],
    })

@pytest.fixture
def client(
    clock: FakeClock,
    departments: pd.DataFrame,
) -> Iterator[TestClient]:

    desk = FixItDesk(
        MemoryReportStorage(),
        clock=clock,
    )

    archive = Ticket(
        ticket_id=100,
        description="Old pothole",
        department="streets",
        status="Closed",
        created_at=clock() - timedelta(days=2),
        closed_at=clock() - timedelta(days=1),
        source="archive",
    )

    desk.load_archive([archive])

    app.dependency_overrides[get_desk] = lambda: desk

    app.dependency_overrides[get_departments] = (
        lambda: departments
    )

    test_client = TestClient(app)

    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()