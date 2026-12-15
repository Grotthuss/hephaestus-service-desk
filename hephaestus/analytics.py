from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from hephaestus.model import Ticket


def read_archive(path: str | Path) -> list[Ticket]:
    df = pd.read_parquet(path)

    tickets: list[Ticket] = []

    for row in df.to_dict(orient="records"):
        ticket = Ticket(
            ticket_id=int(row["ticket_id"]),
            description=(
                "" if pd.isna(row["description"])
                else row["description"]
            ),
            department=row["department"],
            status=row["status"],
            created_at=pd.Timestamp(row["created_at"]).to_pydatetime(),
            closed_at=(
                None if pd.isna(row["closed_at"])
                else pd.Timestamp(row["closed_at"]).to_pydatetime()
            ),
            source="archive",
        )

        tickets.append(ticket)

    return tickets

def read_departments(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path)

def tickets_frame(
    records: list[dict[str, Any]],
    departments: pd.DataFrame,
) -> pd.DataFrame:

    df = pd.DataFrame(
        records,
        columns=[
            "ticket_id",
            "description",
            "department",
            "status",
            "created_at",
            "closed_at",
            "source",
        ],
    )

    df["created_at"] = pd.to_datetime(
        df["created_at"], utc=True, format="ISO8601"
    )

    df["closed_at"] = pd.to_datetime(
        df["closed_at"], utc=True, format="ISO8601"
    )

    df = df.merge(
        departments,
        on="department",
        how="left",
        validate="many_to_one",
    )

    df["is_open"] = df["status"].isin(
        ["Open", "Acknowledged"]
    )

    df["days_to_close"] = (
        df["closed_at"] - df["created_at"]
                          ).dt.total_seconds() / 86400

    df["on_time"] = (
            df["days_to_close"] <= df["sla_days"]
    ).where(df["days_to_close"].notna())

    return df

def department_summary(
    frame: pd.DataFrame,
    departments: pd.DataFrame,
) -> pd.DataFrame:

    stats = frame.groupby("department").agg(
        tickets=("ticket_id", "count"),
        closed_with_date=("closed_at", "count"),
        median_days_to_close=("days_to_close", "median"),
        on_time_share=("on_time", "mean"),
    ).reset_index()

    stats = departments.merge(
        stats,
        on="department",
        how="left",
        validate="one_to_one",
    )

    stats["tickets"] = stats["tickets"].fillna(0).astype(int)

    stats["closed_with_date"] = (
        stats["closed_with_date"].fillna(0).astype(int)
    )

    return stats.sort_values("tickets", ascending=False)


def seasonal_peers(
    frame: pd.DataFrame,
) -> dict[str, tuple[str, float]]:

    monthly = (
        frame.assign(month=frame["created_at"].dt.month)
        .groupby(["department", "month"])
        .size()
        .unstack("month", fill_value=0)
        .reindex(columns=range(1, 13), fill_value=0)
    )

    if len(monthly) < 2:
        return {}

    matrix = monthly.to_numpy(dtype=np.float32)

    lengths = np.linalg.norm(
        matrix, axis=1, keepdims=True
    )

    unit = matrix / np.maximum(lengths, 1e-12)

    scores = unit @ unit.T

    names = monthly.index.tolist()

    peers: dict[str, tuple[str, float]] = {}

    for row in range(len(names)):
        ranked = np.argsort(scores[row])[::-1]

        for other in ranked:
            if other != row and scores[row, other] > 0:
                peers[str(names[row])] = (
                    str(names[other]),
                    round(float(scores[row, other]), 3),
                )
                break

    return peers


def summary(
    frame: pd.DataFrame,
    departments: pd.DataFrame,
) -> dict[str, Any]:

    stats = department_summary(frame, departments)
    peers = seasonal_peers(frame)

    by_department: list[dict[str, Any]] = []

    for row in stats.to_dict(orient="records"):
        department = row["department"]

        peer, similarity = peers.get(
            department, (None, None)
        )

        row["seasonal_peer"] = peer
        row["seasonal_similarity"] = similarity

        for column in (
            "median_days_to_close",
            "on_time_share",
        ):
            if pd.isna(row[column]):
                row[column] = None

        by_department.append({
            str(key): value for key, value in row.items()
        })

    return {
        "total": len(frame),
        "open": int(frame["is_open"].sum()),
        "web_reports": int(
            (frame["source"] == "web").sum()
        ),
        "missing_description_share": (
            float((frame["description"] == "").mean())
            if len(frame) > 0
            else 0.0
        ),
        "by_department": by_department,
    }