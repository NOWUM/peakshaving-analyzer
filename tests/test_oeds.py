import pandas as pd
import pytest
import sqlalchemy

from peakshaving_analyzer import load_oeds_config

N_TIMESTEPS = 35040  # one year of quarter-hourly values


@pytest.fixture
def oeds_connection():
    engine = sqlalchemy.create_engine("sqlite://")
    with engine.connect() as con:
        con.exec_driver_sql("ATTACH DATABASE ':memory:' AS vea_industrial_load_profiles")

        # profile 1: constant load, 8760 full load hours
        # profile 2: peak of 100 kW for one timestep, otherwise 1 kW, ~88 full load hours
        load = pd.concat(
            [
                pd.DataFrame({"id": 1, "timestamp": range(N_TIMESTEPS), "value": 10.0}),
                pd.DataFrame({"id": 2, "timestamp": range(N_TIMESTEPS), "value": [100.0] + [1.0] * (N_TIMESTEPS - 1)}),
            ]
        )
        load.to_sql("load", con, schema="vea_industrial_load_profiles", index=False)

        master = pd.DataFrame(
            {
                "id": [1, 2],
                "capacity_price_over_2500h_eur_per_kw": [100.0, 100.0],
                "capacity_price_under_2500h_eur_per_kw": [10.0, 10.0],
                "energy_price_over_2500h_eur_per_kwh": [0.01, 0.01],
                "energy_price_under_2500h_eur_per_kwh": [0.05, 0.05],
            }
        )
        master.to_sql("master", con, schema="vea_industrial_load_profiles", index=False)

        yield con


@pytest.mark.parametrize(
    "profile_id, capacity_price, energy_price",
    [
        (1, 100.0, 0.01),  # over 2500 full load hours
        (2, 10.0, 0.05),  # under 2500 full load hours
    ],
)
def test_grid_prices_by_full_load_hours(oeds_connection, profile_id, capacity_price, energy_price):
    config = load_oeds_config(con=oeds_connection, profile_id=profile_id, price_inflation_percent=0)

    assert config.grid_capacity_price == pytest.approx(capacity_price)
    assert config.grid_energy_price == pytest.approx(energy_price)
