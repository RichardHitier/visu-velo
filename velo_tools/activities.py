"""All intervals.icu activities of the season, for the home page.

download_intervals_activities.py writes them to data/intervals/activities.json
(one dict per activity, see activity_row); the home page sums them by sport
and period, and draws one bar per activity.
"""

import json
from datetime import date, timedelta
from pathlib import Path

# intervals.icu type -> sport of the home page; other types are left out
SPORTS = {
    "Ride": "velo",
    "VirtualRide": "velo",
    "GravelRide": "velo",
    "MountainBikeRide": "velo",
    "EBikeRide": "velo",
    "Swim": "nage",
    "OpenWaterSwim": "nage",
    "Walk": "rando",
    "Hike": "rando",
}
SPORT_LABELS = {"velo": "Vélo", "nage": "Natation", "rando": "Rando"}
PERIODS = ("semaine", "mois", "saison")
MONTHS = [
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet",
    "août", "septembre", "octobre", "novembre", "décembre",
]  # fmt: skip


def _rounded(value, digits=None):
    return None if value is None else round(value, digits)


def activity_row(activity):
    """Home page row of one intervals.icu activity, or None for a sport
    the page does not show. load, fatigue (atl) and fitness (ctl) are
    kept for later pages."""
    sport = SPORTS.get(activity.get("type"))
    if sport is None:
        return None
    return {
        "id": str(activity["id"]),
        "date": activity["start_date_local"][:10],
        "sport": sport,
        "name": activity.get("name") or "",
        "seconds": activity.get("moving_time") or 0,
        "km": _rounded((activity.get("distance") or 0) / 1000, 2),
        "load": activity.get("icu_training_load"),
        "fatigue": _rounded(activity.get("icu_atl"), 1),
        "fitness": _rounded(activity.get("icu_ctl"), 1),
    }


def activity_rows(activities):
    """Rows of the shown sports, oldest first."""
    rows = [row for row in map(activity_row, activities) if row]
    return sorted(rows, key=lambda row: row["date"])


def save_activities(path, rows):
    """Write rows to path (written aside, then renamed, so the site never
    reads half a file)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def load_activities(path):
    """Rows written by save_activities, or None when the file is missing."""
    path = Path(path)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def season_start(today):
    """Nov 1 that starts the season of today."""
    year = today.year if today.month >= 11 else today.year - 1
    return date(year, 11, 1)


def period_starts(today):
    """First and last day of each period around today: this week (Monday to
    Sunday), this month (1st to last day), this season (Nov 1 to today, so
    that the chart axis doesn't squeeze the rides seen so far), with a
    caption for each."""
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    first = today.replace(day=1)
    last_of_month = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    start = season_start(today)
    if monday.month == sunday.month:
        week = (
            f"du lundi {monday.day} au dimanche {sunday.day} {MONTHS[sunday.month - 1]}"
        )
    else:
        week = (
            f"du lundi {monday.day} {MONTHS[monday.month - 1]}"
            f" au dimanche {sunday.day} {MONTHS[sunday.month - 1]}"
        )
    return {
        "semaine": {
            "start": monday.isoformat(),
            "end": sunday.isoformat(),
            "caption": week,
        },
        "mois": {
            "start": first.isoformat(),
            "end": last_of_month.isoformat(),
            "caption": f"{MONTHS[today.month - 1]} {today.year}",
        },
        "saison": {
            "start": start.isoformat(),
            "end": today.isoformat(),
            "caption": f"saison {start.year % 100:02d}-{(start.year + 1) % 100:02d},"
            " depuis le 1er novembre",
        },
    }
