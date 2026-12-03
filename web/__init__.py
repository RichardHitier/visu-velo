import datetime
from functools import lru_cache
from pathlib import Path

from flask import Flask, jsonify, render_template

from velo_tools.openrunner import load_routes

OPENRUNNER_DIR = Path(__file__).resolve().parent.parent / "data" / "openrunner"


@lru_cache
def cached_routes(data_dir):
    """Route summaries of data_dir, read once per process."""
    return load_routes(data_dir)


def create_app():
    app = Flask(__name__)
    app.config.setdefault("OPENRUNNER_DIR", OPENRUNNER_DIR)

    @app.route("/parcours")
    def parcours():
        return render_template("parcours.html")

    @app.route("/api/routes")
    def api_routes():
        return jsonify(cached_routes(str(app.config["OPENRUNNER_DIR"])))

    @app.route("/")
    def home():
        time = datetime.datetime.now()
        return f"Hello user at {time}"

    return app
