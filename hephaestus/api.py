from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.responses import HTMLResponse

from hephaestus.analytics import (
    department_summary,
    read_archive,
    read_departments,
    summary,
    tickets_frame,
)
from hephaestus.charts import dashboard_html
from hephaestus.desk import FixItDesk
from hephaestus.model import ReadOnlyTicketError, TicketNotFoundError
from hephaestus.schemas import (
    Department,
    StatsRead,
    TicketCreate,
    TicketRead,
    TicketStatus,
    TicketUpdate,
)
from hephaestus.storage import JsonReportStorage, load_config


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    config = load_config("config.json")

    storage = JsonReportStorage(config.reports_file)

    desk = FixItDesk(storage)

    desk.load_archive(
        read_archive(config.archive_file)
    )

    desk.load_reports()

    departments = read_departments(
        config.departments_file
    )

    app.state.desk = desk
    app.state.departments = departments

    yield


app = FastAPI(lifespan=lifespan)


def get_desk(request: Request) -> FixItDesk:
    return request.app.state.desk


def get_departments(request: Request) -> pd.DataFrame:
    return request.app.state.departments


DeskDep = Annotated[FixItDesk, Depends(get_desk)]

DepartmentsDep = Annotated[
    pd.DataFrame, Depends(get_departments)
]

@app.get("/tickets", response_model=list[TicketRead])
def list_tickets(
    desk: DeskDep,
    department: Department | None = None,
    status: TicketStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[TicketRead]:

    tickets = desk.list_tickets(
        department=department,
        status=status,
        limit=limit,
    )

    return [
        TicketRead.from_ticket(ticket)
        for ticket in tickets
    ]

@app.post(
    "/tickets",
    response_model=TicketRead,
    status_code=201,
)
def create_ticket(
    body: TicketCreate,
    desk: DeskDep,
) -> TicketRead:

    ticket = desk.report(
        description=body.description,
        department=body.department,
    )

    return TicketRead.from_ticket(ticket)


@app.patch(
    "/tickets/{ticket_id}",
    response_model=TicketRead,
)
def update_ticket(
    ticket_id: Annotated[int, Path(gt=0)],
    body: TicketUpdate,
    desk: DeskDep,
) -> TicketRead:

    try:
        ticket = desk.set_status(
            ticket_id,
            body.status,
        )

    except TicketNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        ) from e

    except ReadOnlyTicketError as e:
        raise HTTPException(
            status_code=409,
            detail=str(e),
        ) from e

    return TicketRead.from_ticket(ticket)

@app.get("/stats", response_model=StatsRead)
def get_stats(
    desk: DeskDep,
    departments: DepartmentsDep,
) -> StatsRead:

    frame = tickets_frame(
        desk.records(),
        departments,
    )

    return StatsRead.model_validate(
        summary(frame, departments)
    )


@app.get("/dashboard", response_class=HTMLResponse)
def get_dashboard(
    desk: DeskDep,
    departments: DepartmentsDep,
) -> str:

    frame = tickets_frame(
        desk.records(),
        departments,
    )

    stats = department_summary(
        frame,
        departments,
    )

    return dashboard_html(stats)