import uuid
from math import isclose

import pandas as pd
import pytest

from peakshaving_analyzer.input import Config
from peakshaving_analyzer.PSA import PeakShavingAnalyzer


def test_charge_from_grid():
    config = Config(
        "test_config",
        consumption_timeseries=[1, 1, 1, 1, 1],
        hours_per_timestep=1,
        n_timesteps=5,
        price_timeseries=pd.DataFrame({"grid": [0.3] * 5, "consumption_site": [0] * 5}),
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()
    ts = results.timeseries_to_df()
    assert (ts["grid_usage_kw"] == 1).all()
    assert results.energy_costs_eur == 8760 * 0.3
    assert isclose(results.grid_energy_costs_eur, 8760 * config.grid_energy_price)
    assert isclose(results.grid_capacity_costs_eur, config.grid_capacity_price)

    # sum of prices should match
    assert (
        results.total_yearly_costs_eur
        == results.energy_costs_eur + results.grid_energy_costs_eur + results.grid_capacity_costs_eur
    )


def test_optimization_id_auto_generated():
    config = Config(
        "test_config",
        consumption_timeseries=[1, 1],
        hours_per_timestep=1,
        n_timesteps=2,
        price_timeseries=pd.DataFrame({"grid": [0.3, 0.3], "consumption_site": [0, 0]}),
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()

    assert results.optimization_id is not None
    uuid.UUID(results.optimization_id)  # raises if invalid


def test_optimization_id_preserved_when_provided():
    config = Config(
        "test_config",
        optimization_id="fixed-test-id",
        consumption_timeseries=[1, 1],
        hours_per_timestep=1,
        n_timesteps=2,
        price_timeseries=pd.DataFrame({"grid": [0.3, 0.3], "consumption_site": [0, 0]}),
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()

    assert results.optimization_id == "fixed-test-id"


@pytest.mark.parametrize("n_timesteps", [1, 2, 50, 100])
def test_various_steps(n_timesteps):
    energy_price = 300

    config = Config(
        "test_config",
        consumption_timeseries=[1] * n_timesteps,
        hours_per_timestep=1,
        n_timesteps=n_timesteps,
        price_timeseries=pd.DataFrame({"grid": [energy_price] * n_timesteps, "consumption_site": [0] * n_timesteps}),
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()
    results.to_dict(include_timeseries=False)
    ts = results.timeseries_to_df()
    assert (ts["grid_usage_kw"] == 1).all()
    assert results.energy_costs_eur == 8760 * energy_price
    assert isclose(results.grid_energy_costs_eur, 8760 * config.grid_energy_price)
    assert isclose(results.grid_capacity_costs_eur, config.grid_capacity_price)

    # sum of prices should match
    assert (
        results.total_yearly_costs_eur
        == results.energy_costs_eur + results.grid_energy_costs_eur + results.grid_capacity_costs_eur
    )


PV_PROFILE_HOURLY = [0] * 6 + [0.2, 0.4, 0.6, 0.8, 1, 1, 1, 1, 0.8, 0.6, 0.4, 0.2] + [0] * 6


def test_allow_additional_pv():
    n_timesteps = 48
    pv_profile = PV_PROFILE_HOURLY * (1 + 50 // len(PV_PROFILE_HOURLY))
    pv_profile = pv_profile[0:n_timesteps]
    config = Config(
        "test_config",
        consumption_timeseries=[1] * n_timesteps,
        hours_per_timestep=1,
        n_timesteps=n_timesteps,
        price_timeseries=pd.DataFrame({"grid": [0.3] * n_timesteps, "consumption_site": [0] * n_timesteps}),
        allow_additional_pv=True,
        new_pv_generation_timeseries=pd.DataFrame({"grid": 0, "consumption_site": pv_profile}),
        interest_rate=0,
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()

    # check that an inverter and storage is available
    assert results.inverter_capacity_kw >= 2
    assert results.storage_capacity_kwh >= 10
    assert results.grid_capacity_kw == 1
    assert results.new_pv_capacity_kwp >= 3

    # energy costs are now much lower
    assert results.energy_costs_eur < 400
    assert isclose(results.grid_capacity_costs_eur, config.grid_capacity_price * 1)
    assert isclose(results.inverter_invest_eur, results.inverter_capacity_kw * config.inverter_cost_per_kw)

    # sum of investment should match
    assert (
        results.total_invest_eur == results.new_pv_invest_eur + results.inverter_invest_eur + results.storage_invest_eur
    )

    # annuities should match
    assert (
        results.total_yearly_costs_eur
        == results.energy_costs_eur
        + results.grid_energy_costs_eur
        + results.grid_capacity_costs_eur
        + results.new_pv_annuity_eur
        + results.inverter_annuity_eur
        + results.storage_annuity_eur
    )


def test_storage_only():
    # 4 cheap hours, one expensive hour
    # adding a storage of 1 kwh reduces cost here
    config = Config(
        "test_config",
        consumption_timeseries=[1] * 6,
        hours_per_timestep=1,
        n_timesteps=6,
        price_timeseries=pd.DataFrame({"grid": [0.3] * 4 + [1] + [0.3], "consumption_site": [0] * 6}),
        storage_charge_rate=10,
        storage_discharge_rate=10,
        # cyclic lifetime must be increased, otherwise we are building much more storage
        storage_cyclic_lifetime=1e5,
        interest_rate=2,
        storage_charge_efficiency=1,
        storage_discharge_efficiency=1,
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()
    ts = results.timeseries_to_df()
    # we need to charge in the first few hours
    assert (ts["grid_usage_kw"][0:4] >= 1).all()
    # but do not charge in the last hour
    assert (ts["grid_usage_kw"][4] == 0).all()

    assert results.inverter_capacity_kw == 1
    results.storage_capacity_kwh
    assert results.storage_capacity_kwh == 1


def test_existing_pv():
    config = Config(
        "test_config",
        consumption_timeseries=[1, 2, 1],
        hours_per_timestep=1,
        n_timesteps=3,
        price_timeseries=pd.DataFrame({"grid": [10, 10, 10], "consumption_site": [0, 0, 0]}),
        pv_system_already_exists=True,
        existing_pv_size_kwp=1,
        existing_pv_generation_timeseries=pd.DataFrame({"consumption_site": [1, 1, 1], "grid": [0, 0, 0]}),
        allow_additional_pv=False,
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()
    ts = results.timeseries_to_df()

    assert (ts["existing_pv_generation_kw"] == [1, 1, 1]).all()


@pytest.mark.parametrize("hours_per_timestep", [1, 0.5, 0.25])
def test_storage_soc_in_kwh(hours_per_timestep):
    # one day with base load of 10 kW and a peak of 30 kW from 12:00 to 14:00
    # high capacity price makes shaving the peak with a storage worthwhile
    n_timesteps = int(24 / hours_per_timestep)
    hours = [t * hours_per_timestep for t in range(n_timesteps)]
    consumption = [30 if 12 <= h < 14 else 10 for h in hours]
    config = Config(
        "test_config",
        consumption_timeseries=pd.Series(consumption),
        hours_per_timestep=hours_per_timestep,
        n_timesteps=n_timesteps,
        price_timeseries=pd.DataFrame({"grid": [0.2] * n_timesteps, "consumption_site": [0] * n_timesteps}),
        grid_capacity_price=1000,
        storage_cost_per_kwh=1,
        inverter_cost_per_kw=1,
        storage_charge_efficiency=1,
        storage_discharge_efficiency=1,
        inverter_efficiency=1,
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()
    ts = results.timeseries_to_df()

    assert results.storage_capacity_kwh > 0

    # state of charge is an energy and must not exceed the storage capacity, independent of resolution
    assert ts["storage_soc_kwh"].max() <= results.storage_capacity_kwh + 1e-6
    assert isclose(ts["storage_soc_kwh"].max(), results.storage_capacity_kwh, rel_tol=1e-6)

    # change of state of charge must match charged and discharged energy (efficiencies are 1)
    soc_change = ts["storage_soc_kwh"].shift(-1) - ts["storage_soc_kwh"]
    energy_flow = (ts["storage_charge_kw"] - ts["storage_discharge_kw"]) * hours_per_timestep
    assert ((soc_change - energy_flow).iloc[:-1].abs() < 1e-6).all()


@pytest.mark.parametrize("interest_rate", [0, 2, 10])
def test_capacity_price_without_interest(interest_rate):
    # the capacity price is a yearly fee, so the interest rate must not change it
    config = Config(
        "test_config",
        consumption_timeseries=[10] * 4,
        hours_per_timestep=1,
        n_timesteps=4,
        price_timeseries=pd.DataFrame({"grid": [0] * 4, "consumption_site": [0] * 4}),
        add_storage=False,
        grid_capacity_price=100,
        grid_energy_price=0,
        interest_rate=interest_rate,
    )
    psa = PeakShavingAnalyzer(config=config)
    results = psa.optimize()

    assert isclose(results.grid_capacity_costs_eur, 1000)
    # reported costs have to match the costs used in the optimization
    assert isclose(results.total_yearly_costs_eur, psa.esm.pyM.Obj())
