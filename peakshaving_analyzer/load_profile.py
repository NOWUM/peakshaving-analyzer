import logging

import pandas as pd
import plotly.express as px

from peakshaving_analyzer.config import Config

log = logging.getLogger(__name__)


def calculate_full_load_hours(consumption_kw: pd.Series, hours_per_timestep: float) -> float:
    """Calculates the full load hours (Benutzungsstunden) of a load profile.

    Full load hours are the total consumed energy divided by the peak load, i.e. the number of hours
    the site would need to run at peak load to consume the same energy.

    Args:
        consumption_kw (pd.Series): Load profile in kW.
        hours_per_timestep (float): Length of one timestep in hours.

    Returns:
        float: Full load hours in h, 0 if the peak load is not positive.
    """
    peak_load_kw = consumption_kw.max()
    if peak_load_kw <= 0:
        return 0.0

    return consumption_kw.sum() * hours_per_timestep / peak_load_kw


class LoadProfileAnalyzer:
    """Statistics and plots of the load profile contained in a `Config`.

    This keeps plotting and statistics out of the pure dataclass.
    """

    def __init__(self, config: Config):
        self.config = config

    def timeseries_to_df(self):
        return self.config.timeseries_to_df()

    def calculate_statistics(self, print_out: bool = False) -> dict[str, float]:
        consumption_kw = self.timeseries_to_df()["consumption_kw"]
        stats = {}

        stats["min_load_kw"] = consumption_kw.min()
        stats["max_load_kw"] = consumption_kw.max()
        stats["mean_load_kw"] = consumption_kw.mean()
        stats["median_load_kw"] = consumption_kw.median()
        stats["variance"] = consumption_kw.var()
        stats["std"] = consumption_kw.std()
        stats["total_consumption_kwh"] = consumption_kw.sum() * self.config.hours_per_timestep
        stats["full_load_hours_h"] = calculate_full_load_hours(consumption_kw, self.config.hours_per_timestep)

        if print_out:
            for key, value in stats.items():
                print(f"{key}: {value}")

        return stats

    def plot_load_duration_curve(self, show: bool = True):
        ts_df = self.timeseries_to_df()

        fig = px.line(
            data_frame=ts_df.sort_values("consumption_kw", ascending=False, ignore_index=True),
            x=ts_df.index,
            y="consumption_kw",
            title="Load duration curve",
        )
        fig.update_layout(xaxis_title="Number of times", yaxis_title="Load in kW")

        if show:
            fig.show()
        return fig

    def plot_load_histogram(self, show: bool = True):
        ts_df = self.timeseries_to_df()

        fig = px.histogram(data_frame=ts_df, x="consumption_kw", title="Histogram of load")
        fig.update_layout(xaxis_title="Load in kW")

        if show:
            fig.show()
        return fig

    def plot_load_box(self, show: bool = True):
        ts_df = self.timeseries_to_df()

        fig = px.box(
            data_frame=ts_df,
            x="consumption_kw",
            title="Boxplot of load",
        )
        fig.update_layout(xaxis_title="Load in kW")

        if show:
            fig.show()
        return fig
