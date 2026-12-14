from datetime import date

import pytest

from velo_tools.activities import (
    activity_row,
    activity_rows,
    load_activities,
    period_starts,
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


def test_period_starts():
    periods = period_starts(date(2026, 12, 13))  # a Sunday
    assert periods == {
        "semaine": {
            "start": "2026-12-07",
            "end": "2026-12-13",
            "caption": "du lundi 7 au dimanche 13 décembre",
        },
        "mois": {
            "start": "2026-12-01",
            "end": "2026-12-31",
            "caption": "décembre 2026",
        },
        "saison": {
            "start": "2026-11-01",
            "end": "2026-12-13",
            "caption": "saison 26-27, depuis le 1er novembre",
        },
    }


def test_week_over_two_months():
    week = period_starts(date(2026, 12, 2))["semaine"]
    assert week == {
        "start": "2026-11-30",
        "end": "2026-12-06",
        "caption": "du lundi 30 novembre au dimanche 6 décembre",
    }


def test_month_end_in_february():
    assert period_starts(date(2028, 2, 10))["mois"]["end"] == "2028-02-29"
