from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from hephaestus.model import ReadOnlyTicketError, Ticket, TicketNotFoundError
from hephaestus.storage import ReportStorage


def utc_now() -> datetime:
    return datetime.now(UTC)


class FixItDesk:
    def __init__(
        self,
        storage: ReportStorage,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.storage = storage
        self.clock = clock
        self.tickets: dict[int, Ticket] = {}

    def load_archive(self, tickets: list[Ticket]) -> None:
        for ticket in tickets:
            self.tickets[ticket.ticket_id] = ticket

    def load_reports(self) -> None:
        for record in self.storage.load():
            ticket = Ticket.from_dict(record)
            self.tickets[ticket.ticket_id] = ticket


    def _save_reports(self) -> None:
        records = [
            ticket.to_dict()
            for ticket in self.tickets.values()
            if ticket.source == "web"
        ]

        self.storage.save(records)

    def report(self, description: str, department: str) -> Ticket:
        ticket_id = max(self.tickets, default=0) + 1

        ticket = Ticket(
            ticket_id=ticket_id,
            description=description,
            department=department,
            status="Open",
            created_at=self.clock(),
            source="web",
        )

        self.tickets[ticket_id] = ticket
        self._save_reports()

        return ticket

    def get(self, ticket_id: int) -> Ticket:
        if ticket_id not in self.tickets:
            raise TicketNotFoundError(ticket_id)

        return self.tickets[ticket_id]

    def list_tickets(
        self,
        *,
        department: str | None = None,
        status: str | None = None,
        limit: int = 20,
    ) -> list[Ticket]:

        tickets = list(self.tickets.values())

        if department is not None:
            tickets = [
                ticket for ticket in tickets
                if ticket.department == department
            ]

        if status is not None:
            tickets = [
                ticket for ticket in tickets
                if ticket.status == status
            ]

        tickets.sort(
            key=lambda ticket: (ticket.created_at, ticket.ticket_id),
            reverse=True,
        )

        return tickets[:limit]

    def set_status(self, ticket_id: int, status: str) -> Ticket:
        ticket = self.get(ticket_id)

        if ticket.source != "web":
            raise ReadOnlyTicketError(ticket_id)

        ticket.status = status

        if status == "Closed":
            if ticket.closed_at is None:
                ticket.closed_at = self.clock()

        elif status in ("Open", "Acknowledged"):
            ticket.closed_at = None

        self._save_reports()

        return ticket

    def records(self) -> list[dict[str, Any]]:
        return [
            ticket.to_dict()
            for ticket in self.tickets.values()
        ]



