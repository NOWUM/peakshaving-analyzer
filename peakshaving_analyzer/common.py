import json
from dataclasses import asdict, fields
from pathlib import Path

import pandas as pd
import plotly.express as px
import yaml


class IOHandler:
    def print(self, include_timeseries: bool = False):
        for field in fields(self):
            if include_timeseries:
                print(f"{field.name}: {getattr(self, field.name)}")
            elif isinstance(getattr(self, field.name), (pd.Series | pd.DataFrame | pd.DatetimeIndex)):
                continue
            else:
                print(f"{field.name}: {getattr(self, field.name)}")

    def to_dict(self, include_timeseries: bool = True) -> dict:
        if include_timeseries:
            return asdict(self)
        else:
            return {
                k: v
                for k, v in asdict(self).items()
                if not isinstance(v, (pd.Series | pd.DataFrame | pd.DatetimeIndex | list))
            }

    def to_dataframe(self) -> pd.DataFrame:
        """Returns all values except the timeseries as a dataframe with one row."""
        return pd.DataFrame([self.to_dict(include_timeseries=False)])

    def to_json(self, path: str | Path):
        with open(path, "w") as f:
            json.dump(self.to_dict(include_timeseries=False), f, indent=4)

    def to_yaml(self, path: str | Path):
        with open(path, "w") as f:
            yaml.safe_dump(self.to_dict(include_timeseries=False), f, sort_keys=False)

    def _plot(
        self,
        cols_to_plot: list[str] | None = None,
        xaxis_title: str | None = None,
        yaxis_title: str | None = None,
        show: bool = True,
    ):
        ts_df = self.timeseries_to_df()

        time_columns = [col for col in ("timestamp", "datetime") if col in ts_df.columns]
        x = ts_df.index
        for col in time_columns:
            if ts_df[col].notna().all():
                x = ts_df[col]
                break

        if not cols_to_plot:
            cols_to_plot = [col for col in ts_df.columns if col not in time_columns]

        fig = px.line(ts_df, x=x, y=cols_to_plot)
        fig.update_layout(xaxis_title=xaxis_title, yaxis_title=yaxis_title, template="plotly_white")

        if show:
            fig.show()
        return fig

    def plot_timeseries(self, show: bool = True):
        return self._plot(show=show)
