from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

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


def test_summarize_adds_ride_and_week_hours():
    df = summarize(ods_to_df(FIXTURE))
    first = df["km"].first_valid_index()
    assert df.loc[first, "hours"] == pytest.approx(1.3)  # 01:18:00
    assert df["week_hours"].sum() == pytest.approx(df["hours"].sum())
    assert df["week_sum"].sum() == pytest.approx(df["km"].sum())


def test_show_resume_in_hours_shows_times():
    fig = show_resume(summarize(ods_to_df(FIXTURE)), unit="hours")
    texts = [t.get_text() for ax in fig.axes for t in ax.texts]
    titles = [ax.get_title() for ax in fig.axes]
    assert "Durée et Vitesse / sortie" in titles
    assert "Somme durée / semaine (h)" in titles
    assert {"2h30", "75h", "125h"} <= set(texts)
    bar_labels = [
        t.get_text() for t in fig.axes[2].texts if "h" in t.get_text()
    ]
    assert "1h18" in bar_labels  # first week: one ride of 01:18:00
