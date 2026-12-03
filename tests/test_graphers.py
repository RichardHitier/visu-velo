from datetime import date, timedelta

import matplotlib

matplotlib.use("Agg")

from matplotlib.patches import Rectangle  # noqa: E402

from velo_tools.graphers import (  # noqa: E402
    plot_weekly_grid,
    plot_years_grid,
)


def test_plot_weekly_grid_draws_one_square_per_week():
    first = date(2025, 11, 24)
    weeks = [(first + timedelta(weeks=n), n % 5 * 20) for n in range(52)]
    fig = plot_weekly_grid(weeks)
    ax = fig.axes[0]
    squares = [p for p in ax.patches if isinstance(p, Rectangle)]
    assert len(squares) == 52
    total = sum(km for _, km in weeks)
    assert f"{total} km sur 52 semaines" in ax.get_title()
    assert len(ax.get_yticklabels()) == 4


def test_plot_years_grid_one_block_per_year_up_to_last_week():
    km = {(2022, 47): 30, (2023, 10): 123.3, (2024, 1): 12}
    fig = plot_years_grid(km, last_week=(2024, 5))
    assert len(fig.axes) == 1  # no color bar
    ax = fig.axes[0]
    squares = [p for p in ax.patches if isinstance(p, Rectangle)]
    assert len(squares) == 52 + 52 + 5  # 2022, 2023, then 2024 to week 5
    texts = [t.get_text() for t in ax.texts]
    assert {"2022", "2023", "2024", "123", "S47"} <= set(texts)
    assert "30 km" in texts and "12 km" in texts
