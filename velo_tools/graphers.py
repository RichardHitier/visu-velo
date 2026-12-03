import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import locale
import math
from datetime import date, timedelta

from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Rectangle

# Weekly km ramp: light blue -> dark blue -> purple -> crimson, on a fixed
# 0..KM_SCALE scale shared by every grid (above it, the darkest color)
WEEK_RAMP = ["#cde2fb", "#6da7ec", "#256abf", "#5b2c8f", "#a3123a"]
KM_SCALE = 120
HOURS_SCALE = 6  # hours a week: about KM_SCALE at 20 km/h
EMPTY_WEEK = "#f0efec"
FUTURE_WEEK = "#fbfbfa"
FUTURE_EDGE = "#d8d6d0"
DARK_INK = "#333333"
MUTED_INK = "#777777"


def _week_scale(top=KM_SCALE):
    cmap = LinearSegmentedColormap.from_list("week_km", WEEK_RAMP)
    return cmap, Normalize(vmin=0, vmax=top, clip=True)


def _week_colors(km, cmap, norm):
    """(fill, ink) of a week square; empty weeks are gray."""
    if not km:
        return EMPTY_WEEK, DARK_INK
    return cmap(norm(km)), "white" if norm(km) > 0.4 else DARK_INK


def plot_fit(fit_df):
    fig, ax1 = plt.subplots(1, figsize=(20, 8), sharex=True)
    # ax1.plot(fit_df.index, fit_df.steps)
    ax2 = ax1.twinx()  # instantiate a second axes that shares the same x-axis
    ax2.plot(fit_df.index, fit_df.bike_duration, color='red')
    ax2.plot(fit_df.index, fit_df.walking_duration, color='blue')
    ax2.plot(fit_df.index, fit_df.running_duration, color='green')
    return fig


def _until_last(curve, values):
    """curve with NaN after the last ride of values: an interpolated
    curve must not be extrapolated past the data."""
    return curve.where(curve.index <= values.last_valid_index())


# What show_resume draws in panels 2 and 3, per unit; hour scales match
# the km ones at about 20 km/h
RESUME_UNITS = {
    "km": {
        "ride": "km", "week": "week_sum", "what": "Distance", "short": "km",
        "ride_max": 130, "ride_ref": 50, "week_max": 180,
        "cumul_max": 3000, "cumul_refs": [1500, 2500],
        "label": lambda v: f"{v:g} km", "cumul_label": lambda v: f"{v:g} km",
        "bar_label": lambda v: f"{int(v)}", "bar_fontsize": 15,
    },
    "hours": {
        "ride": "hours", "week": "week_hours", "what": "Durée", "short": "h",
        "ride_max": 6.5, "ride_ref": 2.5, "week_max": 9,
        "cumul_max": 150, "cumul_refs": [75, 125],
        "label": lambda v: _hours_label(v), "cumul_label": lambda v: f"{v:g}h",
        # '2h27' is wider than '45': smaller, so adjacent weeks don't overlap
        "bar_label": lambda v: _hours_label(v), "bar_fontsize": 11,
    },
}


def show_resume(my_df, unit="km"):
    """3 panels of a season (see readers.summarize): elevation per ride,
    distance or time per ride with mean speed, weekly sums with their
    cumulation; unit 'km' or 'hours' sets panels 2 and 3."""
    scale = RESUME_UNITS[unit]
    km_df = my_df['km']
    ride_df = my_df[scale["ride"]]
    moy_df = my_df['moy']
    type_df = my_df['type'].astype(object)  # all-empty column is float
    elev_df = my_df['elev']
    kmsum_df = my_df[scale["week"]].copy()

    # print(type_df)
    num_plots = 3

    locale.setlocale(locale.LC_TIME, 'fr_FR.utf8')

    label_fontsize = 18
    bar_color = "black"
    moy_color = "red"
    type_colors = {"foncier": "#fff5ce",
                   "conso": "#ffd428",
                   "recup": "#b4c7dc",
                   "hiit": "#f10d0c",
                   "spec": "#afd095",
                   "deniv": "#ff972f",
                   "tempo": "#cc7a25",
                   "puissance": "#cc7a25",
                   "force": "#b80a09",
                   "course": "#009900"}

    monday_idx = pd.date_range(start=km_df.index[0], end=km_df.index[-1], freq=pd.offsets.Week(weekday=0))

    fig, ax = plt.subplots(num_plots, figsize=(20, 8), sharex=True)

    # Show Elevation
    elev_color = 'tab:green'
    ax0 = ax[0]
    ax0.set_ylim([-39, 1500])
    ax0.set_title("Dénivelé / sortie", y=1.0, pad=16)
    ax0.title.set_size(15)
    ax0.set_ylabel("D+ (m)", color=elev_color, fontsize=label_fontsize, loc="top")
    ax0.tick_params(axis='y', labelcolor=elev_color, labelsize=label_fontsize - 5)
    ax0.yaxis.tick_right()
    ax0.yaxis.set_label_position("left")

    for _hl in [0, 500, 1000]:
        # ax0.text(elev_df.index[0], _hl + 0.2, f"{_hl} m", color=elev_color, fontsize=12, horizontalalignment="right")
        ax0.axhline(_hl, color=elev_color, lw=0.8, alpha=1, linestyle='--')

    # ax0.set_ylim([-4000, 1000])
    elev_curve = _until_last(
        elev_df.interpolate(method="pchip", order=5), elev_df
    )
    ax0.plot(elev_curve.index, elev_curve, color=elev_color)
    ax0.scatter(elev_df.index, elev_df, marker="*", zorder=3, color="red", edgecolor="black", lw=0.5, s=120)
    # show start of weeks
    for monday in monday_idx:
        ax0.axvline(monday, color='black', lw=0.5, alpha=0.5, linestyle='-')

    # Cumulative elev
    cumul_color = 'darkgreen'
    ax6 = ax0.twinx()  # instantiate a second axes that shares the same x-axis
    cumulated_elev = elev_df.cumsum()
    ax6.plot(cumulated_elev.index, cumulated_elev, color=cumul_color, linewidth=2.5, marker='o', zorder=4, label='Sum D+ (m)')
    ax6.set_ylim([0, 30000])

    # Title
    ax6.set_ylabel("Sum D+ (m)", fontsize=label_fontsize, color=cumul_color)
    ax6.tick_params(axis='y', labelcolor=cumul_color)
    # ax0.set_ylim([0, 1000])

    ax1 = ax[1]

    ax1.set_title(f"{scale['what']} et Vitesse / sortie", y=1.0, pad=16)
    ax1.title.set_size(15)
    ax1.set_ylim([0, scale["ride_max"]])

    # ax1.set_xlabel("Lundis", fontsize=label_fontsize, labelpad=5.0, loc="left")

    # Different bar color depending on block type

    # 1- fill in NaN type
    type_df.fillna("inconnu", inplace=True)
    default_color = '#88e788'

    # 2- then apply color logic
    colors = type_df.map(lambda x: type_colors.get(x, default_color))

    # 3- draw km bars
    ax1.bar(ride_df.index, ride_df, color=colors, width=0.9, edgecolor="black", linewidth=0.5)
    for _dl in [scale["ride_ref"]]:
        ax1.text(km_df.index[0], _dl * 1.004, scale["label"](_dl), color="black", fontsize=12, horizontalalignment="right")
        ax1.axhline(_dl, color="black", lw=0.8, alpha=1, linestyle='-.')

    ax1.set_ylabel(f"{scale['what']} ({scale['short']})", color=bar_color, fontsize=label_fontsize, loc="bottom")
    ax1.tick_params(axis='y', labelcolor=bar_color, labelsize=label_fontsize - 5)

    # Show start of weeks as V-line
    for monday in monday_idx:
        ax1.axvline(monday, color='black', lw=0.5, alpha=0.5, linestyle='-')

    # Show mean speed as a red spline line with stars for each value
    ax2 = ax1.twinx()  # instantiate a second axes that shares the same x-axis
    ax2.set_ylim([5, 30])
    color = 'tab:red'
    for _hl in [20, 25]:
        xmax = ax2.get_xlim()[1]  # limite droite de l'axe X
        ax2.text(xmax, _hl + 0.2, f"{_hl} km/h", color=color, fontsize=12,
                 horizontalalignment="right", verticalalignment="bottom")
        ax2.axhline(_hl, color=color, lw=0.8, alpha=1, linestyle='--')

    ax2.set_ylabel('V. moy. (km/h)', color=color, fontsize=label_fontsize,
                   loc="top")  # we already handled the x-label with ax1
    ## Spline 3 (fall back to lower order when data is sparse)
    spline_order = min(3, len(moy_df.dropna()) - 1)
    moy_curve = _until_last(
        moy_df.interpolate(method="spline", order=spline_order), moy_df
    )
    ax2.plot(moy_curve.index, moy_curve, color="red", lw=2, zorder=-4)
    ## Claude Cubic
    # ax2.plot(moy_df.index, moy_df.interpolate(method="cubic"), color="red", lw=2, zorder=-4)
    ## Claude PCHip
    # from scipy import interpolate
    # f = interpolate.PchipInterpolator(moy_df.dropna().index, moy_df.dropna())
    # ax2.plot(moy_df.index, f(moy_df.index), color="red", lw=2, zorder=-4)
    ## Claude polynomial
    # ax2.plot(moy_df.index, moy_df.interpolate(method="polynomial", order=2), color="red", lw=2, zorder=-4)

    ax2.scatter(moy_df.index, moy_df, marker="*", zorder=3, color="lightgreen", edgecolor="black", lw=0.5, s=120)
    ax2.tick_params(axis='y', labelcolor=color, labelsize=label_fontsize - 5)

    ax3 = ax[2]

    ax3.set_title(f"Somme {scale['what'].lower()} / semaine ({scale['short']})", y=1.0, pad=16)
    ax3.title.set_size(15)

    w_km_color = '#1455C5'
    kmsum_df.replace(0, np.nan, inplace=True)
    kmsum_df.dropna(inplace=True)
    bar_container = ax3.bar(kmsum_df.index, kmsum_df, color=w_km_color, align='edge', width=2, zorder=2,
                            edgecolor="black")

    kmsum_labels = [scale["bar_label"](v) if pd.notna(v) else "" for v in kmsum_df]
    ax3.bar_label(bar_container, labels=kmsum_labels, label_type="edge", padding=10, zorder=8, color="black",
                  fontsize=scale["bar_fontsize"])
    # show start of weeks
    for monday in monday_idx:
        ax3.axvline(monday, color='black', lw=0.5, alpha=0.5, linestyle='-')
    ax3.set_ylim([0, scale["week_max"]])

    # Cumulative distance
    cumul_color = '#ff4000'
    ax4 = ax3.twinx()  # instantiate a second axes that shares the same x-axis
    cumulated_kms = kmsum_df.cumsum()
    ax4.plot(kmsum_df.index, cumulated_kms, color=cumul_color, linewidth=2.5, marker='o', zorder=4, label=f"Cumul ({scale['short']})")
    ax4.set_ylim([0, scale["cumul_max"]])

    # Title
    ax4.set_ylabel(f"Cumul ({scale['short']})", fontsize=label_fontsize, color=cumul_color)
    ax4.tick_params(axis='y', labelcolor=cumul_color)

    for _sl in scale["cumul_refs"]:
        xmax = ax4.get_xlim()[1]  # limite droite de l'axe X
        ax4.text(xmax, _sl * 1.0001, scale["cumul_label"](_sl), color=cumul_color, fontsize=12,
                 horizontalalignment="right", verticalalignment="bottom")
        ax4.axhline(_sl, color=cumul_color, lw=0.8, alpha=1, linestyle='--')

    # Set x ticks
    # date_format = '%d %b'
    #    https://stackoverflow.com/questions/65469640/major-tick-every-month-and-minor-tick-every-week-in-matplotlib
    # ax3.tick_params(axis='x', labelsize=label_fontsize-5, rotation=30)
    date_format = '%d'
    ax3.tick_params(axis='x', labelsize=label_fontsize - 5)
    # ax3.xaxis.set_minor_formatter(mdates.DateFormatter(date_format))
    # ax3.set_xticks(monday_idx)
    # ax3.set_xticklabels (ax3.get_xticklabels(), ha="right")
    ax3.set_ylabel(f"{scale['what']} ({scale['short']})", color=w_km_color, fontsize=label_fontsize, loc="bottom")
    months = mdates.MonthLocator(interval=1, bymonthday=15)
    months_fmt = mdates.DateFormatter('%b')
    ax3.xaxis.set_major_locator(months)
    ax3.xaxis.set_major_formatter(months_fmt, )
    days = mdates.WeekdayLocator(byweekday=0)
    ax3.xaxis.set_minor_locator(days)
    # ax3.xaxis.set_minor_formatter(ticker.FixedFormatter(ww.Week))
    ax3.xaxis.set_minor_formatter(mdates.DateFormatter("%d"))
    ax3.tick_params(axis='x', which='major', length=1.1, pad=30)
    fig.tight_layout()  # otherwise the right y-label is slightly clipped

    return fig


def plot_weekly_grid(weeks_km, columns=13):
    """Draw one square per week, colored by its km, `columns` weeks a row.

    weeks_km is [(monday, km)] oldest first (see intervals.weekly_km);
    rows read top to bottom, each labeled with its first Monday.
    """
    locale.setlocale(locale.LC_TIME, "fr_FR.utf8")
    cmap, norm = _week_scale()
    rows = math.ceil(len(weeks_km) / columns)

    fig, ax = plt.subplots(figsize=(14, 5))
    for i, (monday, km) in enumerate(weeks_km):
        row, col = divmod(i, columns)
        y = rows - 1 - row  # oldest weeks on top
        color, ink = _week_colors(km, cmap, norm)
        ax.add_patch(
            Rectangle((col + 0.05, y + 0.05), 0.9, 0.9, facecolor=color)
        )
        ax.text(col + 0.5, y + 0.78, f"{monday:%d/%m}", ha="center",
                va="center", color=ink, fontsize=8, alpha=0.8)
        ax.text(col + 0.5, y + 0.42, f"{km:.0f}", ha="center", va="center",
                color=ink, fontsize=15, weight="bold")

    ax.set_xlim(0, columns)
    ax.set_ylim(0, rows)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks(
        [rows - 1 - r + 0.5 for r in range(rows)],
        [f"{weeks_km[r * columns][0]:%d %b %Y}" for r in range(rows)],
    )
    ax.tick_params(length=0, labelsize=11)
    for spine in ax.spines.values():
        spine.set_visible(False)

    total = round(sum(km for _, km in weeks_km))
    first = weeks_km[0][0]
    last = weeks_km[-1][0] + timedelta(days=6)
    ax.set_title(
        f"km par semaine : {total} km sur {len(weeks_km)} semaines"
        f"  ({first:%d %b %Y} → {last:%d %b %Y})",
        fontsize=14, color=DARK_INK, pad=12,
    )
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=ax,
                 label="km / semaine", shrink=0.8, pad=0.02)
    fig.tight_layout()
    return fig


def _hours_label(hours):
    """4.5 -> '4h30'."""
    minutes = round(hours * 60)
    return f"{minutes // 60}h{minutes % 60:02d}"


def plot_season_grid(weeks, unit, today, title, columns=13):
    """Draw one square per season week, colored by its total, `columns`
    weeks a row.

    weeks is [(monday, total)] oldest first (see season.weekly_totals),
    total in km or hours (unit 'km' or 'hours'). Weeks after today's are
    drawn empty, today's week is outlined. title starts the figure title.
    """
    locale.setlocale(locale.LC_TIME, "fr_FR.utf8")
    in_hours = unit == "hours"
    cmap, norm = _week_scale(HOURS_SCALE if in_hours else KM_SCALE)
    label = _hours_label if in_hours else (lambda km: f"{km:.0f}")
    rows = math.ceil(len(weeks) / columns)
    this_monday = today - timedelta(days=today.weekday())

    fig, ax = plt.subplots(figsize=(14, 5))
    for i, (monday, total) in enumerate(weeks):
        row, col = divmod(i, columns)
        y = rows - 1 - row  # first weeks on top
        future = monday > this_monday
        if future:
            fill, ink, edge, width = FUTURE_WEEK, MUTED_INK, FUTURE_EDGE, 1
        else:
            fill, ink = _week_colors(total, cmap, norm)
            edge, width = "none", 0
        if monday == this_monday:
            edge, width = DARK_INK, 2.5
        ax.add_patch(
            Rectangle((col + 0.05, y + 0.05), 0.9, 0.9, facecolor=fill,
                      edgecolor=edge, linewidth=width)
        )
        ax.text(col + 0.5, y + 0.78, f"{monday:%d/%m}", ha="center",
                va="center", color=ink, fontsize=8, alpha=0.8)
        if not future:
            ax.text(col + 0.5, y + 0.42, label(total), ha="center",
                    va="center", color=ink, fontsize=15, weight="bold")

    ax.set_xlim(0, columns)
    ax.set_ylim(0, rows)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks(
        [rows - 1 - r + 0.5 for r in range(rows)],
        [f"{weeks[r * columns][0]:%d %b %Y}" for r in range(rows)],
    )
    ax.tick_params(length=0, labelsize=11)
    for spine in ax.spines.values():
        spine.set_visible(False)

    total = label(sum(t for _, t in weeks))
    first = weeks[0][0]
    last = weeks[-1][0] + timedelta(days=6)
    ax.set_title(
        f"{title} : {total}{'' if in_hours else ' km'}"
        f"  ({first:%d %b %Y} → {last:%d %b %Y})",
        fontsize=14, color=DARK_INK, pad=12,
    )
    bar = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=ax,
                       label=f"{'heures' if in_hours else 'km'} / semaine",
                       shrink=0.8, pad=0.02)
    if in_hours:
        bar.set_ticks(range(HOURS_SCALE + 1),
                      labels=[f"{h}h" for h in range(HOURS_SCALE + 1)])
    fig.tight_layout()
    return fig


def plot_years_grid(km_by_week, last_week, columns=13):
    """One block per ISO year, `columns` weeks a row, from the first year
    in km_by_week to last_week ((iso_year, iso_week)), which is the last
    square drawn. Each square shows its week number and km; the year and
    its total sit left of its block.

    km_by_week is {(iso_year, iso_week): km} (see intervals.km_by_iso_week).
    """
    cmap, norm = _week_scale()
    first_year, last_year = min(km_by_week)[0], last_week[0]
    gap = 0.7
    blocks = []  # (year, weeks drawn, rows, top y)
    top = 0
    for year in range(first_year, last_year + 1):
        weeks = date(year, 12, 28).isocalendar()[1]  # 52 or 53
        rows = math.ceil(weeks / columns)
        drawn = last_week[1] if year == last_year else weeks
        blocks.append((year, drawn, rows, top))
        top += rows + gap

    fig, ax = plt.subplots(figsize=(11, 0.62 * top + 0.6))
    for year, drawn, rows, y0 in blocks:
        for week in range(1, drawn + 1):
            row, col = divmod(week - 1, columns)
            x, y = col, y0 + row
            km = km_by_week.get((year, week), 0)
            fill, ink = _week_colors(km, cmap, norm)
            ax.add_patch(
                Rectangle((x + 0.05, y + 0.05), 0.9, 0.9, facecolor=fill)
            )
            ax.text(x + 0.5, y + 0.24, f"S{week}", ha="center",
                    va="center", color=ink, fontsize=7, alpha=0.8)
            if km:
                ax.text(x + 0.5, y + 0.6, f"{km:.0f}", ha="center",
                        va="center", color=ink, fontsize=13,
                        weight="bold")
        total = sum(km for (y_, _), km in km_by_week.items() if y_ == year)
        middle = y0 + rows / 2
        ax.text(-0.3, middle - 0.2, f"{year}", ha="right", va="center",
                fontsize=17, weight="bold", color=DARK_INK)
        ax.text(-0.3, middle + 0.4, f"{total:.0f} km", ha="right",
                va="center", fontsize=10, color=MUTED_INK)

    ax.set_xlim(-2.3, columns)
    ax.set_ylim(top - gap, 0)  # first year on top
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(f"km par semaine, {first_year} → {last_year}",
                 fontsize=14, color=DARK_INK, loc="left")
    fig.tight_layout()
    return fig
