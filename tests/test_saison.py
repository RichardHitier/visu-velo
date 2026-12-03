import shutil
from datetime import date
from pathlib import Path

import pytest

from velo_tools.journal import current_season_file
from web import create_app

FIXTURE = (
    Path(__file__).parent / "fixtures" / "intervals" / "journal_26-27.ods"
)


@pytest.mark.parametrize(
    "today, expected",
    [
        (date(2026, 11, 1), "ProgrammeCyclo_26-27.ods"),
        (date(2026, 12, 3), "ProgrammeCyclo_26-27.ods"),
        (date(2027, 10, 31), "ProgrammeCyclo_26-27.ods"),
        (date(2099, 11, 15), "ProgrammeCyclo_99-00.ods"),
    ],
)
def test_current_season_file(today, expected):
    path = current_season_file("/data", today)
    assert path == Path("/data") / expected


def client_for(ods_dir):
    app = create_app()
    app.config["ODS_DIR"] = ods_dir
    return app.test_client()


def test_saison_page_shows_the_svg_full_width(tmp_path):
    response = client_for(tmp_path).get("/saison")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert 'src="/saison.svg"' in page
    season = current_season_file(tmp_path).stem.split("_")[1]
    assert f"Saison {season}" in page


def test_saison_svg_returns_the_season_summary(tmp_path):
    shutil.copy(FIXTURE, current_season_file(tmp_path))
    response = client_for(tmp_path).get("/saison.svg")
    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
    assert b"<svg" in response.data


def test_saison_svg_is_404_without_season_file(tmp_path):
    response = client_for(tmp_path).get("/saison.svg")
    assert response.status_code == 404
