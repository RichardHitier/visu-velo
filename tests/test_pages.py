import os
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

from velo_tools.activities import save_activities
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
    app.config["INTERVALS_DIR"] = Path(ods_dir) / "intervals"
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


# update button


def update_client(ods_dir, script):
    """Test client whose update command is a bash script with this body."""
    command = Path(ods_dir) / "fake_update.sh"
    command.write_text(f"#!/usr/bin/env bash\n{script}\n")
    command.chmod(0o755)
    shutil.copy(FIXTURE, current_season_file(ods_dir))
    app = create_app()
    app.config["ODS_DIR"] = ods_dir
    app.config["CACHE_DIR"] = Path(ods_dir) / "cache"
    app.config["UPDATE_COMMAND"] = [str(command)]
    return app.test_client()


@pytest.mark.parametrize("url", ["/rides", "/weeks", "/routes"])
def test_every_page_has_the_update_button_back_to_itself(tmp_path, url):
    page = text(client_for(tmp_path).get(f"{url}?unit=km"))
    assert '<form class="update" method="post" action="/update"' in page
    assert f'name="next" value="{url}?unit=km"' in page
    # Text on a computer, icon only on a phone (menu.css)
    assert '<span class="icon" aria-hidden="true">↻</span>' in page
    assert '<span class="label">Update from intervals.icu</span></button>' in page


def test_update_runs_the_command_with_this_python_and_ods_dir(tmp_path):
    client = update_client(
        tmp_path, 'echo "python=$PYTHON"; echo "ods=$VISU_VELO_ODS_DIR"'
    )
    page = text(client.post("/update", data={"next": "/weeks?unit=km"}))
    assert "Mise à jour terminée." in page
    assert f"python={sys.executable}" in page
    assert f"ods={tmp_path}" in page
    assert '<a href="/weeks?unit=km">Retour</a>' in page
    assert 'name="next" value="/weeks?unit=km"' in page  # menu on this page


def test_update_shows_a_failure_and_its_output(tmp_path):
    client = update_client(
        tmp_path, 'echo "No new ride." ; echo oops >&2 ; exit 1'
    )
    page = text(client.post("/update", data={"next": "/rides"}))
    assert "La mise à jour a échoué." in page
    assert "No new ride." in page
    assert "oops" in page


def test_update_stops_a_command_that_takes_too_long(tmp_path):
    from web import run_update

    command = tmp_path / "slow.sh"
    command.write_text("#!/usr/bin/env bash\necho started\nsleep 5\n")
    command.chmod(0o755)
    status, output = run_update([str(command)], tmp_path, timeout=0.5)
    assert status == "failed"
    assert "Stopped after 0.5 s." in output


def test_update_says_when_another_update_is_running(tmp_path):
    client = update_client(tmp_path, '[[ -n $VISU_VELO_UPDATE_NOWAIT ]] && exit 75')
    page = text(client.post("/update"))
    assert "Une mise à jour est déjà en cours" in page
    assert "a échoué" not in page


@pytest.mark.parametrize(
    "next_url", ["//evil.example", "http://evil.example/", "/\\evil", "weeks"]
)
def test_update_links_back_only_to_this_site(tmp_path, next_url):
    client = update_client(tmp_path, "true")
    page = text(client.post("/update", data={"next": next_url}))
    assert '<a href="/">Retour</a>' in page


def test_update_is_post_only(tmp_path):
    assert client_for(tmp_path).get("/update").status_code == 405


# footer


@pytest.mark.parametrize("url", ["/rides", "/weeks", "/routes"])
def test_every_page_shows_the_version_in_its_footer(tmp_path, url):
    page = text(client_for(tmp_path).get(url))
    version = (Path(__file__).parent.parent / "VERSION").read_text().strip()
    assert f'<footer class="version">visu-velo {version}</footer>' in page


def test_update_page_shows_the_version(tmp_path):
    page = text(update_client(tmp_path, "true").post("/update"))
    assert '<footer class="version">visu-velo ' in page


# home


def home_client(tmp_path, rows, today=date(2026, 12, 13)):
    client = client_for(tmp_path)
    save_activities(tmp_path / "intervals" / "activities.json", rows)
    client.application.config["TODAY"] = today
    return client


def row(day, sport="velo"):
    return {"id": f"i{day}", "date": day, "sport": sport, "name": "x",
            "seconds": 3600, "km": 20.0, "load": 50, "fatigue": None,
            "fitness": None}  # fmt: skip


def test_home_shows_the_picture_choices_and_the_activities(tmp_path):
    rows = [
        row("2025-10-31"),  # previous season: kept, for the arrows
        row("2026-11-08"),
        row("2026-12-08", "nage"),
        row("2026-12-14"),  # after today: left out
    ]
    page = text(home_client(tmp_path, rows).get("/"))
    assert 'src="/static/cyclist.jpg"' in page
    assert 'srcset="/static/cyclist-mobile.webp"' in page
    for sport in ("velo", "nage", "rando"):
        assert f'data-sport="{sport}"' in page
    for period in ("semaine", "mois", "saison"):
        assert f'data-period="{period}"' in page
    assert '"date": "2025-10-31"' in page
    assert '"date": "2026-11-08"' in page
    assert '"date": "2026-12-08"' in page
    assert "2026-12-14" not in page
    # Periods from the first activity's: seasons 24-25 to 26-27
    assert '"label": "saison 24-25"' in page
    assert '"start": "2026-12-07"' in page  # this week's Monday
    assert '"end": "2027-10-31"' in page  # this season's end
    assert 'id="previous"' in page and 'id="next"' in page
    assert 'src="/static/home.js"' in page


def test_home_before_the_first_download_says_so(tmp_path):
    page = text(client_for(tmp_path).get("/"))
    assert "Pas encore d'activités : touche ↻" in page
    assert "data-sport" not in page


@pytest.mark.parametrize("url", ["/", "/rides", "/weeks", "/routes"])
def test_every_page_has_the_home_icon(tmp_path, url):
    page = text(client_for(tmp_path).get(url))
    assert '<a class="home" href="/" aria-label="Accueil"' in page
    assert page.count('aria-current="page"') == 1
