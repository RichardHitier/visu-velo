"""All intervals.icu activities, for the home page.

download_intervals_activities.py writes them to data/intervals/activities.json
(one dict per activity, see activity_row); the home page sums them by sport
and period (see periods), and draws them on a day-by-day axis.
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


def merge_activities(kept, fresh, oldest):
    """Rows of kept dated before oldest (an ISO date), then fresh ones:
    the download from oldest to today keeps the history already saved."""
    older = [row for row in kept or [] if row["date"] < oldest]
    return sorted(older + fresh, key=lambda row: row["date"])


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


def _week(monday):
    sunday = monday + timedelta(days=6)
    if monday.year != sunday.year:
        label = (
            f"du {monday.day} {MONTHS[monday.month - 1]} {monday.year}"
            f" au {sunday.day} {MONTHS[sunday.month - 1]} {sunday.year}"
        )
    elif monday.month != sunday.month:
        label = (
            f"du {monday.day} {MONTHS[monday.month - 1]}"
            f" au {sunday.day} {MONTHS[sunday.month - 1]} {sunday.year}"
        )
    else:
        label = f"du {monday.day} au {sunday.day} {MONTHS[sunday.month - 1]} {sunday.year}"
    return {"start": monday.isoformat(), "end": sunday.isoformat(), "label": label}


def _month(first):
    following = (first + timedelta(days=32)).replace(day=1)
    return {
        "start": first.isoformat(),
        "end": (following - timedelta(days=1)).isoformat(),
        "label": f"{MONTHS[first.month - 1]} {first.year}",
    }


def _season(start):
    return {
        "start": start.isoformat(),
        "end": date(start.year + 1, 10, 31).isoformat(),
        "label": f"saison {start.year % 100:02d}-{(start.year + 1) % 100:02d}",
    }


def periods(today, first=None):
    """Every week (Monday to Sunday), month and season (Nov 1 to Oct 31),
    oldest first, from the one holding first (default: today) to the one
    holding today; each {start, end, label}. The home page arrows step
    through them."""
    first = min(first or today, today)
    weeks, monday = [], first - timedelta(days=first.weekday())
    while monday <= today:
        weeks.append(_week(monday))
        monday += timedelta(days=7)
    months, day = [], first.replace(day=1)
    while day <= today:
        months.append(_month(day))
        day = (day + timedelta(days=32)).replace(day=1)
    seasons, start = [], season_start(first)
    while start <= today:
        seasons.append(_season(start))
        start = start.replace(year=start.year + 1)
    return {"semaine": weeks, "mois": months, "saison": seasons}
