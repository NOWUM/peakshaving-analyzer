from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from peakshaving_analyzer.output import Results


def create_summary(results: Results) -> dict:
    """Key figures of an optimization compared to the reference without measures.

    The reference is the site without storage and new pv system (an existing pv system is kept).
    All costs are yearly costs, the payback period is the total investment divided by the
    yearly savings of operating costs (energy and grid costs).
    """
    hours_per_timestep = results.hours_per_timestep
    number_of_years = len(results.consumption_kw) * hours_per_timestep / 8760

    consumption_kwh = float(results.consumption_kw.sum() * hours_per_timestep / number_of_years)
    peak_load_kw = float(results.consumption_kw.max())

    peak_reduction_kw = results.reference_peak_kw - results.grid_capacity_kw
    peak_reduction_percent = 100 * peak_reduction_kw / results.reference_peak_kw if results.reference_peak_kw > 0 else 0

    operating_costs_eur = results.energy_costs_eur + results.grid_energy_costs_eur + results.grid_capacity_costs_eur
    operating_savings_eur = results.reference_total_yearly_costs_eur - operating_costs_eur
    if results.total_invest_eur > 0 and operating_savings_eur > 0:
        payback_period_years = results.total_invest_eur / operating_savings_eur
    else:
        payback_period_years = None

    return {
        "name": results.name,
        "consumption_kwh_per_year": consumption_kwh,
        "peak_load_kw": peak_load_kw,
        "full_load_hours_h": consumption_kwh / peak_load_kw if peak_load_kw > 0 else 0.0,
        "reference_includes_existing_pv": bool(results.existing_pv_generation_kw.sum() > 0),
        "reference_peak_kw": results.reference_peak_kw,
        "peak_kw": results.grid_capacity_kw,
        "peak_reduction_kw": peak_reduction_kw,
        "peak_reduction_percent": peak_reduction_percent,
        "storage_capacity_kwh": results.storage_capacity_kwh,
        "inverter_capacity_kw": results.inverter_capacity_kw,
        "new_pv_capacity_kwp": results.new_pv_capacity_kwp,
        "costs_eur_per_year": {
            "energy": (results.reference_energy_costs_eur, results.energy_costs_eur),
            "grid_energy": (results.reference_grid_energy_costs_eur, results.grid_energy_costs_eur),
            "grid_capacity": (results.reference_grid_capacity_costs_eur, results.grid_capacity_costs_eur),
            "storage_annuity": (0.0, results.storage_annuity_eur),
            "inverter_annuity": (0.0, results.inverter_annuity_eur),
            "new_pv_annuity": (0.0, results.new_pv_annuity_eur),
            "total": (results.reference_total_yearly_costs_eur, results.total_yearly_costs_eur),
        },
        "savings_eur_per_year": results.reference_total_yearly_costs_eur - results.total_yearly_costs_eur,
        "operating_savings_eur_per_year": operating_savings_eur,
        "invest_eur": {
            "storage": results.storage_invest_eur,
            "inverter": results.inverter_invest_eur,
            "new_pv": results.new_pv_invest_eur,
            "total": results.total_invest_eur,
        },
        "payback_period_years": payback_period_years,
    }


COST_LABELS = {
    "energy": "Energy",
    "grid_energy": "Grid energy fee",
    "grid_capacity": "Grid capacity fee",
    "storage_annuity": "Storage annuity",
    "inverter_annuity": "Inverter annuity",
    "new_pv_annuity": "New PV annuity",
    "total": "Total",
}

INVEST_LABELS = {
    "storage": "Battery storage",
    "inverter": "Inverter",
    "new_pv": "New PV system",
    "total": "Total",
}


def _num(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}"


def format_summary(summary: dict) -> str:
    """Formats the key figures from `create_summary` as readable text."""
    label_width = 26

    def row(label: str, value: str, unit: str = "", note: str = "") -> str:
        line = f"  {label:<{label_width}}{value:>14} {unit}".rstrip()
        return f"{line}  {note}" if note else line

    title = f"Peak shaving analysis: {summary['name']}"
    lines = [title, "=" * len(title), ""]

    lines += [
        "Load profile",
        row("Consumption", _num(summary["consumption_kwh_per_year"]), "kWh/a"),
        row("Peak load", _num(summary["peak_load_kw"], 1), "kW"),
        row("Full load hours", _num(summary["full_load_hours_h"]), "h"),
        "",
    ]

    reference_note = " (incl. existing PV)" if summary["reference_includes_existing_pv"] else ""
    lines += [
        "Peak load drawn from the grid",
        row("Without measures" + reference_note, _num(summary["reference_peak_kw"], 1), "kW"),
        row("With measures", _num(summary["peak_kw"], 1), "kW"),
        row(
            "Reduction",
            _num(summary["peak_reduction_kw"], 1),
            "kW",
            f"({_num(summary['peak_reduction_percent'], 1)} %)",
        ),
        "",
    ]

    systems = [
        ("Battery storage", summary["storage_capacity_kwh"], "kWh"),
        ("Inverter", summary["inverter_capacity_kw"], "kW"),
        ("New PV system", summary["new_pv_capacity_kwp"], "kWp"),
    ]
    built_systems = [row(label, _num(value, 1), unit) for label, value, unit in systems if value and value > 1e-6]
    lines += ["Built systems", *(built_systems or ["  none"]), ""]

    header = f"  {'Yearly costs in EUR':<{label_width}}{'without':>14}{'with':>14}{'difference':>14}"
    lines += [header]
    for key, label in COST_LABELS.items():
        without, with_ = summary["costs_eur_per_year"][key]
        if key != "total" and abs(without) < 1e-6 and abs(with_) < 1e-6:
            continue
        if key == "total":
            lines.append("  " + "-" * (label_width + 42))
        lines.append(f"  {label:<{label_width}}{_num(without):>14}{_num(with_):>14}{_num(with_ - without):>14}")
    lines.append("")

    lines += ["Investment"]
    for key, label in INVEST_LABELS.items():
        value = summary["invest_eur"][key]
        if key == "total" or value > 1e-6:
            lines.append(row(label, _num(value), "EUR"))
    lines.append(row("Yearly savings", _num(summary["savings_eur_per_year"]), "EUR/a", "(incl. annuities)"))
    payback = summary["payback_period_years"]
    lines.append(row("Simple payback period", _num(payback, 1) if payback is not None else "-", "a"))

    return "\n".join(lines)
