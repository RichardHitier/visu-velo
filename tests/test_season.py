from datetime import date, timedelta
from pathlib import Path

import pytest

from velo_tools.journal import adjacent_season, season_file
from velo_tools.season import (
    home_summary,
    season_first_monday,
    weekly_totals,
)


@pytest.mark.parametrize(
    "name, expected",
    [
        ("ProgrammeCyclo_26-27.ods", date(2026, 11, 2)),  # Nov 1 is a Sunday
        ("ProgrammeCyclo_27-28.ods", date(2027, 11, 1)),  # Nov 1 is a Monday
        ("ProgrammeCyclo_25-26.ods", date(2025, 11, 3)),  # Nov 1 is a Saturday
    ],
)
def test_season_first_monday(name, expected):
    assert season_first_monday(f"/data/{name}") == expected


def test_season_first_monday_needs_a_season_name():
    with pytest.raises(ValueError):
        season_first_monday("/data/journal.ods")


def ride(day, km, minutes):
    return {"date": day, "km": km, "temps": timedelta(minutes=minutes)}


RIDES = [
    ride(date(2026, 11, 1), 40, 120),  # Sunday before the first Monday
    ride(date(2026, 11, 3), 26, 78),
    ride(date(2026, 11, 8), 10, 30),  # same week (Sunday)
    ride(date(2026, 11, 10), 50, 150),
    ride(date(2027, 11, 1), 99, 300),  # next season
]


def test_weekly_totals_in_km():
    weeks = weekly_totals(RIDES, date(2026, 11, 2))
    assert len(weeks) == 52
    assert weeks[0] == (date(2026, 11, 2), 36)
    assert weeks[1] == (date(2026, 11, 9), 50)
    assert weeks[-1] == (date(2027, 10, 25), 0)
    assert sum(total for _, total in weeks) == 86


def test_weekly_totals_in_minutes():
    weeks = weekly_totals(RIDES, date(2026, 11, 2), unit="minutes")
    assert weeks[0] == (date(2026, 11, 2), 108)
    assert weeks[1] == (date(2026, 11, 9), 150)


def test_home_summary_totals_the_season_and_the_two_last_weeks():
    summary = home_summary(RIDES, today=date(2026, 11, 12))  # a Thursday
    assert summary["season"] == {"km": 225, "minutes": 678, "rides": 5}
    assert summary["week"] == {"km": 50, "minutes": 150}  # from Mon 9
    assert summary["last_week"] == {"km": 36, "minutes": 108}


def test_home_summary_of_an_empty_week():
    summary = home_summary(RIDES, today=date(2026, 12, 1))
    assert summary["week"] == {"km": 0, "minutes": 0}
    assert summary["last_week"] == {"km": 0, "minutes": 0}


def test_plot_season_grid_outlines_today_and_leaves_future_empty():
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.patches import Rectangle

    from velo_tools.graphers import DARK_INK, FUTURE_WEEK, plot_season_grid

    weeks = weekly_totals(RIDES, date(2026, 11, 2), unit="minutes")
    fig = plot_season_grid(
        weeks, "minutes", today=date(2026, 11, 12), title="Saison 26-27"
    )
    ax = fig.axes[0]
    squares = [p for p in ax.patches if isinstance(p, Rectangle)]
    assert len(squares) == 52
    assert squares[1].get_edgecolor() == matplotlib.colors.to_rgba(DARK_INK)
    future = matplotlib.colors.to_rgba(FUTURE_WEEK)
    assert [s.get_facecolor() == future for s in squares].count(True) == 50
    texts = [t.get_text() for t in ax.texts]
    assert {"108", "150"} <= set(texts)
    assert "Saison 26-27 : 258 min" in ax.get_title()


@pytest.mark.parametrize(
    "season, step, expected",
    [("25-26", -1, "24-25"), ("25-26", 1, "26-27"), ("99-00", 1, "00-01"),
     ("00-01", -1, "99-00")],
)
def test_adjacent_season(season, step, expected):
    assert adjacent_season(season, step) == expected


def test_season_file():
    assert season_file("/data", "25-26") == Path(
        "/data/ProgrammeCyclo_25-26.ods"
    )


@pytest.mark.parametrize("season", ["2025", "25-27", "25_26", "../x", ""])
def test_season_file_rejects_a_bad_season(season):
    with pytest.raises(ValueError):
        season_file("/data", season)
