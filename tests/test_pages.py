import os
import shutil
from datetime import date
from pathlib import Path

import pytest

from velo_tools.journal import current_season_file, season_file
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


def client_for(ods_dir, *seasons, current=True):
    """Test client reading ods_dir, filled with the fixture as each of
    seasons, plus the current season unless current is False."""
    if current:
        shutil.copy(FIXTURE, current_season_file(ods_dir))
    for season in seasons:
        shutil.copy(FIXTURE, season_file(ods_dir, season))
    app = create_app()
    app.config["ODS_DIR"] = ods_dir
    app.config["CACHE_DIR"] = Path(ods_dir) / "cache"
    return app.test_client()


def current(ods_dir):
    return current_season_file(ods_dir).stem.split("_")[1]


def text(response):
    assert response.status_code == 200
    return response.get_data(as_text=True)


# /rides


def test_rides_page_shows_the_current_season_svg(tmp_path):
    page = text(client_for(tmp_path).get("/rides"))
    season = current(tmp_path)
    assert f'src="/rides.svg?season={season}&amp;unit=km"' in page
    assert f"Saison {season}" in page


def test_rides_page_shows_the_requested_season(tmp_path):
    page = text(client_for(tmp_path, "24-25").get("/rides?season=24-25"))
    assert 'src="/rides.svg?season=24-25&amp;unit=km"' in page
    assert "Saison 24-25" in page


@pytest.mark.parametrize(
    "url",
    ["/rides.svg", "/rides.svg?season=24-25", "/rides.svg?unit=minutes"],
)
def test_rides_svg_returns_the_season_summary(tmp_path, url):
    response = client_for(tmp_path, "24-25").get(url)
    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
    assert b"<svg" in response.data


@pytest.mark.parametrize("unit, other", [("km", "minutes"), ("minutes", "km")])
def test_rides_page_links_to_the_other_unit_same_season(
    tmp_path, unit, other
):
    client = client_for(tmp_path, "24-25")
    page = text(client.get(f"/rides?season=24-25&unit={unit}"))
    assert f'src="/rides.svg?season=24-25&amp;unit={unit}"' in page
    assert f'href="/rides?season=24-25&amp;unit={other}"' in page


def test_rides_nav_keeps_the_unit(tmp_path):
    client = client_for(tmp_path, "23-24", "24-25", current=False)
    page = text(client.get("/rides?season=24-25&unit=minutes"))
    assert 'href="/rides?season=23-24&amp;unit=minutes">◀ 23-24<' in page


# season choice and navigation, on both pages


@pytest.mark.parametrize(
    "url", ["/rides", "/rides.svg", "/weeks", "/weeks.svg"]
)
def test_pages_are_404_without_season_file(tmp_path, url):
    client = client_for(tmp_path, current=False)
    assert client.get(url).status_code == 404
    assert client.get(f"{url}?season=20-21").status_code == 404


@pytest.mark.parametrize(
    "url", ["/rides", "/rides.svg", "/weeks", "/weeks.svg"]
)
@pytest.mark.parametrize("season", ["2025", "25-27", "../x"])
def test_pages_reject_a_malformed_season(tmp_path, url, season):
    response = client_for(tmp_path).get(f"{url}?season={season}")
    assert response.status_code == 400


def test_rides_nav_links_to_existing_adjacent_seasons(tmp_path):
    client = client_for(tmp_path, "23-24", "24-25", "25-26", current=False)
    page = text(client.get("/rides?season=24-25"))
    assert 'href="/rides?season=23-24&amp;unit=km">◀ 23-24<' in page
    assert 'href="/rides?season=25-26&amp;unit=km">25-26 ▶<' in page


def test_rides_nav_hides_a_season_without_ods(tmp_path):
    client = client_for(tmp_path, "23-24", "24-25", current=False)
    page = text(client.get("/rides?season=23-24"))
    assert "◀" not in page
    assert 'href="/rides?season=24-25&amp;unit=km">24-25 ▶<' in page


# /weeks


def test_weeks_defaults_to_the_current_season_in_km(tmp_path):
    page = text(client_for(tmp_path).get("/weeks"))
    season = current(tmp_path)
    assert f'src="/weeks.svg?season={season}&amp;unit=km"' in page


@pytest.mark.parametrize("unit, other", [("km", "minutes"), ("minutes", "km")])
def test_weeks_page_links_to_the_other_unit_same_season(
    tmp_path, unit, other
):
    client = client_for(tmp_path, "24-25")
    page = text(client.get(f"/weeks?season=24-25&unit={unit}"))
    assert f'src="/weeks.svg?season=24-25&amp;unit={unit}"' in page
    assert f'href="/weeks?season=24-25&amp;unit={other}"' in page


def test_weeks_nav_keeps_the_unit(tmp_path):
    client = client_for(tmp_path, "23-24", "24-25", "25-26", current=False)
    page = text(client.get("/weeks?season=24-25&unit=minutes"))
    assert 'href="/weeks?season=23-24&amp;unit=minutes">◀ 23-24<' in page
    assert 'href="/weeks?season=25-26&amp;unit=minutes">25-26 ▶<' in page


@pytest.mark.parametrize("unit", ["km", "minutes"])
def test_weeks_svg_returns_the_season_grid(tmp_path, unit):
    client = client_for(tmp_path, "24-25")
    response = client.get(f"/weeks.svg?season=24-25&unit={unit}")
    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
    assert b"Saison 24-25" in response.data


@pytest.mark.parametrize(
    "url", ["/rides", "/rides.svg", "/weeks", "/weeks.svg"]
)
def test_pages_reject_an_unknown_unit(tmp_path, url):
    response = client_for(tmp_path).get(f"{url}?unit=miles")
    assert response.status_code == 400


# menu


@pytest.mark.parametrize(
    "url, label",
    [("/rides", "Sorties"), ("/weeks", "Semaines"), ("/routes", "Parcours")],
)
def test_every_page_has_the_menu_with_its_link_current(tmp_path, url, label):
    page = text(client_for(tmp_path).get(url))
    for href in ("/rides", "/weeks", "/routes"):
        assert f'<a href="{href}"' in page
    assert f'aria-current="page">{label}</a>' in page
    assert page.count('aria-current="page"') == 1


# SVG cache

SVG_URLS = ["/rides.svg", "/weeks.svg"]


def _no_drawing(*args, **kwargs):
    raise AssertionError("figure drawn instead of read from cache")


@pytest.mark.parametrize("url", SVG_URLS)
def test_svg_is_drawn_once_then_read_from_cache(tmp_path, monkeypatch, url):
    client = client_for(tmp_path)
    first = client.get(url).data
    monkeypatch.setattr("web.show_resume", _no_drawing)
    monkeypatch.setattr("web.plot_season_grid", _no_drawing)
    second = client.get(url)
    assert second.status_code == 200
    assert second.data == first


@pytest.mark.parametrize("url", SVG_URLS)
def test_svg_is_redrawn_when_the_ods_changes(tmp_path, url):
    client = client_for(tmp_path)
    client.get(url)
    cache = tmp_path / "cache"
    before = {f.name for f in cache.glob("*.svg")}
    ods = current_season_file(tmp_path)
    mtime = ods.stat().st_mtime_ns + 10**9
    os.utime(ods, ns=(mtime, mtime))
    assert client.get(url).status_code == 200
    after = {f.name for f in cache.glob("*.svg")}
    assert len(before) == len(after) == 1
    assert before != after
    assert str(mtime) in after.pop()
