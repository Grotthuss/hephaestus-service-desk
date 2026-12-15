from fastapi.testclient import TestClient


def test_ticket_endpoints(client: TestClient) -> None:
    response = client.post(
        "/tickets",
        json={
            "description": "Broken streetlight",
            "department": "lights_signs",
        },
    )

    assert response.status_code == 201

    ticket = response.json()
    ticket_id = ticket["ticket_id"]

    response = client.get(
        "/tickets",
        params={
            "department": "lights_signs",
            "status": "Open",
        },
    )

    assert response.status_code == 200
    assert response.json() == [ticket]

    response = client.patch(
        f"/tickets/{ticket_id}",
        json={"status": "Closed"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Closed"
    assert response.json()["closed_at"] is not None

    response = client.patch(
        f"/tickets/{ticket_id}",
        json={"status": "Open"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Open"
    assert response.json()["closed_at"] is None

    assert client.patch(
        "/tickets/100",
        json={"status": "Closed"},
    ).status_code == 409

    assert client.patch(
        "/tickets/999",
        json={"status": "Closed"},
    ).status_code == 404

    assert client.post(
        "/tickets",
        json={"description": "x", "department": "trash"},
    ).status_code == 422

    assert client.get(
        "/tickets", params={"limit": 101}
    ).status_code == 422

    assert client.patch(
        "/tickets/0",
        json={"status": "Closed"},
    ).status_code == 422

    assert client.patch(
        f"/tickets/{ticket_id}",
        json={"status": "Archived"},
    ).status_code == 422

def test_stats_and_dashboard(client: TestClient) -> None:
    response = client.post(
        "/tickets",
        json={
            "description": "Broken streetlight",
            "department": "lights_signs",
        },
    )

    assert response.status_code == 201

    response = client.get("/stats")

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["web_reports"] == 1

    response = client.get("/dashboard")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Plotly.newPlot" in response.text
    assert "plotly.js" in response.text.lower()