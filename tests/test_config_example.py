import dataclasses
from importlib import resources

import pandas as pd
import pytest
import yaml

from peakshaving_analyzer import Config, PeakShavingAnalyzer, create_default_yaml, load_yaml_config
from peakshaving_analyzer.input import INPUT_ONLY_KEYS, _check_timeseries_length

EXAMPLE_CONFIG = resources.files("peakshaving_analyzer").joinpath("config.example.yml")


def _read_example():
    return yaml.safe_load(EXAMPLE_CONFIG.read_text())


def _write_config(tmp_path, data, n_timesteps=96):
    # quarter-hourly consumption of one day with a peak at noon
    consumption = [30 if 48 <= t < 56 else 10 for t in range(n_timesteps)]
    pd.DataFrame({"consumption": consumption}).to_csv(tmp_path / "consumption.csv", index=False)

    data["consumption_file_path"] = str(tmp_path / "consumption.csv")
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(data))
    return path


def test_example_config_only_contains_known_keys():
    allowed_keys = {field.name for field in dataclasses.fields(Config)} | set(INPUT_ONLY_KEYS)

    assert set(_read_example()) <= allowed_keys


def test_example_config_can_be_optimized(tmp_path):
    path = _write_config(tmp_path, _read_example())

    config = load_yaml_config(path, test_mode=True)
    results = PeakShavingAnalyzer(config=config).optimize()

    assert results.grid_capacity_kw > 0


@pytest.mark.parametrize("limit_key", ["max_inverter_charge_kw", "max_inverter_discharge_kw"])
def test_inverter_limit_from_yaml_is_applied(tmp_path, limit_key):
    # setting only one of both limits has to work as well
    data = _read_example()
    data["grid_capacity_price"] = 1000  # make peak shaving worthwhile
    data[limit_key] = 5
    path = _write_config(tmp_path, data)

    config = load_yaml_config(path, test_mode=True)
    results = PeakShavingAnalyzer(config=config).optimize()

    assert getattr(config, limit_key) == 5
    # charging and discharging inverter capacities are linked, so each limit applies to both directions
    assert results.inverter_capacity_kw == pytest.approx(5)
    assert results.storage_charge_kw.max() <= 5 + 1e-6
    assert results.storage_discharge_kw.max() <= 5 + 1e-6


def test_unknown_key_raises(tmp_path):
    data = _read_example()
    data["max_inverter_charge"] = 10  # old name
    path = _write_config(tmp_path, data)

    with pytest.raises(ValueError, match="max_inverter_charge"):
        load_yaml_config(path, test_mode=True)


def test_create_default_yaml(tmp_path):
    path = create_default_yaml(tmp_path / "config.yaml")

    assert path.read_text() == EXAMPLE_CONFIG.read_text()


def test_price_timeseries_with_wrong_length_raises(tmp_path):
    data = _read_example()
    pd.DataFrame({"price": [0.2] * 95}).to_csv(tmp_path / "price.csv", index=False)
    data["price_file_path"] = str(tmp_path / "price.csv")
    data["price_value_column"] = "price"
    path = _write_config(tmp_path, data, n_timesteps=96)

    with pytest.raises(
        ValueError, match="Length of price timeseries .* Expected number of timesteps: 96, given timesteps: 95"
    ):
        load_yaml_config(path)


@pytest.mark.parametrize(
    "key",
    [
        "consumption_timeseries",
        "price_timeseries",
        "existing_pv_generation_timeseries",
        "new_pv_generation_timeseries",
    ],
)
def test_check_timeseries_length(key):
    data = {
        "n_timesteps": 4,
        "consumption_timeseries": pd.Series([1] * 4),
        "price_timeseries": pd.DataFrame({"grid": [0.2] * 4, "consumption_site": [0] * 4}),
        "existing_pv_generation_timeseries": None,
        "new_pv_generation_timeseries": None,
    }
    _check_timeseries_length(data)  # all lengths match, unset timeseries are skipped

    data[key] = pd.Series([1] * 3)
    with pytest.raises(ValueError, match="Expected number of timesteps: 4, given timesteps: 3"):
        _check_timeseries_length(data)


def test_relative_file_paths_are_resolved_relative_to_config(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    (config_dir / "data").mkdir(parents=True)
    pd.DataFrame({"consumption": [1, 2, 3, 4]}).to_csv(config_dir / "data" / "consumption.csv", index=False)
    pd.DataFrame({"price": [0.1, 0.2, 0.3, 0.4]}).to_csv(config_dir / "data" / "price.csv", index=False)

    data = _read_example()
    data["consumption_file_path"] = "data/consumption.csv"
    data["price_file_path"] = "data/price.csv"
    data["price_value_column"] = "price"
    (config_dir / "config.yml").write_text(yaml.safe_dump(data))

    # load from a different working directory
    monkeypatch.chdir(tmp_path)
    config = load_yaml_config("config/config.yml")

    assert config.consumption_timeseries.tolist() == [1, 2, 3, 4]
    assert config.price_timeseries["grid"].tolist() == [0.1, 0.2, 0.3, 0.4]
