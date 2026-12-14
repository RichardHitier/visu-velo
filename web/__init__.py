import datetime
import io
import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # server side: no display, figures are only saved

import matplotlib.pyplot as plt  # noqa: E402
from flask import (  # noqa: E402
    Flask,
    Response,
    abort,
    jsonify,
    render_template,
    request,
    url_for,
)
from odf.opendocument import load  # noqa: E402

from velo_tools.activities import (  # noqa: E402
    PERIODS,
    SPORT_LABELS,
    load_activities,
    periods,
)
from velo_tools.graphers import plot_season_grid, show_resume  # noqa: E402
from velo_tools.journal import (  # noqa: E402
    adjacent_season,
    current_season_file,
    read_rides,
    season_file,
)
from velo_tools.openrunner import load_routes  # noqa: E402
from velo_tools.readers import ods_to_df, summarize  # noqa: E402
from velo_tools.season import (  # noqa: E402
    UNIT_LABELS,
    UNITS,
    season_first_monday,
    weekly_totals,
)
from velo_tools.tracks import load_tracks  # noqa: E402

OPENRUNNER_DIR = Path(__file__).resolve().parent.parent / "data" / "openrunner"
INTERVALS_DIR = Path(__file__).resolve().parent.parent / "data" / "intervals"
# ?source= of /routes: (title, config key of its folder)
ROUTE_SOURCES = {
    "openrunner": ("Parcours OpenRunner", "OPENRUNNER_DIR"),
    "intervals": ("Sorties intervals.icu", "INTERVALS_DIR"),
}
ODS_DIR = os.environ.get(
    "VISU_VELO_ODS_DIR", "/home/richard/03COMMON/0000velo"
)
CACHE_DIR = os.environ.get("VISU_VELO_CACHE_DIR", "/tmp/visu-velo-cache")
# The same update as the nightly timer and velo-push (tracks + season ODS)
UPDATE_COMMAND = [
    str(Path(__file__).resolve().parent.parent / "deploy" / "update.sh")
]
UPDATE_TIMEOUT_S = 100  # below gunicorn's --timeout 120
UPDATE_BUSY_EXIT = 75  # update.sh: another update holds the lock
# Version shown in the footer; bumped before each commit
VERSION_FILE = Path(__file__).resolve().parent.parent / "VERSION"


@lru_cache
def cached_routes(data_dir):
    """Route summaries of data_dir, read once per process."""
    return load_routes(data_dir)


@lru_cache(maxsize=4)
def cached_tracks(data_dir, stamp):
    """Ride tracks of data_dir; stamp (the folder's mtime) changes when the
    nightly download adds a ride, so new rides show without a restart."""
    return load_tracks(data_dir)


def _requested_source():
    """?source= of /routes and /api/routes (default openrunner); 400 if
    unknown."""
    source = request.args.get("source", "openrunner")
    if source not in ROUTE_SOURCES:
        abort(400, f"Unknown source {source!r}")
    return source


def _season_name(path):
    """'26-27' for ProgrammeCyclo_26-27.ods."""
    return path.stem.removeprefix("ProgrammeCyclo_")


def _requested_season(ods_dir):
    """(season, path) of the request's ?season= (the current season by
    default); 400 if it is malformed, 404 if its ODS is missing."""
    season = request.args.get("season")
    if season is None:
        path = current_season_file(ods_dir)
    else:
        try:
            path = season_file(ods_dir, season)
        except ValueError as error:
            abort(400, str(error))
    if not path.exists():
        abort(404, f"No season file {path.name}")
    return _season_name(path), path


def _season_nav(endpoint, season, ods_dir, **args):
    """Template values for the ◀ ▶ links: prev/next season and their URL
    (endpoint with args kept), None where that season has no ODS."""
    nav = {}
    for key, step in (("prev", -1), ("next", 1)):
        other = adjacent_season(season, step)
        exists = season_file(ods_dir, other).exists()
        nav[key] = other if exists else None
        nav[f"{key}_url"] = (
            url_for(endpoint, season=other, **args) if exists else None
        )
    return nav


def _requested_unit():
    """The ?unit= of the request ('km' by default); 400 if unknown."""
    unit = request.args.get("unit", "km")
    if unit not in UNITS:
        abort(400, f"unit must be one of {', '.join(UNITS)}")
    return unit


def _cached_svg(cache_dir, name, stamp, make_fig):
    """SVG response of make_fig(), kept as cache_dir/name_stamp.svg.

    stamp changes when the figure must be redrawn (the ODS was modified,
    a new day...): the figure is then drawn once and the older
    name_*.svg files are removed. The file is written under a temporary
    name then renamed, so concurrent workers never read half a file.
    """
    cache_dir = Path(cache_dir)
    path = cache_dir / f"{name}_{stamp}.svg"
    if not path.exists():
        fig = make_fig()
        svg = io.StringIO()
        fig.savefig(svg, format="svg")
        plt.close(fig)
        cache_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", dir=cache_dir, suffix=".tmp", delete=False
        ) as tmp:
            tmp.write(svg.getvalue())
        os.replace(tmp.name, path)
        for old in cache_dir.glob(f"{name}_*.svg"):
            if old != path:
                old.unlink(missing_ok=True)
    return Response(path.read_text(), mimetype="image/svg+xml")


def _local_path(url):
    """url if it is a path of this site ('/weeks?unit=km'), else '/': the
    update page must not link to another site."""
    if url.startswith("/") and not url.startswith(("//", "/\\")):
        return url
    return "/"


def run_update(command, ods_dir, timeout=UPDATE_TIMEOUT_S):
    """Run the update command with this Python and ods_dir; return
    (status, output): status 'ok', 'failed' or 'busy' (another update is
    running: the command doesn't wait for it), output being stdout and
    stderr together."""
    env = {
        **os.environ,
        "PYTHON": sys.executable,
        "VISU_VELO_ODS_DIR": str(ods_dir),
        "VISU_VELO_UPDATE_NOWAIT": "1",
    }
    try:
        result = subprocess.run(
            command,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        output = error.output or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        return "failed", f"{output}\nStopped after {timeout} s."
    if result.returncode == UPDATE_BUSY_EXIT:
        return "busy", result.stdout
    return ("ok" if result.returncode == 0 else "failed"), result.stdout


def create_app():
    app = Flask(__name__)
    app.config.setdefault("OPENRUNNER_DIR", OPENRUNNER_DIR)
    app.config.setdefault("INTERVALS_DIR", INTERVALS_DIR)
    app.config.setdefault("ODS_DIR", ODS_DIR)
    app.config.setdefault("CACHE_DIR", CACHE_DIR)
    app.config.setdefault("UPDATE_COMMAND", UPDATE_COMMAND)
    app.config.setdefault("VERSION", VERSION_FILE.read_text().strip())

    @app.context_processor
    def version():
        """{{ version }} in every template, for the footer."""
        return {"version": app.config["VERSION"]}

    @app.post("/update")
    def update():
        """Run the intervals.icu update now (menu button), then show its
        output with a link back to the page the button was on."""
        status, output = run_update(
            app.config["UPDATE_COMMAND"], app.config["ODS_DIR"]
        )
        back = _local_path(request.form.get("next", "/"))
        return render_template(
            "update.html", status=status, output=output, back=back
        )

    @app.route("/routes")
    def routes():
        """Map of the OpenRunner routes, or of the rides recorded on
        intervals.icu with ?source=intervals."""
        source = _requested_source()
        return render_template(
            "routes.html",
            source=source,
            title=ROUTE_SOURCES[source][0],
            sources={key: title for key, (title, _) in ROUTE_SOURCES.items()},
        )

    @app.route("/api/routes")
    def api_routes():
        source = _requested_source()
        data_dir = Path(app.config[ROUTE_SOURCES[source][1]])
        if source == "openrunner":
            return jsonify(cached_routes(str(data_dir)))
        stamp = data_dir.stat().st_mtime_ns if data_dir.exists() else 0
        return jsonify(cached_tracks(str(data_dir), stamp))

    @app.route("/rides")
    def rides():
        """Page showing a season ride by ride (3 panels) in km or minutes,
        ?season=25-26&unit=minutes."""
        ods_dir = app.config["ODS_DIR"]
        unit = _requested_unit()
        other = "minutes" if unit == "km" else "km"
        season, _ = _requested_season(ods_dir)
        return render_template(
            "rides.html", season=season,
            unit=unit, other=other, other_label=UNIT_LABELS[other],
            **_season_nav("rides", season, ods_dir, unit=unit),
        )

    @app.route("/rides.svg")
    def rides_svg():
        """A season summary (3 panels) as SVG, read from its ODS; redrawn
        only when the ODS changes."""
        unit = _requested_unit()
        season, path = _requested_season(app.config["ODS_DIR"])
        return _cached_svg(
            app.config["CACHE_DIR"], f"rides_{season}_{unit}",
            path.stat().st_mtime_ns,
            lambda: show_resume(summarize(ods_to_df(path)), unit),
        )

    @app.route("/weeks")
    def weeks():
        """Page showing the 52 weeks of a season in km or minutes,
        ?season=25-26&unit=minutes."""
        ods_dir = app.config["ODS_DIR"]
        unit = _requested_unit()
        other = "minutes" if unit == "km" else "km"
        season, _ = _requested_season(ods_dir)
        return render_template(
            "weeks.html", season=season,
            unit=unit, unit_label=UNIT_LABELS[unit],
            other=other, other_label=UNIT_LABELS[other],
            **_season_nav("weeks", season, ods_dir, unit=unit),
        )

    @app.route("/weeks.svg")
    def weeks_svg():
        """52 weeks of a season as SVG, colored by km or minutes; redrawn
        when the ODS changes or on a new day (today is marked)."""
        unit = _requested_unit()
        season, path = _requested_season(app.config["ODS_DIR"])
        today = datetime.date.today()

        def make_fig():
            weeks = weekly_totals(
                read_rides(load(str(path))), season_first_monday(path), unit
            )
            return plot_season_grid(
                weeks, unit, today, title=f"Saison {season}",
            )

        return _cached_svg(
            app.config["CACHE_DIR"], f"weeks_{season}_{unit}",
            f"{path.stat().st_mtime_ns}_{today.isoformat()}", make_fig,
        )

    @app.route("/")
    def home():
        """Home page: the cyclist picture, then the intervals.icu
        activities (activities.json) summed in the browser by the sports
        and the period chosen, with arrows back to the first activity.
        activities is None before the first download."""
        today = app.config.get("TODAY") or datetime.date.today()
        rows = load_activities(Path(app.config["INTERVALS_DIR"]) / "activities.json")
        first = None
        if rows is not None:
            rows = [r for r in rows if r["date"] <= today.isoformat()]
            if rows:
                first = datetime.date.fromisoformat(rows[0]["date"])
        return render_template(
            "home.html",
            activities=rows,
            periods=periods(today, first),
            period_names=PERIODS,
            sports=SPORT_LABELS,
        )

    return app
