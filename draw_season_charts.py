"""Draw the current season's /rides.svg and /weeks.svg, in km and in
minutes, into the site's SVG cache, so that visitors never wait for them.

Run by deploy/update.sh once the ODS is updated. The charts are asked to
the app in this process (Flask test client), not over HTTP: the update
button runs update.sh inside the site's only gunicorn worker.

    python draw_season_charts.py [ODS_DIR]
"""

import sys

from velo_tools.season import UNITS
from web import create_app

PAGES = ("rides", "weeks")


def draw_season_charts(app):
    """Ask the app for each chart of the current season; return the URLs
    that failed."""
    client = app.test_client()
    failed = []
    for page in PAGES:
        for unit in UNITS:
            url = f"/{page}.svg?unit={unit}"
            if client.get(url).status_code != 200:
                failed.append(url)
    return failed


def main(argv):
    app = create_app()
    if len(argv) > 1:
        app.config["ODS_DIR"] = argv[1]
    failed = draw_season_charts(app)
    for url in failed:
        print(f"Chart not drawn: {url}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
