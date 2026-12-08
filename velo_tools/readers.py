import pandas as pd
import datetime


def fit_to_df(_fit_path):
    _columns = ['Date',
                'activ_min',
                'calories',
                'distance',
                'cardio_pt',
                'cardio_min',
                'lat_low',
                'lon_low',
                'lat_high',
                'lon_high',
                'speed_mean',
                'speed_max',
                'speed_min',
                'steps',
                'weight_mean',
                'weight_max',
                'weight_min',
                'bike_duration',
                'idle_duration',
                'walking_duration',
                'running_duration',
                'fast_walking_duration']

    _fit_df = pd.read_csv(_fit_path, header=0, names=_columns, index_col='Date', parse_dates=True)

    return _fit_df


def ods_to_df(file_path):
    my_df = pd.read_excel(file_path, sheet_name="Journal", header=4, index_col=3)
    pd.set_option('expand_frame_repr', False)
    pd.set_option('display.max_rows', None)

    my_df = my_df[['type', 'km', 'temps', 'elev', 'zone', 'moy']]
    # keep every ride with km, even without type or zone
    my_df = my_df.dropna(subset=['km'])
    my_df.index = pd.to_datetime(my_df.index)

    first = my_df.index[0]
    start_year = first.year if first.month >= 11 else first.year - 1
    start_date = datetime.datetime(start_year, 11, 1)
    stop_date = datetime.datetime(start_year + 1, 10, 31)

    one_week_before = start_date - datetime.timedelta(weeks=1)
    one_week_after = stop_date + datetime.timedelta(weeks=1)

    alldays_idx = pd.date_range(start=one_week_before, end=one_week_after, freq='D')
    df_reindexed = my_df.reindex(alldays_idx)

    return df_reindexed


def summarize(my_df):
    """
    From a dataframe with dates, kilometers and ride times (temps),
    insert the ride time in minutes (minutes) and, on Mondays, the km and
    minutes sums of the week (week_sum, week_minutes)
    """

    my_df["minutes"] = my_df["temps"].map(_time_to_minutes)

    # Insert two new columns: week and month (with year)
    my_df["week"] = pd.to_datetime(my_df.index).strftime('%G-%V')
    # my_df["month"] =  pd.to_datetime(my_df.index).strftime('%Y-%m')

    week_sum = my_df.groupby('week').agg({"km": "sum", "minutes": "sum"})

    week_sum.set_index(pd.to_datetime(week_sum.index + '-1', format="%G-%V-%u"), inplace=True)
    week_sum['mondays'] = week_sum.index.strftime("%a %d/%m")

    my_df["date_as_str"] = my_df.index.strftime("%Y-%m-%d-%a")

    my_df["week_sum"] = week_sum["km"]
    my_df["week_minutes"] = week_sum["minutes"]
    return my_df


def _time_to_minutes(value):
    """datetime.time(1, 18) -> 78; anything else (no ride) -> NaN."""
    if not isinstance(value, datetime.time):
        return float("nan")
    return value.hour * 60 + value.minute + value.second / 60


if __name__ == "__main__":
    import sys
    import os

    fit_path = sys.argv[1]
    if not os.path.isfile(fit_path):
        print(f"No such file {fit_path}")
    fit_df = fit_to_df(fit_path)
    print(fit_df.columns)
