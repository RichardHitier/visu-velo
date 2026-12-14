# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Generate yearly cycling program graphs (saves PNG files)
python show_graphs.py bike save 2

# Display graph on screen (only first program)
python show_graphs.py bike show 1

# Print raw ODS data
python show_graphs.py print /path/to/program.ods

# Analyze a FIT file
python show_graphs.py fit /path/to/file.fit

# Run web server
gunicorn visu_velo_web:app
```

Tests: `workon visu-velo && python -m pytest -q`.

## Architecture

The pipeline is: ODS/FIT file → `velo_tools/readers.py` → `velo_tools/graphers.py` → PNG or web.

**`velo_tools/readers.py`**
- `ods_to_df(file_path)` — reads the "Journal" sheet (header row 4, date index at column 3) from a cycling program ODS file; reindexes to a full Nov 1 → Oct 31 season date range
- `summarize(my_df)` — adds a `week_sum` column (total km per week, keyed to Mondays)
- `fit_to_df(path)` — reads a CSV-format FIT export (not raw FIT binary); returns a DataFrame indexed by date

**`velo_tools/graphers.py`**
- `show_resume(my_df)` — produces a 3-subplot matplotlib figure (20×8 in): elevation per ride + cumulative D+, daily km by training zone + speed spline, weekly km bars + cumulative distance
- Training zone colors are defined inline in `show_resume`; NaN type defaults to `"inconnu"` (light green)
- French locale is set at call time: `locale.setlocale(locale.LC_TIME, 'fr_FR.utf8')`

**`show_graphs.py`** — CLI entry point; hardcodes ODS file paths to `/home/richard/03COMMON/0000velo/ProgrammeCyclo_*.ods`

**`visu_velo_web.py` / `web/`** — Flask app with routes `/` (home: the cyclist picture at a fixed ratio, `static/cyclist-mobile.webp` 5:2 (1200×480) up to 600px, `static/cyclist.jpg` cropped to 16:5 above, as a 9rem band, then the intervals.icu activities up to today from `data/intervals/activities.json` — written by `download_intervals_activities.py` in `update.sh` (this season replaced, older rows kept: `merge_activities`; history once by hand with `--oldest`), rows of `velo_tools/activities.py`: sport velo/nage/rando, seconds, km, load, fatigue `icu_atl`, fitness `icu_ctl`; `static/home.js` sums them for the sports switched on (several at once) and the period: `periods(today, first activity)` lists every week, month and season (`start`, `end`, `label`) oldest first, the ‹ › arrows step through them (the latest shown first; another period kind keeps the date shown). Shown as: three tiles (count, H:MM, km), sport buttons, period buttons, ‹ label ›, then an SVG histogram on a day axis from the period's `start` to its `end` (week Mon→Sun with each day labelled, month 1st→last day with a tick per day and Mondays numbered and a line before each Monday; chart at most 45vh high, drawn 720 wide above 600px (`WIDE`) so it fills the column without getting taller): one bar per activity, height = its time on a fixed 0–4 h axis (`TOP_MINUTES`), activities of the same day side by side (`dayBars`); season Nov 1→Oct 31 with month names: one bar per Monday week, sports stacked, 0–12 h axis (`WEEK_TOP_MINUTES`, `weekBars`); choice kept in `localStorage`; `TODAY` config fixes the date in tests; a message before the first download. `season.home_summary` is no longer used by the page), `/routes` (map of the OpenRunner routes, or with `?source=intervals` of the rides recorded on intervals.icu; switch in the header, `class="current"`; 400 for another source), `/api/routes?source=…` (its JSON; intervals tracks read from `data/intervals/` by `velo_tools/tracks.py`, cached per folder mtime so the nightly download shows without a restart) and `/rides?unit=km|minutes` (page showing `/rides.svg` full width, km/minutes toggle), `/rides.svg?unit=…` (current season `show_resume`, 3 panels ride by ride; with minutes, panels 2-3 show ride/week times in minutes, see `RESUME_UNITS`), `/weeks?unit=km|minutes` (page with km/minutes toggle) and `/weeks.svg?unit=…` (the season's 52 Monday weeks from the first Monday on or after Nov 1, `velo_tools/season.py` + `plot_season_grid`). All four take `?season=25-26` (default: current season; 400 if malformed, 404 if no ODS); pages show ◀ ▶ links to adjacent seasons that have an ODS (`_season_nav.html`). Every page starts with the site menu `_menu.html` (`static/menu.css`; above 600px its links and button sit on the edges of the 60rem page column), current page marked `aria-current`, first item a home link with an inline SVG cyclist; on its right, the « Update from intervals.icu » button POSTs to `/update`, which runs `deploy/update.sh` (the nightly update, `UPDATE_COMMAND`) with `PYTHON` = the app's Python and `VISU_VELO_ODS_DIR` = `ODS_DIR`, then shows its output (`update.html`) and a link back to the page (`next`, local paths only). Same behaviour locally and on the VPS: `update.sh` loads the keys itself from `~/.config/visu-velo/intervals.env` (`VISU_VELO_ENV_FILE`) when present, else uses the environment; `gunicorn.conf.py` (read from the repo) sets `timeout = 120` and `workers = 2` (pages stay served during an update). `update.sh` holds `.update.lock` for the whole run; from the button (`VISU_VELO_UPDATE_NOWAIT`) it doesn't wait for another update but exits 75, shown as « Une mise à jour est déjà en cours » (`run_update` status `busy`). Every page ends with `_footer.html`: « visu-velo <version> », read once at startup from `VERSION` (repo root, semver; Claude bumps it before each commit: minor for a feature, patch for a fix). ODS read from `VISU_VELO_ODS_DIR`, default `/home/richard/03COMMON/0000velo`. SVGs are cached on disk in `VISU_VELO_CACHE_DIR` (default `/tmp/visu-velo-cache`) by `_cached_svg`, keyed by the ODS mtime (plus today for `/weeks.svg`), so a graph is redrawn only after the ODS changes. At the end of `deploy/update.sh`, `draw_season_charts.py [ODS_DIR]` draws the current season's 4 charts (rides/weeks × km/minutes) into that cache through the Flask test client, not HTTP (the update button runs update.sh inside a gunicorn worker), so visitors don't wait for them. Deployed via Heroku (`Procfile`).

**`download_intervals_tracks.py`** — GPS tracks of intervals.icu rides (`fetch_track`: latitudes in `data`, longitudes in `data2`, `None` without fix) → `data/intervals/<id>.json`, a summary shaped like the OpenRunner ones (Douglas-Peucker to ~10 m, Google encoded polyline). Rides without GPS are stored with an empty polyline so they are not asked again; Strava imports are skipped (no data through the API). Last 60 days by default (`--oldest` for the history); run nightly on the VPS by `deploy/update.sh`.

**Utility scripts** (standalone, not imported elsewhere):
- `stravagpx2csv.py` — GPX → CSV conversion
- `merge_gpx.py` — merges multiple GPX files
- `reduce_1s_to_1m.py` — downsamples 1-second CSV data to 1-minute averages
- `csv_analysis.py` — heart rate zone analysis from CSV
- `fit_analyse.py` — detects sustained effort periods in FIT data to estimate LTHR

## Key data notes

- ODS files use activity columns: `type, km, temps, elev, zone, moy`
- `fit_to_df` reads a **CSV** (not binary FIT); the raw-to-CSV conversion happens outside this repo
- Season bounds: November 1 of the first data year through October 31 of the next
