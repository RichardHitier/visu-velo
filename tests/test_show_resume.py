from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from velo_tools.graphers import show_resume  # noqa: E402
from velo_tools.readers import ods_to_df, summarize  # noqa: E402

FIXTURE = (
    Path(__file__).parent / "fixtures" / "intervals" / "journal_26-27.ods"
)


def test_curves_stop_at_the_last_ride():
    df = summarize(ods_to_df(FIXTURE))
    last_ride = df["km"].last_valid_index()
    fig = show_resume(df)
    # the interpolated curves: lines spanning the whole season, without
    # markers (the cumulated elevation has round markers)
    curves = [
        line
        for ax in fig.axes
        for line in ax.get_lines()
        if len(line.get_xdata()) == len(df) and line.get_marker() == "None"
    ]
    assert len(curves) == 2  # elevation and mean speed
    for curve in curves:
        x = pd.to_datetime(curve.get_xdata())
        y = np.asarray(curve.get_ydata(), dtype=float)
        assert x[~np.isnan(y)].max() == last_ride
