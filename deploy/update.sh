#!/usr/bin/env bash
# Add the new intervals.icu rides to the current season's ODS on the VPS,
# and their GPS tracks to data/intervals/ for the /routes map.
# Run nightly by visu-velo-update.timer, by velo-push after an upload,
# by the web app's « Update from intervals.icu » button (POST /update),
# or by hand: deploy/update.sh
# Needs INTERVALS_API_KEY and INTERVALS_ATHLETE_ID (see visu-velo-update.service).
set -euo pipefail

cd "$(dirname "$0")/.."
DATA_DIR="${VISU_VELO_ODS_DIR:-/home/debian/visu-velo-data}"
PYTHON="${PYTHON:-.venv/bin/python}"   # set by the web app to its own Python

# Tracks of the last 60 days (the whole history: once by hand, with --oldest).
# A failed ride is asked for again next time; it must not block the ODS update.
"$PYTHON" download_intervals_tracks.py \
    || echo "Some tracks failed, retried next run" >&2

# Season YY-YY runs from Nov 1 to Oct 31
year=$(date +%y); month=$(date +%-m)
if (( month < 11 )); then year=$(printf '%02d' $((10#$year - 1))); fi
ods="$DATA_DIR/ProgrammeCyclo_${year}-$(printf '%02d' $((10#$year + 1))).ods"
[[ -f $ods ]] || { echo "No $ods: create it on the PC, then velo-push" >&2; exit 1; }

# One update at a time; write a copy, then swap it in, so the site and
# velo-pull never read a half-written file
exec 9>"$DATA_DIR/.update.lock"
flock 9
tmp="$ods.tmp.ods"
"$PYTHON" download_intervals.py "$ods" --output "$tmp"
mv "$tmp" "$ods"
