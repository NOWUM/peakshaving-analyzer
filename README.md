# Peak Shaving Analyzer

This repository contains tools and utilities for analyzing and optimizing energy consumption with peak shaving strategies. The project includes data fetching, analysis, and visualization components, as well as Docker configurations for deployment.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Examples](#examples)
- [License](#license)

## Overview

Peak shaving is a strategy to reduce energy costs by minimizing peak demand utilizing energy storage systems. This project provides tools to optimize a given consumption time series with peak-shaving reducing capacity costs and visualizing results using Grafana.

## Features

- Peak shaving optimization using [FINE by FZJ](https://github.com/FZJ-IEK3-VSA/FINE)
- Easy configuration of many parameters
- Support for dynamic prices
- Inclusion of PV system integration with automatic retrieving of generation timeseries depending on location (with detection for leap years)
- Dockerized deployment with Grafana dashboards
- Example configurations for various scenarios

## Installation

You can install peakshaving-analyzer using pip. Choose the appropriate installation method based on your needs:

### Using pip

To install the core package:

```bash
pip install peakshaving-analyzer
```

### Timescale Database and Grafana Dashboards

If you want to benefit from a supported database and integrated Grafana dashboards for scenario analysis, you can use the provided Docker Compose file.

Follow these steps:

1. Clone the repository and navigate to its directory:

```bash
git clone https://github.com/NOWUM/peakshaving-analyzer.git
cd peakshaving-analyzer
```

2. Start the database and Grafana using the following command:

```bash
docker compose up -d
```

This will launch a container for TimescaleDB and Grafana with preconfigured dashboards for analysis. You can access the Grafana dashboards at `http://localhost:3000`.

## Usage

You can use Peak Shaving Analyzer flexibly – either with a YAML configuration file, directly from Python code or use the [OpenEnergyDataServer](https://github.com/open-energy-data-server/open-energy-data-server). Results can be saved locally as files or in a database.

### Using the CLI

Use `psa -h` to see the usage of the CLI tool and it's options.

### Loading the Configuration

**1. Load from YAML configuration file:**

A documented example configuration with all parameters, their units and sources can be found in [`peakshaving_analyzer/config.example.yml`](peakshaving_analyzer/config.example.yml). You can also write a copy of it to your working directory:
```python
from peakshaving_analyzer import create_default_yaml

create_default_yaml("config.yml")
```

Then load your configuration:
```python
from peakshaving_analyzer import PeakShavingAnalyzer, load_yaml_config

config = load_yaml_config("/path/to/your/config.yml")
```

**2. Load from OEDS:**
```python
from peakshaving_analyzer import PeakShavingAnalyzer, load_oeds_config

config = load_oeds_config(load_oeds_config(con="your/database/uri", profile_id=id_to_analyze))
```

**3. Load from a Python dictionary:**

Please note that a lot of configuration is done by the loaders, so it's best to use one of the provided loaders.
```python
from peakshaving_analyzer import PeakShavingAnalyzer, Config

config_dict = {
    "name": "MyScenario",
    "consumption_timeseries": [...],
    # further parameters
}
config = Config(config_dict)
```

### Analyze the load profile

Before optimizing, the `LoadProfileAnalyzer` gives an overview of the load profile, e.g. peak load, total consumption and full load hours, as well as load duration curve, histogram and box plot:
```python
from peakshaving_analyzer import LoadProfileAnalyzer

lpa = LoadProfileAnalyzer(config)
stats = lpa.calculate_statistics(print_out=True)
lpa.plot_load_duration_curve()
```

### Initialize the Peakshaving Analyzer and run it:

Running the `optimize()` method will return a `Results` object.
```python
psa = PeakShavingAnalyzer(config=config)
results = psa.optimize(solver="your_prefered_solver")
```

### Summary of the results

The summary compares the optimized site with the reference without measures (no storage and no new PV system, an existing PV system is kept): peak load, built systems, yearly costs, investment and simple payback period.
```python
results = psa.optimize()
results.print_summary()

# key figures as dictionary, e.g. for further processing
summary = results.summary_dict()
```

The CLI prints this summary by default.

### Saving Results

Results objects can be printed to std-out, written to file (.csv, .yaml, .json) or converted to python objects.

**1. Save as file (e.g. CSV, YAML, ...):**
```python
results = psa.optimize()
results.to_csv("results.csv")
results.to_json("results.json")
results.to_yaml("results.yaml")
```

For saving the timeseries, please use the following functions:
```python
results = psa.optimize()
results.timeseries_to_csv("timeseries.csv")
results.timeseries_to_json("timeseries.json")
```


**2. Save to database (TimescaleDB):**
Results can be written to a database, e.g. the TimescaleDB of the Docker environment. By default, they are written to the tables `overview` and `timeseries` in the schema `output`, which are used by the provided Grafana dashboards:
```python
results = psa.optimize()
results.to_sql(connection="your/database/uri")
```

**3. Use as Python object:**

After optimization, results are available as a Python object for further processing:
```python
results = psa.optimize()
# Access individual values
print(results.total_yearly_costs_eur)

# print everything
results.print()

# convert to dict or dataframe
results_dict = results.to_dict()
results_dataframe = results.to_dataframe()
```

**4. Plot the results:**

```python
results = psa.optimize()

# comparison with the reference without measures
results.plot_load_duration_curve()  # grid usage with and without measures
results.plot_costs()  # yearly costs with and without measures
results.plot_peak_day()  # power flows on the day with the highest peak load

# resulting timeseries
results.plot_timeseries()
results.plot_consumption_timeseries()
results.plot_storage_timeseries()
```

**5. Create an HTML report:**

A single HTML file with the summary and the interactive figures, which can be opened in any browser and shared:
```python
results = psa.optimize()
results.to_html("report.html")
```

The report also works offline, as plotly.js is embedded (about 4 MB). Use `include_plotlyjs="cdn"` for a smaller file that loads plotly.js from the internet. With the CLI, use `psa -c config.yml --report report.html`.

All plot functions return the plotly figure. Use `show=False` to only create it, e.g. to save it:
```python
fig = results.plot_costs(show=False)
fig.write_html("costs.html")
```

For more details on configuration, see the example files in the `examples` directory.

## Examples

In the `examples` directory are four examples:
* A scenario examining only a storage system using hourly values with a fixed, non-dynamic price for the used energy.
* A scenario examining only a storage system using quarterhouly values with a fixed, non-dynamic price for the used energy.
* A scenario examining only a storage system using quarterhourly values with a dynamic, time-depended price for the used energy.
* A scenario examining a storage system as well as a photovoltaic system using hourly values with a dynamic, time-depended price for the used energy.

You can run these examples with `python3 ./examples/example/main.py` from the base directory.

## License

This project is licensed under the terms of the LICENSE file.
