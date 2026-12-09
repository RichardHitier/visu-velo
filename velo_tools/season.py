"""The 52 calendar weeks of a cycling season and their totals.

A season (ProgrammeCyclo_YY-YY.ods) runs from Nov 1 to Oct 31; its grid
shows 52 Monday-to-Sunday weeks starting on the first Monday on or after
Nov 1. Days before that Monday are left out, so each week belongs to one
season only.
"""

import re
from datetime import date, timedelta
from pathlib import Path

SEASON_WEEKS = 52

UNITS = {
    "km": lambda ride: ride["km"],
    "minutes": lambda ride: ride["temps"].total_seconds() / 60,
}
UNIT_LABELS = {"km": "km", "minutes": "minutes"}  # as shown to the user


def season_first_monday(path):
    """First Monday on or after Nov 1 of the season named in path:
    ProgrammeCyclo_26-27.ods starts on Monday 2026-11-02.
    """
    match = re.search(r"(\d{2})-\d{2}", Path(path).stem)
    if not match:
        raise ValueError(f"No season 'YY-YY' in file name {path}")
    nov_1 = date(2000 + int(match.group(1)), 11, 1)
    return nov_1 + timedelta(days=-nov_1.weekday() % 7)


def weekly_totals(rides, first_monday, unit="km", weeks=SEASON_WEEKS):
    """Return [(monday, total)] for `weeks` weeks from first_monday,
    oldest first; total is in km or minutes (unit 'km' or 'minutes'), 0 for
    a week without rides. Rides outside these weeks are ignored.

    rides are dicts with date, km and temps (see journal.read_rides).
    """
    value = UNITS[unit]
    mondays = [first_monday + timedelta(weeks=n) for n in range(weeks)]
    totals = dict.fromkeys(mondays, 0)
    for ride in rides:
        monday = ride["date"] - timedelta(days=ride["date"].weekday())
        if monday in totals:
            totals[monday] += value(ride)
    return list(totals.items())


def home_summary(rides, today):
    """Figures of the home page: season totals (km, minutes, rides),
    and km and minutes of today's week and of the week before.

    rides are dicts with date, km and temps (see journal.read_rides).
    """
    monday = today - timedelta(days=today.weekday())
    weeks = {"week": monday, "last_week": monday - timedelta(weeks=1)}
    summary = {"season": {"km": 0, "minutes": 0, "rides": len(rides)}}
    summary |= {key: {"km": 0, "minutes": 0} for key in weeks}
    for ride in rides:
        km = UNITS["km"](ride)
        minutes = UNITS["minutes"](ride)
        summary["season"]["km"] += km
        summary["season"]["minutes"] += minutes
        ride_monday = ride["date"] - timedelta(days=ride["date"].weekday())
        for key, start in weeks.items():
            if ride_monday == start:
                summary[key]["km"] += km
                summary[key]["minutes"] += minutes
    return summary
