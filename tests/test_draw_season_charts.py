import shutil
from pathlib import Path

from draw_season_charts import draw_season_charts
from velo_tools.journal import current_season_file
from web import create_app

FIXTURE = (
    Path(__file__).parent / "fixtures" / "intervals" / "journal_26-27.ods"
)


def app_for(tmp_path):
    app = create_app()
    app.config["ODS_DIR"] = tmp_path
    app.config["CACHE_DIR"] = tmp_path / "cache"
    return app


def test_the_four_current_season_charts_are_cached(tmp_path):
    shutil.copy(FIXTURE, current_season_file(tmp_path))
    assert draw_season_charts(app_for(tmp_path)) == []
    season = current_season_file(tmp_path).stem.removeprefix("ProgrammeCyclo_")
    for page in ("rides", "weeks"):
        for unit in ("km", "minutes"):
            cached = list((tmp_path / "cache").glob(f"{page}_{season}_{unit}_*.svg"))
            assert len(cached) == 1, (page, unit)


def test_without_ods_the_charts_are_reported(tmp_path):
    assert draw_season_charts(app_for(tmp_path)) == [
        "/rides.svg?unit=km",
        "/rides.svg?unit=minutes",
        "/weeks.svg?unit=km",
        "/weeks.svg?unit=minutes",
    ]
