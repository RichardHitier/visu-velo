#!/usr/bin/env python3
"""Download the GPS tracks of intervals.icu rides for the /routes map.

Usage:
    python download_intervals_tracks.py                  # last 60 days
    python download_intervals_tracks.py --oldest 2020-01-01

Needs INTERVALS_API_KEY and INTERVALS_ATHLETE_ID in the environment.
One file per ride in data/intervals/<id>.json; rides already there are
skipped. A ride without GPS is stored with an empty track, so it is not
asked for again. Strava imports are skipped: intervals.icu does not give
their data through its API.
"""

import argparse
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests

from velo_tools.intervals import fetch_activities, fetch_track, is_ride
from velo_tools.tracks import ride_to_route, save_track, track_path

DATA_DIR = Path(__file__).resolve().parent / "data" / "intervals"
DEFAULT_DAYS = 60
PAUSE_S = 0.2  # between two tracks, to stay gentle with intervals.icu


def rides_to_fetch(activities, data_dir):
    """Rides of activities that have no file in data_dir yet, oldest first."""
    rides = [
        a
        for a in activities
        if is_ride(a)
        and a.get("source") != "STRAVA"
        and not track_path(data_dir, a["id"]).exists()
    ]
    return sorted(rides, key=lambda a: a["start_date_local"])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--oldest",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=DEFAULT_DAYS),
        help=f"first day (YYYY-MM-DD), default {DEFAULT_DAYS} days ago",
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()

    try:
        api_key = os.environ["INTERVALS_API_KEY"]
        athlete_id = os.environ["INTERVALS_ATHLETE_ID"]
    except KeyError as missing:
        sys.exit(f"Missing environment variable {missing}")

    activities = fetch_activities(athlete_id, api_key, args.oldest, date.today())
    rides = rides_to_fetch(activities, args.data_dir)
    failed = 0
    for ride in rides:
        try:
            points = fetch_track(ride["id"], api_key)
        except requests.RequestException as error:
            print(f"{ride['id']}: {error}", file=sys.stderr)
            failed += 1
            continue
        route = ride_to_route(ride, points)
        save_track(args.data_dir, route)
        print(f"{route['date']}  {route['name']:<30} {len(points):>6} points")
        time.sleep(PAUSE_S)
    print(f"{len(rides) - failed} new rides, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
