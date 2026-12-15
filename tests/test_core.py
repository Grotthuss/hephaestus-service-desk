import ast
from datetime import UTC, datetime
from pathlib import Path

import pytest

from hephaestus.desk import FixItDesk
from hephaestus.model import ReadOnlyTicketError, Ticket
from hephaestus.storage import (
    ConfigError,
    JsonReportStorage,
    MemoryReportStorage,
    load_config,
)
from tests.conftest import FakeClock


@pytest.mark.parametrize(
    "closed_at",
    [
        None,
        datetime(2026, 1, 5, tzinfo=UTC),
    ],
)
def test_ticket_round_trip(closed_at: datetime | None) -> None:
    ticket = Ticket(
        ticket_id=1,
        description="Broken streetlight",
        department="lights_signs",
        status="Closed" if closed_at else "Open",
        created_at=datetime(
            2026, 1, 1, tzinfo=UTC
        ),
        closed_at=closed_at,
        source="web",
    )

    data = ticket.to_dict()
    restored = Ticket.from_dict(data)

    assert restored == ticket


@pytest.mark.parametrize(
    "status, expected",
    [
        ("Open", True),
        ("Acknowledged", True),
        ("Closed", False),
        ("Archived", False),
    ],
)
def test_is_open(status: str, expected: bool) -> None:
    ticket = Ticket(
        ticket_id=1,
        description="Broken streetlight",
        department="lights_signs",
        status=status,
        created_at=datetime(
            2026, 1, 1, tzinfo=UTC
        ),
    )

    assert ticket.is_open == expected



def test_report(clock: FakeClock) -> None:
    storage = MemoryReportStorage()
    desk = FixItDesk(storage, clock=clock)

    archive = Ticket(
        ticket_id=100,
        description="Old pothole",
        department="streets",
        status="Open",
        created_at=clock(),
        source="archive",
    )

    desk.load_archive([archive])

    ticket = desk.report(
        "Broken streetlight",
        "lights_signs",
    )

    assert ticket.ticket_id == 101
    assert ticket.created_at == clock()
    assert ticket.status == "Open"
    assert ticket.source == "web"
    assert ticket.closed_at is None


def test_set_status(clock: FakeClock) -> None:
    desk = FixItDesk(
        MemoryReportStorage(),
        clock=clock,
    )

    ticket = desk.report(
        "Broken streetlight",
        "lights_signs",
    )

    clock.advance(3)

    desk.set_status(ticket.ticket_id, "Closed")

    assert ticket.status == "Closed"
    assert ticket.closed_at == clock()

    desk.set_status(ticket.ticket_id, "Open")

    assert ticket.status == "Open"
    assert ticket.closed_at is None

def test_archive_read_only(clock: FakeClock) -> None:
    desk = FixItDesk(
        MemoryReportStorage(),
        clock=clock,
    )

    archive = Ticket(
        ticket_id=100,
        description="Old pothole",
        department="streets",
        status="Open",
        created_at=clock(),
        source="archive",
    )

    desk.load_archive([archive])

    with pytest.raises(ReadOnlyTicketError):
        desk.set_status(100, "Closed")

    assert archive.status == "Open"



def test_list_tickets(clock: FakeClock) -> None:
    desk = FixItDesk(
        MemoryReportStorage(),
        clock=clock,
    )

    first = desk.report("First report", "trash")

    clock.advance(1)

    second = desk.report("Second report", "streets")

    clock.advance(1)

    third = desk.report("Third report", "trash")

    desk.set_status(first.ticket_id, "Closed")

    assert desk.list_tickets() == [
        third, second, first
    ]

    assert desk.list_tickets(
        department="trash"
    ) == [third, first]

    assert desk.list_tickets(
        status="Open"
    ) == [third, second]

    assert desk.list_tickets(
        department="trash",
        status="Open",
    ) == [third]

    assert desk.list_tickets(limit=1) == [third]


def test_json_persistence(
    tmp_path: Path,
    clock: FakeClock,
) -> None:
    path = tmp_path / "reports.json"

    storage = JsonReportStorage(path)
    desk = FixItDesk(storage, clock=clock)

    archive = Ticket(
        ticket_id=100,
        description="Old pothole",
        department="streets",
        status="Open",
        created_at=clock(),
        source="archive",
    )

    desk.load_archive([archive])

    ticket = desk.report(
        "Broken streetlight",
        "lights_signs",
    )

    clock.advance(2)

    desk.set_status(ticket.ticket_id, "Closed")

    restarted_storage = JsonReportStorage(path)

    restarted_desk = FixItDesk(
        restarted_storage,
        clock=clock,
    )

    restarted_desk.load_reports()

    assert restarted_desk.get(ticket.ticket_id) == ticket

    assert restarted_desk.records() == [
        ticket.to_dict()
    ]

def test_missing_reports_file(tmp_path: Path) -> None:
    path = tmp_path / "reports.json"

    storage = JsonReportStorage(path)

    assert storage.load() == []


@pytest.mark.parametrize(
    "content",
    [
        "invalid JSON",
        '{"ticket_id": 1}',
    ],
)
def test_corrupt_reports_file(
    tmp_path: Path,
    content: str,
) -> None:
    path = tmp_path / "reports.json"

    path.write_text(content, encoding="utf-8")

    storage = JsonReportStorage(path)

    assert storage.load() == []


@pytest.mark.parametrize(
    "content",
    [
        None,
        "invalid JSON",
        "[]",
        '{"archive_file": "tickets.parquet"}',
    ],
)
def test_config_errors(
    tmp_path: Path,
    content: str | None,
) -> None:
    path = tmp_path / "config.json"

    if content is not None:
        path.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigError):
        load_config(path)



def test_core_imports() -> None:
    forbidden = {
        "pandas", "numpy", "plotly",
        "fastapi", "pydantic",
    }

    package = Path(__file__).resolve().parents[1] / "hephaestus"

    for filename in ("model.py", "storage.py", "desk.py"):
        tree = ast.parse(
            (package / filename).read_text(encoding="utf-8")
        )

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden


            elif isinstance(node, ast.ImportFrom) and node.module is not None:

                assert node.module.split(".")[0] not in forbidden
