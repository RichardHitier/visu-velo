#!/usr/bin/env python3
"""Download intervals.icu activities for the home page.

Usage:
    python download_intervals_activities.py                     # this season
    python download_intervals_activities.py --oldest 2025-11-01

Needs INTERVALS_API_KEY and INTERVALS_ATHLETE_ID in the environment.
Replaces in data/intervals/activities.json every ride, swim and walk
from --oldest (default: Nov 1 of this season) to today; the older ones
already in the file are kept (once by hand with an older --oldest for
the history).
"""

import argparse
import os
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from velo_tools.activities import (
    activity_rows,
    load_activities,
    merge_activities,
    save_activities,
    season_start,
)
from velo_tools.intervals import fetch_activities

OUTPUT = Path(__file__).resolve().parent / "data" / "intervals" / "activities.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--oldest",
        type=date.fromisoformat,
        default=season_start(date.today()),
        help="first day (YYYY-MM-DD), default Nov 1 of this season",
    )
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    try:
        api_key = os.environ["INTERVALS_API_KEY"]
        athlete_id = os.environ["INTERVALS_ATHLETE_ID"]
    except KeyError as missing:
        sys.exit(f"Missing environment variable {missing}")

    rows = activity_rows(
        fetch_activities(athlete_id, api_key, args.oldest, date.today())
    )
    save_activities(
        args.output,
        merge_activities(load_activities(args.output), rows, args.oldest.isoformat()),
    )
    counts = Counter(row["sport"] for row in rows)
    print(
        f"{len(rows)} activities since {args.oldest}: "
        + ", ".join(f"{sport} {n}" for sport, n in sorted(counts.items()))
    )


if __name__ == "__main__":
    main()
