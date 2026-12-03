import datetime
import io
import os
from functools import lru_cache
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # server side: no display, figures are only saved

import matplotlib.pyplot as plt  # noqa: E402
from flask import Flask, Response, abort, jsonify, render_template  # noqa: E402

from velo_tools.graphers import show_resume  # noqa: E402
from velo_tools.journal import current_season_file  # noqa: E402
from velo_tools.openrunner import load_routes  # noqa: E402
from velo_tools.readers import ods_to_df, summarize  # noqa: E402

OPENRUNNER_DIR = Path(__file__).resolve().parent.parent / "data" / "openrunner"
ODS_DIR = os.environ.get(
    "VISU_VELO_ODS_DIR", "/home/richard/03COMMON/0000velo"
)


@lru_cache
def cached_routes(data_dir):
    """Route summaries of data_dir, read once per process."""
    return load_routes(data_dir)


def create_app():
    app = Flask(__name__)
    app.config.setdefault("OPENRUNNER_DIR", OPENRUNNER_DIR)
    app.config.setdefault("ODS_DIR", ODS_DIR)

    @app.route("/parcours")
    def parcours():
        return render_template("parcours.html")

    @app.route("/api/routes")
    def api_routes():
        return jsonify(cached_routes(str(app.config["OPENRUNNER_DIR"])))

    @app.route("/saison")
    def saison():
        """Page showing the current season summary, scaled to the window."""
        path = current_season_file(app.config["ODS_DIR"])
        season = path.stem.removeprefix("ProgrammeCyclo_")
        return render_template("saison.html", season=season)

    @app.route("/saison.svg")
    def saison_svg():
        """Current season summary (3 panels) as SVG, read from its ODS."""
        path = current_season_file(app.config["ODS_DIR"])
        if not path.exists():
            abort(404, f"No season file {path.name}")
        fig = show_resume(summarize(ods_to_df(path)))
        svg = io.StringIO()
        fig.savefig(svg, format="svg")
        plt.close(fig)
        return Response(svg.getvalue(), mimetype="image/svg+xml")

    @app.route("/")
    def home():
        time = datetime.datetime.now()
        return f"Hello user at {time}"

    return app
