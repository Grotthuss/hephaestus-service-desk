import pandas as pd
import plotly.express as px
from plotly.graph_objects import Figure


def sla_figure(dept_stats: pd.DataFrame) -> Figure:

    stats = dept_stats.dropna(
        subset=["on_time_share"]
    ).sort_values("on_time_share")

    if stats.empty:
        title = "No SLA compliance data available"
    else:
        lowest = stats.iloc[0]
        highest = stats.iloc[-1]

        title = (
            f"{highest['display_name']} meets its target "
            f"{highest['on_time_share']:.0%} of the time; "
            f"{lowest['display_name']} "
            f"{lowest['on_time_share']:.0%}"
        )

    fig = px.bar(
        stats,
        x="on_time_share",
        y="display_name",
        orientation="h",
        title=title,
        labels={
            "on_time_share": "Tickets resolved on time",
            "display_name": "Department",
            "sla_days": "Target days",
            "median_days_to_close": "Median closing days",
            "closed_with_date": "Tickets with closing dates",
        },
        hover_data=[
            "sla_days",
            "median_days_to_close",
            "closed_with_date",
        ],
    )

    fig.update_xaxes(
        range=[0, 1],
        tickformat=".0%",
    )

    return fig

def dashboard_html(dept_stats: pd.DataFrame) -> str:
    return sla_figure(dept_stats).to_html(
        include_plotlyjs=True
    )