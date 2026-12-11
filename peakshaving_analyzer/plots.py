from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from peakshaving_analyzer.summary import COST_LABELS, create_summary

if TYPE_CHECKING:
    from peakshaving_analyzer.output import Results

# categorical colors in fixed order, every quantity keeps its color in all figures
GRID_COLOR = "#257de0"
REFERENCE_COLOR = "#f47230"
STORAGE_COLOR = "#00b894"
PV_COLOR = "#f2a600"
LOAD_COLOR = "#666666"
COST_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]

LINE_WIDTH = 2
TEMPLATE = "plotly_white"


def _finish(fig: go.Figure, show: bool) -> go.Figure:
    if show:
        fig.show()
    return fig


def plot_load_duration_curve(results: Results, show: bool = True) -> go.Figure:
    """Load duration curve of the grid usage with and without measures."""
    hours = np.arange(len(results.grid_usage_kw)) * results.hours_per_timestep

    fig = go.Figure()
    for name, values, color in [
        ("Without measures", results.reference_grid_usage_kw, REFERENCE_COLOR),
        ("With measures", results.grid_usage_kw, GRID_COLOR),
    ]:
        fig.add_trace(
            go.Scatter(
                x=hours,
                y=np.sort(np.asarray(values, dtype=float))[::-1],
                name=name,
                mode="lines",
                line=dict(color=color, width=LINE_WIDTH),
                hovertemplate="%{y:,.1f} kW for %{x:,.0f} h<extra>" + name + "</extra>",
            )
        )

    fig.update_layout(
        title=f"Load duration curve of grid usage: {results.name}",
        xaxis_title="Duration in h",
        yaxis_title="Grid usage in kW",
        template=TEMPLATE,
        hovermode="x unified",
    )
    return _finish(fig, show)


def plot_costs(results: Results, show: bool = True) -> go.Figure:
    """Stacked yearly costs with and without measures."""
    costs = create_summary(results)["costs_eur_per_year"]
    categories = ["Without measures", "With measures"]

    fig = go.Figure()
    for (key, label), color in zip([(k, v) for k, v in COST_LABELS.items() if k != "total"], COST_COLORS, strict=True):
        values = costs[key]
        if max(abs(v) for v in values) < 1e-6:
            continue
        fig.add_trace(
            go.Bar(
                x=categories,
                y=values,
                name=label,
                marker=dict(color=color, line=dict(color="white", width=2)),
                hovertemplate="%{y:,.0f} EUR/a<extra>" + label + "</extra>",
            )
        )

    totals = costs["total"]
    fig.add_trace(
        go.Scatter(
            x=categories,
            y=totals,
            mode="text",
            text=[f"{v:,.0f} EUR/a" for v in totals],
            textposition="top center",
            showlegend=False,
            hoverinfo="skip",
        )
    )

    fig.update_layout(
        title=f"Yearly costs: {results.name}",
        yaxis_title="Costs in EUR/a",
        barmode="stack",
        bargap=0.5,
        template=TEMPLATE,
    )
    return _finish(fig, show)


def plot_peak_day(results: Results, show: bool = True) -> go.Figure:
    """Power flows and state of charge on the day with the highest grid usage without measures."""
    steps_per_day = round(24 / results.hours_per_timestep)
    peak_step = int(np.argmax(np.asarray(results.reference_grid_usage_kw, dtype=float)))
    start = (peak_step // steps_per_day) * steps_per_day
    day = slice(start, start + steps_per_day)

    ts_df = results.timeseries_to_df().iloc[day]
    if ts_df["timestamp"].notna().all():
        x = ts_df["timestamp"]
        day_label = f"{x.iloc[0]:%Y-%m-%d}"
    else:
        x = ts_df.index * results.hours_per_timestep
        day_label = f"day {start // steps_per_day + 1}"

    pv_kw = ts_df["existing_pv_generation_kw"].fillna(0) + ts_df["new_pv_generation_kw"].fillna(0)

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.7, 0.3],
        vertical_spacing=0.08,
        subplot_titles=("Power in kW", "State of charge in kWh"),
    )

    power_traces = [
        ("Load", ts_df["consumption_kw"], LOAD_COLOR, "dot"),
        ("Grid usage without measures", ts_df["reference_grid_usage_kw"], REFERENCE_COLOR, "solid"),
        ("Grid usage with measures", ts_df["grid_usage_kw"], GRID_COLOR, "solid"),
        ("Storage discharge", ts_df["storage_discharge_kw"], STORAGE_COLOR, "solid"),
        ("Storage charge", ts_df["storage_charge_kw"], STORAGE_COLOR, "dash"),
        ("PV generation", pv_kw, PV_COLOR, "solid"),
    ]
    for name, values, color, dash in power_traces:
        if name.startswith(("Storage", "PV")) and values.abs().max() < 1e-6:
            continue
        if name == "Grid usage without measures" and np.allclose(values, ts_df["consumption_kw"]):
            continue  # identical to load without existing pv
        fig.add_trace(
            go.Scatter(
                x=x,
                y=values,
                name=name,
                mode="lines",
                line=dict(color=color, width=LINE_WIDTH, dash=dash),
                hovertemplate="%{y:,.1f} kW<extra>" + name + "</extra>",
            ),
            row=1,
            col=1,
        )

    fig.add_trace(
        go.Scatter(
            x=x,
            y=ts_df["storage_soc_kwh"],
            name="State of charge",
            mode="lines",
            line=dict(color=STORAGE_COLOR, width=LINE_WIDTH),
            hovertemplate="%{y:,.1f} kWh<extra>State of charge</extra>",
            showlegend=False,
        ),
        row=2,
        col=1,
    )

    fig.update_layout(
        title=f"Day with the highest peak load ({day_label}): {results.name}",
        template=TEMPLATE,
        hovermode="x unified",
    )
    return _finish(fig, show)
