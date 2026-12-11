from math import isclose

import pandas as pd
import pytest

from peakshaving_analyzer import Config, LoadProfileAnalyzer, calculate_full_load_hours


@pytest.mark.parametrize("hours_per_timestep", [1, 0.25])
def test_full_load_hours(hours_per_timestep):
    # half of the time at peak load of 10 kW, half of the time at 5 kW
    n_timesteps = int(8760 / hours_per_timestep)
    consumption = pd.Series([10] * (n_timesteps // 2) + [5] * (n_timesteps // 2))

    # 4380 h * 10 kW + 4380 h * 5 kW = 65700 kWh, divided by 10 kW peak load
    assert isclose(calculate_full_load_hours(consumption, hours_per_timestep), 6570)


def test_full_load_hours_without_load():
    assert calculate_full_load_hours(pd.Series([0, 0, 0]), 1) == 0


def test_statistics():
    config = Config(
        "test_config",
        consumption_timeseries=pd.Series([2, 4, 6, 8]),
        hours_per_timestep=0.25,
        n_timesteps=4,
    )
    stats = LoadProfileAnalyzer(config).calculate_statistics()

    assert stats["min_load_kw"] == 2
    assert stats["max_load_kw"] == 8
    assert stats["mean_load_kw"] == 5
    assert stats["total_consumption_kwh"] == 5
    assert isclose(stats["full_load_hours_h"], 5 / 8)
