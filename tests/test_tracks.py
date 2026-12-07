import json

import pytest

from download_intervals_tracks import rides_to_fetch
from velo_tools import intervals
from velo_tools.tracks import (
    encode_polyline,
    load_tracks,
    ride_to_route,
    save_track,
    simplify,
)
from web import create_app

RIDE = {
    "id": "i1001",
    "name": "20261204Gruissan",
    "type": "Ride",
    "source": "UPLOAD",
    "start_date_local": "2026-12-04T09:12:00",
    "distance": 61234.0,
    "total_elevation_gain": 412.4,
}


def test_encode_polyline_matches_google_example():
    points = [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]
    assert encode_polyline(points) == "_p~iF~ps|U_ulLnnqC_mqNvxq`@"


def test_simplify_drops_points_on_a_straight_line():
    line = [(43.0 + i * 1e-3, 2.0) for i in range(11)]
    assert simplify(line) == [line[0], line[-1]]


def test_simplify_keeps_a_corner():
    corner = [(43.0, 2.0), (43.0, 2.01), (43.01, 2.01)]
    assert simplify(corner) == corner


def test_fetch_track_pairs_lat_lon_and_drops_missing(monkeypatch):
    calls = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [
                {
                    "type": "latlng",
                    "data": [None, 43.19, 43.2],
                    "data2": [None, 3.0, 3.01],
                }
            ]

    def fake_get(url, auth, params, timeout):
        calls.update(url=url, auth=auth, params=params)
        return FakeResponse()

    monkeypatch.setattr(intervals.requests, "get", fake_get)
    assert intervals.fetch_track("i1001", "secret") == [(43.19, 3.0), (43.2, 3.01)]
    assert calls == {
        "url": "https://intervals.icu/api/v1/activity/i1001/streams.json",
        "auth": ("API_KEY", "secret"),
        "params": {"types": "latlng"},
    }


def test_fetch_track_is_empty_without_gps(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return []

    monkeypatch.setattr(intervals.requests, "get", lambda *a, **k: FakeResponse())
    assert intervals.fetch_track("i1001", "secret") == []


def test_ride_to_route_has_the_openrunner_shape():
    route = ride_to_route(RIDE, [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)])
    assert route == {
        "id": "i1001",
        "source": "intervals",
        "name": "Gruissan",
        "activity": "Ride",
        "distance_km": 61.2,
        "dplus": 412,
        "date": "2026-12-04",
        "polyline": "_p~iF~ps|U_ulLnnqC_mqNvxq`@",
        "start": None,
        "loop_type": None,
        "passes": [],
    }


def test_load_tracks_skips_rides_without_gps_and_sorts(tmp_path):
    older = {**RIDE, "id": "i1", "start_date_local": "2026-11-15T10:00:00"}
    newer = {**RIDE, "id": "i2"}
    trainer = {**RIDE, "id": "i3", "type": "VirtualRide"}
    save_track(tmp_path, ride_to_route(older, [(43.0, 2.0), (43.1, 2.1)]))
    save_track(tmp_path, ride_to_route(newer, [(43.0, 2.0), (43.1, 2.1)]))
    save_track(tmp_path, ride_to_route(trainer, []))
    assert [r["id"] for r in load_tracks(tmp_path)] == ["i2", "i1"]
    assert not list(tmp_path.glob("*.tmp"))


def test_rides_to_fetch_skips_known_runs_and_strava(tmp_path):
    save_track(tmp_path, ride_to_route({**RIDE, "id": "i1"}, []))
    activities = [
        {**RIDE, "id": "i1"},
        {**RIDE, "id": "i3", "start_date_local": "2026-12-05T08:00:00"},
        {**RIDE, "id": "i2", "start_date_local": "2026-12-01T08:00:00"},
        {**RIDE, "id": "i4", "type": "Run"},
        {**RIDE, "id": "i5", "source": "STRAVA"},
    ]
    assert [a["id"] for a in rides_to_fetch(activities, tmp_path)] == ["i2", "i3"]


@pytest.fixture
def client(tmp_path):
    save_track(tmp_path, ride_to_route(RIDE, [(43.0, 2.0), (43.1, 2.1)]))
    app = create_app()
    app.config["INTERVALS_DIR"] = tmp_path
    return app.test_client()


def test_api_routes_intervals(client, tmp_path):
    routes = client.get("/api/routes?source=intervals").get_json()
    assert [r["name"] for r in routes] == ["Gruissan"]

    # A ride downloaded later shows without restarting the site
    later = {**RIDE, "id": "i2000", "name": "Pomas", "start_date_local": "2026-12-06"}
    (tmp_path / "i2000.json").write_text(
        json.dumps(ride_to_route(later, [(43.0, 2.0), (43.1, 2.1)]))
    )
    routes = client.get("/api/routes?source=intervals").get_json()
    assert [r["name"] for r in routes] == ["Pomas", "Gruissan"]


def test_api_routes_intervals_without_folder(tmp_path):
    app = create_app()
    app.config["INTERVALS_DIR"] = tmp_path / "missing"
    assert app.test_client().get("/api/routes?source=intervals").get_json() == []


def test_routes_page_switch(client):
    page = client.get("/routes?source=intervals").get_data(as_text=True)
    assert "<h1>Sorties intervals.icu</h1>" in page
    assert 'data-source="intervals"' in page
    assert 'href="/routes?source=openrunner"' in page
    assert 'href="/routes?source=intervals"\n               class="current"' in page


def test_unknown_source_is_refused(client):
    assert client.get("/routes?source=strava").status_code == 400
    assert client.get("/api/routes?source=strava").status_code == 400
