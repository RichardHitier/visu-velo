from datetime import date

import pytest

from velo_tools.activities import (
    activity_row,
    activity_rows,
    load_activities,
    merge_activities,
    periods,
    save_activities,
    season_start,
)

SWIM = {
    "id": "i77",
    "type": "Swim",
    "name": "20261208_Limoux_1500m",
    "start_date_local": "2026-12-08T18:30:00",
    "moving_time": 3000,
    "distance": 1500.0,
    "icu_training_load": 60,
    "icu_atl": 23.44,
    "icu_ctl": 12.06,
}


def test_activity_row_keeps_time_distance_load_fatigue_fitness():
    assert activity_row(SWIM) == {
        "id": "i77",
        "date": "2026-12-08",
        "sport": "nage",
        "name": "20261208_Limoux_1500m",
        "seconds": 3000,
        "km": 1.5,
        "load": 60,
        "fatigue": 23.4,
        "fitness": 12.1,
    }


@pytest.mark.parametrize(
    "kind, sport",
    [("Ride", "velo"), ("VirtualRide", "velo"), ("GravelRide", "velo"),
     ("OpenWaterSwim", "nage"), ("Walk", "rando"), ("Hike", "rando")],
)  # fmt: skip
def test_activity_row_sport(kind, sport):
    assert activity_row({**SWIM, "type": kind})["sport"] == sport


def test_activity_row_leaves_other_sports_out():
    assert activity_row({**SWIM, "type": "WeightTraining"}) is None


def test_activity_row_without_load_or_distance():
    row = activity_row(
        {"id": 1, "type": "Walk", "start_date_local": "2026-12-12T10:00:00"}
    )
    assert row["km"] == 0
    assert row["seconds"] == 0
    assert row["load"] is None
    assert row["fatigue"] is None


def test_activity_rows_sorted_oldest_first():
    later = {**SWIM, "id": "i78", "start_date_local": "2026-12-12T10:00:00"}
    run = {**SWIM, "id": "i79", "type": "Run"}
    assert [r["id"] for r in activity_rows([later, run, SWIM])] == ["i77", "i78"]


def test_save_then_load(tmp_path):
    path = tmp_path / "intervals" / "activities.json"
    assert load_activities(path) is None
    save_activities(path, [activity_row(SWIM)])
    assert load_activities(path) == [activity_row(SWIM)]
    assert not list(path.parent.glob("*.tmp"))


@pytest.mark.parametrize(
    "today, start",
    [(date(2026, 12, 13), date(2026, 11, 1)), (date(2026, 11, 1), date(2026, 11, 1)),
     (date(2027, 10, 31), date(2026, 11, 1))],
)  # fmt: skip
def test_season_start(today, start):
    assert season_start(today) == start


def test_periods_of_today_only():
    assert periods(date(2026, 12, 13)) == {  # a Sunday
        "semaine": [
            {"start": "2026-12-07", "end": "2026-12-13",
             "label": "du 7 au 13 décembre 2026"},
        ],
        "mois": [
            {"start": "2026-12-01", "end": "2026-12-31", "label": "décembre 2026"},
        ],
        "saison": [
            {"start": "2026-11-01", "end": "2027-10-31", "label": "saison 26-27"},
        ],
    }  # fmt: skip


def test_periods_from_the_first_activity():
    every = periods(date(2026, 12, 2), first=date(2025, 10, 30))
    assert [w["start"] for w in every["semaine"][:2]] == ["2025-10-27", "2025-11-03"]
    assert every["semaine"][-1]["start"] == "2026-11-30"
    assert len(every["mois"]) == 15  # Oct 2025 to Dec 2026
    assert [s["label"] for s in every["saison"]] == [
        "saison 24-25", "saison 25-26", "saison 26-27",
    ]  # fmt: skip


def test_week_over_two_months_and_two_years():
    assert periods(date(2026, 12, 2))["semaine"][0]["label"] == (
        "du 30 novembre au 6 décembre 2026"
    )
    assert periods(date(2026, 12, 30))["semaine"][0]["label"] == (
        "du 28 décembre 2026 au 3 janvier 2027"
    )


def test_month_end_in_february():
    assert periods(date(2028, 2, 10))["mois"][0]["end"] == "2028-02-29"


def test_merge_keeps_the_history_before_the_download():
    kept = [{"date": "2025-12-01", "id": "old"}, {"date": "2026-11-05", "id": "stale"}]
    fresh = [{"date": "2026-11-05", "id": "new"}, {"date": "2026-11-02", "id": "n2"}]
    merged = merge_activities(kept, fresh, "2026-11-01")
    assert [r["id"] for r in merged] == ["old", "n2", "new"]


def test_merge_without_a_file_yet():
    assert merge_activities(None, [{"date": "2026-11-02"}], "2026-11-01") == [
        {"date": "2026-11-02"}
    ]
