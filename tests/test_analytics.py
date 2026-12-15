from datetime import UTC, datetime, timedelta

import pandas as pd

from hephaestus.analytics import (
    seasonal_peers,
    summary,
    tickets_frame,
)
from hephaestus.model import Ticket


def test_summary(departments: pd.DataFrame) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)

    tickets = [
        Ticket(
            1, "First report", "trash", "Closed",
            start, start + timedelta(days=1),
        ),
        Ticket(
            2, "Second report", "trash", "Closed",
            start, start + timedelta(days=3),
        ),
        Ticket(
            3, "Third report", "trash", "Open",
            start,
        ),
    ]

    records = [ticket.to_dict() for ticket in tickets]

    frame = tickets_frame(records, departments)

    result = summary(frame, departments)

    trash = result["by_department"][0]

    assert result["total"] == 3
    assert result["open"] == 1
    assert trash["department"] == "trash"
    assert trash["sla_days"] == 2
    assert trash["closed_with_date"] == 2
    assert trash["median_days_to_close"] == 2.0
    assert trash["on_time_share"] == 0.5


def test_seasonal_peers() -> None:
    frame = pd.DataFrame({
        "department": [
            "trash", "trash",
            "streets", "streets",
            "nuisance",
        ],
        "created_at": pd.to_datetime([
            "2026-01-01",
            "2026-02-01",
            "2026-01-01",
            "2026-02-01",
            "2026-03-01",
        ], utc=True),
    })

    peers = seasonal_peers(frame)

    assert peers["trash"] == ("streets", 1.0)
    assert peers["streets"] == ("trash", 1.0)
    assert "nuisance" not in peers


