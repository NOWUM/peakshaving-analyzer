from math import isclose

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from peakshaving_analyzer import Config, PeakShavingAnalyzer


def _config(n_timesteps=96, hours_per_timestep=0.25, **kwargs):
    # one day with base load of 10 kW and a peak of 30 kW from 12:00 to 14:00
    hours = np.arange(n_timesteps) * hours_per_timestep
    consumption = pd.Series(np.where((hours % 24 >= 12) & (hours % 24 < 14), 30.0, 10.0))
    defaults = dict(
        consumption_timeseries=consumption,
        hours_per_timestep=hours_per_timestep,
        n_timesteps=n_timesteps,
        price_timeseries=pd.DataFrame({"grid": [0.2] * n_timesteps, "consumption_site": [0] * n_timesteps}),
        grid_capacity_price=1000,
    )
    defaults.update(kwargs)
    return Config("test_config", **defaults)


@pytest.mark.parametrize("existing_pv", [False, True])
def test_reference_matches_optimization_without_measures(existing_pv):
    kwargs = dict(add_storage=False)
    if existing_pv:
        pv_profile = pd.Series(np.clip(np.sin(np.linspace(0, np.pi, 96)), 0, None))
        kwargs.update(
            pv_system_already_exists=True,
            existing_pv_size_kwp=15,
            existing_pv_generation_timeseries=pd.DataFrame({"consumption_site": pv_profile, "grid": 0}),
        )
    results = PeakShavingAnalyzer(config=_config(**kwargs)).optimize()

    assert isclose(results.reference_peak_kw, results.grid_capacity_kw, rel_tol=1e-6)
    assert isclose(results.reference_energy_costs_eur, results.energy_costs_eur, rel_tol=1e-6)
    assert isclose(results.reference_grid_energy_costs_eur, results.grid_energy_costs_eur, rel_tol=1e-6)
    assert isclose(results.reference_total_yearly_costs_eur, results.total_yearly_costs_eur, rel_tol=1e-6)


def test_summary_with_storage():
    results = PeakShavingAnalyzer(config=_config()).optimize()
    summary = results.summary_dict()

    assert summary["reference_peak_kw"] == 30
    assert summary["peak_kw"] < 30
    assert isclose(summary["peak_reduction_kw"], 30 - summary["peak_kw"])
    assert summary["savings_eur_per_year"] > 0
    assert isclose(
        summary["savings_eur_per_year"],
        summary["costs_eur_per_year"]["total"][0] - summary["costs_eur_per_year"]["total"][1],
    )
    assert summary["payback_period_years"] > 0

    text = results.summary()
    assert "Peak load drawn from the grid" in text
    assert "Battery storage" in text
    assert "New PV system" not in text


def test_summary_without_investment_has_no_payback_period():
    results = PeakShavingAnalyzer(config=_config(add_storage=False)).optimize()
    summary = results.summary_dict()

    assert summary["payback_period_years"] is None
    assert "none" in results.summary()


def test_plots_return_figures():
    results = PeakShavingAnalyzer(config=_config()).optimize()

    for plot in [
        results.plot_load_duration_curve,
        results.plot_costs,
        results.plot_peak_day,
        results.plot_storage_timeseries,
        results.plot_consumption_timeseries,
        results.plot_timeseries,
    ]:
        assert isinstance(plot(show=False), go.Figure)


def test_to_dataframe():
    results = PeakShavingAnalyzer(config=_config()).optimize()
    df = results.to_dataframe()

    assert len(df) == 1
    assert df.loc[0, "reference_peak_kw"] == 30


def test_html_report(tmp_path):
    results = PeakShavingAnalyzer(config=_config()).optimize()
    path = results.to_html(tmp_path / "report.html", include_plotlyjs="cdn")

    content = path.read_text(encoding="utf-8")
    assert "Peak shaving analysis: test_config" in content
    assert "Peak load reduction" in content
    assert content.count("plotly-graph-div") == 3
