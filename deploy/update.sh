#!/usr/bin/env bash
# Add the new intervals.icu rides to the current season's ODS on the VPS,
# and their GPS tracks to data/intervals/ for the /routes map.
# Run nightly by visu-velo-update.timer, by velo-push after an upload,
# by the web app's « Update from intervals.icu » button (POST /update),
# or by hand: deploy/update.sh
# Needs INTERVALS_API_KEY and INTERVALS_ATHLETE_ID: from ~/.config/visu-velo/intervals.env
# (the VPS) or from the environment (the PC).
set -euo pipefail

cd "$(dirname "$0")/.."
DATA_DIR="${VISU_VELO_ODS_DIR:-/home/debian/visu-velo-data}"
PYTHON="${PYTHON:-.venv/bin/python}"   # set by the web app to its own Python

# intervals.icu keys: loaded here, so the timer, velo-push and the web
# button all get them (absent on the PC: keys come from the shell)
ENV_FILE="${VISU_VELO_ENV_FILE:-${HOME:-}/.config/visu-velo/intervals.env}"
if [[ -f $ENV_FILE ]]; then set -a; . "$ENV_FILE"; set +a; fi

# One update at a time. The web button (VISU_VELO_UPDATE_NOWAIT set) doesn't
# wait for the other one: it would exceed gunicorn's timeout; it exits 75.
exec 9>"$DATA_DIR/.update.lock"
if [[ -n ${VISU_VELO_UPDATE_NOWAIT:-} ]]; then
    flock -n 9 || { echo "Another update is running." >&2; exit 75; }
else
    flock 9
fi

# Tracks of the last 60 days (the whole history: once by hand, with --oldest).
# A failed ride is asked for again next time; it must not block the ODS update.
"$PYTHON" download_intervals_tracks.py \
    || echo "Some tracks failed, retried next run" >&2

# Every ride, swim and walk of the season, for the home page
"$PYTHON" download_intervals_activities.py \
    || echo "Activities not updated, retried next run" >&2

# Season YY-YY runs from Nov 1 to Oct 31
year=$(date +%y); month=$(date +%-m)
if (( month < 11 )); then year=$(printf '%02d' $((10#$year - 1))); fi
ods="$DATA_DIR/ProgrammeCyclo_${year}-$(printf '%02d' $((10#$year + 1))).ods"
[[ -f $ods ]] || { echo "No $ods: create it on the PC, then velo-push" >&2; exit 1; }

# Write a copy, then swap it in, so the site and velo-pull never read a
# half-written file
tmp="$ods.tmp.ods"
"$PYTHON" download_intervals.py "$ods" --output "$tmp"
mv "$tmp" "$ods"

# Draw the current season's charts now (rides and weeks, km and minutes),
# so visitors never wait for them; older seasons stay in the cache.
VISU_VELO_ODS_DIR="$DATA_DIR" "$PYTHON" draw_season_charts.py "$DATA_DIR" \
    || echo "Season charts not drawn, drawn at the first visit" >&2
