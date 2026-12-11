from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from peakshaving_analyzer import plots
from peakshaving_analyzer.summary import COST_LABELS, INVEST_LABELS, create_summary

if TYPE_CHECKING:
    from peakshaving_analyzer.output import Results

CSS = """
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color: #191919; background: #f5f5f5;
       margin: 0; line-height: 1.4; }
main { max-width: 1100px; margin: 0 auto; padding: 24px; }
h1 { font-size: 1.6em; margin: 0 0 4px; }
h2 { font-size: 1.15em; margin: 0 0 12px; }
.meta { color: #666666; margin-bottom: 24px; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 24px; }
.tile, section { background: #ffffff; border: 1px solid #e3e3e3; border-radius: 8px; padding: 16px; }
.tile .label { color: #666666; font-size: 0.9em; }
.tile .value { font-size: 1.6em; font-weight: 600; margin-top: 4px; }
.tile .note { color: #666666; font-size: 0.85em; }
.columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 12px; margin-bottom: 12px; }
section { margin-bottom: 12px; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td { padding: 4px 8px; border-bottom: 1px solid #ededed; }
th { text-align: left; color: #666666; font-weight: 500; }
td.num, th.num { text-align: right; white-space: nowrap; }
tr.total td { font-weight: 600; border-top: 2px solid #c8c8c8; }
.hint { color: #666666; font-size: 0.85em; margin-top: 8px; }
"""


def _num(value: float | None, decimals: int = 0) -> str:
    return "-" if value is None else f"{value:,.{decimals}f}"


def _tile(label: str, value: str, note: str = "") -> str:
    note_html = f'<div class="note">{html.escape(note)}</div>' if note else ""
    return (
        f'<div class="tile"><div class="label">{html.escape(label)}</div>'
        f'<div class="value">{html.escape(value)}</div>{note_html}</div>'
    )


def _table(rows: list[tuple[str, str, str]]) -> str:
    body = "".join(
        f'<tr><td>{html.escape(label)}</td><td class="num">{html.escape(value)}</td><td>{html.escape(unit)}</td></tr>'
        for label, value, unit in rows
    )
    return f"<table>{body}</table>"


def _cost_table(costs: dict) -> str:
    head = (
        '<tr><th>EUR/a</th><th class="num">without measures</th>'
        '<th class="num">with measures</th><th class="num">difference</th></tr>'
    )
    rows = []
    for key, label in COST_LABELS.items():
        without, with_ = costs[key]
        if key != "total" and abs(without) < 1e-6 and abs(with_) < 1e-6:
            continue
        css_class = ' class="total"' if key == "total" else ""
        rows.append(
            f"<tr{css_class}><td>{html.escape(label)}</td><td class='num'>{_num(without)}</td>"
            f"<td class='num'>{_num(with_)}</td><td class='num'>{_num(with_ - without)}</td></tr>"
        )
    return f"<table>{head}{''.join(rows)}</table>"


def create_html_report(results: Results, include_plotlyjs: bool | str = True) -> str:
    """Creates a self-contained HTML report with summary and interactive figures.

    Args:
        results (Results): The results of an optimization.
        include_plotlyjs (bool | str): True embeds plotly.js, so the report also works offline
            (adds about 4 MB). "cdn" loads it from the internet instead.

    Returns:
        str: The HTML document.
    """
    summary = create_summary(results)
    name = html.escape(str(results.name))

    reference_note = "incl. existing PV" if summary["reference_includes_existing_pv"] else ""
    tiles = "".join(
        [
            _tile(
                "Peak load reduction",
                f"{_num(summary['peak_reduction_kw'], 1)} kW",
                f"{_num(summary['peak_reduction_percent'], 1)} %, "
                f"{_num(summary['reference_peak_kw'], 1)} → {_num(summary['peak_kw'], 1)} kW",
            ),
            _tile("Yearly savings", f"{_num(summary['savings_eur_per_year'])} EUR", "incl. annuities"),
            _tile("Investment", f"{_num(summary['invest_eur']['total'])} EUR"),
            _tile("Simple payback period", f"{_num(summary['payback_period_years'], 1)} a"),
        ]
    )

    load_profile = _table(
        [
            ("Consumption", _num(summary["consumption_kwh_per_year"]), "kWh/a"),
            ("Peak load", _num(summary["peak_load_kw"], 1), "kW"),
            ("Full load hours", _num(summary["full_load_hours_h"]), "h"),
        ]
    )

    peak_rows = [
        (
            "Without measures" + (f" ({reference_note})" if reference_note else ""),
            _num(summary["reference_peak_kw"], 1),
        ),
        ("With measures", _num(summary["peak_kw"], 1)),
        ("Reduction", _num(summary["peak_reduction_kw"], 1)),
    ]
    peak_load = _table([(label, value, "kW") for label, value in peak_rows])

    systems = [
        ("Battery storage", summary["storage_capacity_kwh"], "kWh"),
        ("Inverter", summary["inverter_capacity_kw"], "kW"),
        ("New PV system", summary["new_pv_capacity_kwp"], "kWp"),
    ]
    built_rows = [(label, _num(value, 1), unit) for label, value, unit in systems if value and value > 1e-6]
    built_systems = _table(built_rows) if built_rows else "<p>none</p>"

    invest_rows = [
        (label, _num(summary["invest_eur"][key]), "EUR")
        for key, label in INVEST_LABELS.items()
        if key == "total" or summary["invest_eur"][key] > 1e-6
    ]
    invest_rows.append(
        (
            "Simple payback period",
            _num(summary["payback_period_years"], 1),
            "a",
        )
    )
    investment = _table(invest_rows)

    figures = [
        plots.plot_load_duration_curve(results, show=False),
        plots.plot_costs(results, show=False),
        plots.plot_peak_day(results, show=False),
    ]
    figure_html = ""
    for i, fig in enumerate(figures):
        fig.update_layout(margin=dict(t=90, l=60, r=20, b=50))
        figure_html += "<section>" + fig.to_html(
            full_html=False, include_plotlyjs=include_plotlyjs if i == 0 else False, config={"displaylogo": False}
        )
        figure_html += "</section>"

    created = datetime.now().strftime("%Y-%m-%d %H:%M")
    reference_hint = (
        "The reference without measures is the site without storage and new PV system"
        + (", the existing PV system is kept" if reference_note else "")
        + ". The payback period is the investment divided by the yearly savings of energy and grid costs."
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Peak shaving analysis: {name}</title>
<style>{CSS}</style>
</head>
<body>
<main>
<h1>Peak shaving analysis: {name}</h1>
<div class="meta">Optimization {html.escape(str(results.optimization_id))} · created {created}</div>
<div class="tiles">{tiles}</div>
<div class="columns">
<section><h2>Load profile</h2>{load_profile}</section>
<section><h2>Peak load drawn from the grid</h2>{peak_load}</section>
<section><h2>Built systems</h2>{built_systems}</section>
</div>
<section><h2>Yearly costs</h2>{_cost_table(summary["costs_eur_per_year"])}</section>
<section><h2>Investment</h2>{investment}<p class="hint">{html.escape(reference_hint)}</p></section>
{figure_html}
</main>
</body>
</html>
"""


def write_html_report(results: Results, path: str | Path, include_plotlyjs: bool | str = True) -> Path:
    path = Path(path)
    path.write_text(create_html_report(results, include_plotlyjs=include_plotlyjs), encoding="utf-8")
    return path
