# Project Hephaestus

A FastAPI application for managing neighbourhood problem reports in Cambridge, Massachusetts. The application allows residents to submit reports, update their status, retrieve statistics and view an interactive SLA compliance dashboard.

## Setup and running

Install the project dependencies:

```bash
uv sync
```

Start the application:

```bash
make run
```

Run the quality checks and automated tests:

```bash
make ci
```

Alternatively, on Windows:

```powershell
uv run uvicorn main:app --reload
uv run python -m ruff check .
uv run python -m pyright
uv run python -m pytest
```

Interactive API documentation is available at:

http://127.0.0.1:8000/docs

## API examples

### GET /tickets

Retrieve open trash department tickets:

```bash
curl "http://127.0.0.1:8000/tickets?department=trash&status=Open&limit=5"
```

### POST /tickets

Create a new report:

```bash
curl -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{"description":"Broken streetlight","department":"lights_signs"}'
```

### PATCH /tickets/{ticket_id}

Close an existing web report:

```bash
curl -X PATCH http://127.0.0.1:8000/tickets/23144081 \
  -H "Content-Type: application/json" \
  -d '{"status":"Closed"}'
```

Replace the example ticket ID with the ID returned when creating a report.

### GET /stats

Retrieve ticket and department statistics:

```bash
curl http://127.0.0.1:8000/stats
```

### GET /dashboard

Retrieve the HTML dashboard:

```bash
curl http://127.0.0.1:8000/dashboard -o dashboard.html
```

The dashboard can also be opened directly in a browser and contains embedded Plotly JavaScript.

## Architecture

| Module | Layer | Responsibility |
|---|---|---|
| model.py | Core | Ticket dataclass and domain exceptions |
| storage.py | Core | Configuration and report persistence |
| desk.py | Core | Ticket management and business logic |
| analytics.py | Adapter | Data processing using pandas and NumPy |
| charts.py | Adapter | Plotly visualization and HTML generation |
| schemas.py | Adapter | Pydantic DTOs and validation |
| api.py | Adapter | FastAPI endpoints and dependency injection |
| main.py | Entry point | Exposes the FastAPI application |

The core modules are independent of pandas, NumPy, Plotly, FastAPI and Pydantic.

Storage and clock dependencies are injected into FixItDesk, allowing the application to be tested using in-memory storage and a simulated clock.

Historical tickets are read-only. Only web reports are persisted to the JSON file.

## Missing-value policy

| Column | Meaning | Handling |
|---|---|---|
| description | No description provided | Converted to an empty string, included in ticket counts and measured in missing_description_share |
| closed_at | Ticket is still open or has no recorded closing date | Excluded from median closing time and SLA compliance calculations |

Missing closing dates are not replaced with zero or the current date. Unavailable statistical values are represented as null in JSON responses.

## Analytical findings

The supplied historical archive has the following reference results:

- Of the 6,000 historical tickets, approximately 1.1% are open and 16.6% have missing descriptions.
- Trash & Recycling has the largest number of reports, with 2,170 tickets.
- Trash & Recycling has the highest SLA compliance at approximately 80%, while Lights & Signs has the lowest at approximately 58%.
- Trash & Recycling and Lights & Signs have highly similar seasonal reporting patterns, with a cosine similarity of 0.982.

## Data credit

City of Cambridge, Massachusetts — Commonwealth Connect Service Requests (SeeClickFix).

Source: https://data.cambridgema.gov

Dataset identifier: 2z9k-mv9g.

## Testing

The automated tests cover the domain model, ticket management, JSON persistence, configuration errors, architectural restrictions, analytics and API endpoints.

Tests use FakeClock, temporary files, in-memory storage and FastAPI dependency overrides to avoid modifying the application's real report file.

Quality checks: Ruff, Pyright and pytest.

## AI-use disclosure

ChatGPT was used throughout the development process to assist with implementation, explain Python concepts, suggest code, design automated tests and resolve Ruff and Pyright errors.

