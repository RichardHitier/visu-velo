import datetime
import io
import os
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

OPENRUNNER_DIR = Path(__file__).resolve().parent.parent / "data" / "openrunner"
ODS_DIR = os.environ.get(
    "VISU_VELO_ODS_DIR", "/home/richard/03COMMON/0000velo"
)
CACHE_DIR = os.environ.get("VISU_VELO_CACHE_DIR", "/tmp/visu-velo-cache")


@lru_cache
def cached_routes(data_dir):
    """Route summaries of data_dir, read once per process."""
    return load_routes(data_dir)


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


def create_app():
    app = Flask(__name__)
    app.config.setdefault("OPENRUNNER_DIR", OPENRUNNER_DIR)
    app.config.setdefault("ODS_DIR", ODS_DIR)
    app.config.setdefault("CACHE_DIR", CACHE_DIR)

    @app.route("/routes")
    def routes():
        return render_template("routes.html")

    @app.route("/api/routes")
    def api_routes():
        return jsonify(cached_routes(str(app.config["OPENRUNNER_DIR"])))

    @app.route("/rides")
    def rides():
        """Page showing a season ride by ride (3 panels) in km or hours,
        ?season=25-26&unit=hours."""
        ods_dir = app.config["ODS_DIR"]
        unit = _requested_unit()
        other = "hours" if unit == "km" else "km"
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
        """Page showing the 52 weeks of a season in km or hours,
        ?season=25-26&unit=hours."""
        ods_dir = app.config["ODS_DIR"]
        unit = _requested_unit()
        other = "hours" if unit == "km" else "km"
        season, _ = _requested_season(ods_dir)
        return render_template(
            "weeks.html", season=season,
            unit=unit, unit_label=UNIT_LABELS[unit],
            other=other, other_label=UNIT_LABELS[other],
            **_season_nav("weeks", season, ods_dir, unit=unit),
        )

    @app.route("/weeks.svg")
    def weeks_svg():
        """52 weeks of a season as SVG, colored by km or hours; redrawn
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
        time = datetime.datetime.now()
        return f"Hello user at {time}"

    return app
