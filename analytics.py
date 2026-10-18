"""
analytics.py
============
Core analytical engine for aviation operations analysis, KPI calculations,
route/airline performance benchmarking, and SQLite integration.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
import sqlite3
from typing import Dict, Any, Optional, List, Tuple
from pathlib import Path


def calculate_overall_kpis(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Calculate executive-level flight operational KPIs.

    Formulas and Denominators:
    --------------------------
    - Total Flights: N = len(df)
    - Completed Flights: Count of flights where cancelled == 0
    - Cancelled Flights: Count of flights where cancelled == 1
    - Cancellation Rate (%): (Cancelled Flights / Total Flights) * 100
    - Diverted Flights: Count of flights where diverted == 1
    - Diverted Rate (%): (Diverted Flights / Total Flights) * 100
    - Flights with Reported Arrival Delay: Completed flights with non-null arrival_delay_min
    - Average Arrival Delay (min): Sum of arrival_delay_min / Flights with Reported Arrival Delay
    - Average Departure Delay (min): Sum of departure_delay_min / Completed flights with non-null departure_delay_min
    - Median Arrival Delay (min): 50th percentile of arrival delays for completed flights
    - On-Time Arrival Rate (%) [FAA 15-min Standard]:
      Count(arrival_delay_min <= 15 and cancelled == 0) / Flights with Reported Arrival Delay * 100
    - Severe Delay Rate (%):
      Count(arrival_delay_min > 60 and cancelled == 0) / Flights with Reported Arrival Delay * 100
    """
    total_flights = len(df)
    if total_flights == 0:
        return {
            "total_flights": 0,
            "completed_flights": 0,
            "cancelled_flights": 0,
            "cancellation_rate_pct": 0.0,
            "diverted_flights": 0,
            "diverted_rate_pct": 0.0,
            "flights_with_arr_delay": 0,
            "avg_arrival_delay_min": 0.0,
            "avg_departure_delay_min": 0.0,
            "median_arrival_delay_min": 0.0,
            "ontime_rate_pct": 0.0,
            "severe_delay_rate_pct": 0.0,
        }

    cancelled_mask = df["cancelled"] == 1
    completed_mask = df["cancelled"] == 0

    cancelled_count = int(cancelled_mask.sum())
    completed_count = int(completed_mask.sum())
    cancellation_rate = (cancelled_count / total_flights) * 100.0

    diverted_count = int((df["diverted"] == 1).sum()) if "diverted" in df.columns else 0
    diverted_rate = (diverted_count / total_flights) * 100.0

    # Delays for completed flights ONLY
    completed_df = df[completed_mask]
    dep_delays = completed_df["departure_delay_min"].dropna()
    arr_delays = completed_df["arrival_delay_min"].dropna()

    avg_dep_delay = float(dep_delays.mean()) if len(dep_delays) > 0 else 0.0
    avg_arr_delay = float(arr_delays.mean()) if len(arr_delays) > 0 else 0.0
    med_arr_delay = float(arr_delays.median()) if len(arr_delays) > 0 else 0.0

    # FAA 15-minute standard
    n_arr_reported = len(arr_delays)
    if n_arr_reported > 0:
        ontime_count = int((arr_delays <= 15.0).sum())
        ontime_rate = (ontime_count / n_arr_reported) * 100.0
        severe_count = int((arr_delays > 60.0).sum())
        severe_rate = (severe_count / n_arr_reported) * 100.0
    else:
        ontime_rate = 0.0
        severe_rate = 0.0

    return {
        "total_flights": total_flights,
        "completed_flights": completed_count,
        "cancelled_flights": cancelled_count,
        "cancellation_rate_pct": round(cancellation_rate, 2),
        "diverted_flights": diverted_count,
        "diverted_rate_pct": round(diverted_rate, 2),
        "flights_with_arr_delay": n_arr_reported,
        "avg_arrival_delay_min": round(avg_arr_delay, 2),
        "avg_departure_delay_min": round(avg_dep_delay, 2),
        "median_arrival_delay_min": round(med_arr_delay, 2),
        "ontime_rate_pct": round(ontime_rate, 2),
        "severe_delay_rate_pct": round(severe_rate, 2),
    }


def calculate_airline_performance(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute operational performance metrics grouped by airline.
    """
    if df.empty:
        return pd.DataFrame()

    def agg_airline(g):
        total = len(g)
        cancelled = int((g["cancelled"] == 1).sum())
        completed = total - cancelled
        cancel_rate = (cancelled / total) * 100.0 if total > 0 else 0.0

        # Operated flights delay
        operated = g[g["cancelled"] == 0]
        arr_delays = operated["arrival_delay_min"].dropna()
        dep_delays = operated["departure_delay_min"].dropna()

        avg_dep = arr_delays.mean() if len(dep_delays) > 0 else np.nan
        avg_arr = arr_delays.mean() if len(arr_delays) > 0 else np.nan
        ontime_rate = ((arr_delays <= 15.0).mean() * 100.0) if len(arr_delays) > 0 else np.nan
        severe_rate = ((arr_delays > 60.0).mean() * 100.0) if len(arr_delays) > 0 else np.nan

        return pd.Series({
            "total_flights": total,
            "completed_flights": completed,
            "cancelled_flights": cancelled,
            "cancellation_rate_pct": round(cancel_rate, 2),
            "ontime_rate_pct": round(ontime_rate, 2) if not np.isnan(ontime_rate) else 0.0,
            "avg_departure_delay_min": round(avg_dep, 2) if not np.isnan(avg_dep) else 0.0,
            "avg_arrival_delay_min": round(avg_arr, 2) if not np.isnan(avg_arr) else 0.0,
            "severe_delay_rate_pct": round(severe_rate, 2) if not np.isnan(severe_rate) else 0.0,
        })

    perf = df.groupby("airline", as_index=False).apply(agg_airline, include_groups=False)
    perf.sort_values(by="ontime_rate_pct", ascending=False, inplace=True)
    perf.reset_index(drop=True, inplace=True)
    return perf


def calculate_route_performance(df: pd.DataFrame, min_flights: int = 15) -> pd.DataFrame:
    """
    Calculate route-level operational metrics (origin -> destination).
    Filters routes with fewer than min_flights to avoid small-sample bias.
    """
    if df.empty or "route" not in df.columns:
        return pd.DataFrame()

    def agg_route(g):
        total = len(g)
        cancelled = int((g["cancelled"] == 1).sum())
        cancel_rate = (cancelled / total) * 100.0 if total > 0 else 0.0

        operated = g[g["cancelled"] == 0]
        arr_delays = operated["arrival_delay_min"].dropna()
        avg_arr = arr_delays.mean() if len(arr_delays) > 0 else np.nan
        ontime_rate = ((arr_delays <= 15.0).mean() * 100.0) if len(arr_delays) > 0 else np.nan

        dist = g["distance_miles"].dropna().iloc[0] if "distance_miles" in g.columns and not g["distance_miles"].dropna().empty else np.nan

        return pd.Series({
            "origin": g["origin"].iloc[0],
            "destination": g["destination"].iloc[0],
            "total_flights": total,
            "cancelled_flights": cancelled,
            "cancellation_rate_pct": round(cancel_rate, 2),
            "ontime_rate_pct": round(ontime_rate, 2) if not np.isnan(ontime_rate) else 0.0,
            "avg_arrival_delay_min": round(avg_arr, 2) if not np.isnan(avg_arr) else 0.0,
            "distance_miles": round(dist, 0) if not np.isnan(dist) else np.nan,
        })

    routes = df.groupby("route", as_index=False).apply(agg_route, include_groups=False)
    if routes.empty:
        return routes

    routes = routes[routes["total_flights"] >= min_flights].copy()
    routes.sort_values(by="total_flights", ascending=False, inplace=True)
    routes.reset_index(drop=True, inplace=True)
    return routes


def calculate_airport_bottlenecks(df: pd.DataFrame, min_flights: int = 20) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Identify airport bottlenecks for:
    1. Origin airports (ranked by average departure delay)
    2. Destination airports (ranked by average arrival delay)
    """
    if df.empty:
        return pd.DataFrame(), pd.DataFrame()

    # Origin airport departure bottlenecks
    orig_summary = df[df["cancelled"] == 0].groupby("origin", as_index=False).agg(
        total_departures=("flight_date", "count"),
        avg_departure_delay_min=("departure_delay_min", "mean"),
        delayed_dep_pct=("departure_delay_min", lambda x: ((x > 15.0).mean() * 100.0))
    )
    orig_summary = orig_summary[orig_summary["total_departures"] >= min_flights].copy()
    orig_summary["avg_departure_delay_min"] = orig_summary["avg_departure_delay_min"].round(2)
    orig_summary["delayed_dep_pct"] = orig_summary["delayed_dep_pct"].round(2)
    orig_summary.sort_values(by="avg_departure_delay_min", ascending=False, inplace=True)
    orig_summary.reset_index(drop=True, inplace=True)

    # Destination airport arrival bottlenecks
    dest_summary = df[df["cancelled"] == 0].groupby("destination", as_index=False).agg(
        total_arrivals=("flight_date", "count"),
        avg_arrival_delay_min=("arrival_delay_min", "mean"),
        delayed_arr_pct=("arrival_delay_min", lambda x: ((x > 15.0).mean() * 100.0))
    )
    dest_summary = dest_summary[dest_summary["total_arrivals"] >= min_flights].copy()
    dest_summary["avg_arrival_delay_min"] = dest_summary["avg_arrival_delay_min"].round(2)
    dest_summary["delayed_arr_pct"] = dest_summary["delayed_arr_pct"].round(2)
    dest_summary.sort_values(by="avg_arrival_delay_min", ascending=False, inplace=True)
    dest_summary.reset_index(drop=True, inplace=True)

    return orig_summary, dest_summary


def calculate_temporal_trends(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute monthly flight volume, average arrival/departure delay,
    and cancellation rate trends.
    """
    if df.empty:
        return pd.DataFrame()

    monthly = df.groupby("month", as_index=False).agg(
        flight_volume=("flight_date", "count"),
        cancelled_count=("cancelled", lambda x: (x == 1).sum()),
        cancellation_rate_pct=("cancelled", lambda x: ((x == 1).mean() * 100.0)),
        avg_dep_delay=("departure_delay_min", lambda x: x.dropna().mean()),
        avg_arr_delay=("arrival_delay_min", lambda x: x.dropna().mean()),
        ontime_rate_pct=("arrival_delay_min", lambda x: ((x.dropna() <= 15.0).mean() * 100.0) if len(x.dropna()) > 0 else 0.0)
    )
    monthly["cancellation_rate_pct"] = monthly["cancellation_rate_pct"].round(2)
    monthly["avg_dep_delay"] = monthly["avg_dep_delay"].round(2)
    monthly["avg_arr_delay"] = monthly["avg_arr_delay"].round(2)
    monthly["ontime_rate_pct"] = monthly["ontime_rate_pct"].round(2)
    monthly.sort_values(by="month", inplace=True)
    monthly.reset_index(drop=True, inplace=True)
    return monthly


def calculate_hourly_patterns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute flight volume and delay statistics across scheduled departure hours (0-23).
    """
    if df.empty or "dep_hour" not in df.columns:
        return pd.DataFrame()

    hourly = df[df["cancelled"] == 0].groupby("dep_hour", as_index=False).agg(
        flights=("flight_date", "count"),
        avg_departure_delay_min=("departure_delay_min", "mean"),
        avg_arrival_delay_min=("arrival_delay_min", "mean"),
        delay_prob_pct=("arrival_delay_min", lambda x: ((x > 15.0).mean() * 100.0) if len(x.dropna()) > 0 else 0.0)
    )
    hourly["avg_departure_delay_min"] = hourly["avg_departure_delay_min"].round(2)
    hourly["avg_arrival_delay_min"] = hourly["avg_arrival_delay_min"].round(2)
    hourly["delay_prob_pct"] = hourly["delay_prob_pct"].round(2)
    hourly.sort_values(by="dep_hour", inplace=True)
    hourly.reset_index(drop=True, inplace=True)
    return hourly


def calculate_delay_attribution(df: pd.DataFrame) -> pd.DataFrame:
    """
    Decompose total delay minutes into BTS delay causes:
    Carrier, Weather, NAS (air traffic), Security, Late Aircraft.
    """
    cause_cols = {
        "delay_carrier_min": "Carrier (Airline)",
        "delay_weather_min": "Extreme Weather",
        "delay_nas_min": "National Air System (ATC)",
        "delay_security_min": "Security",
        "delay_late_aircraft_min": "Late Aircraft Propagation"
    }
    
    available_causes = [c for c in cause_cols if c in df.columns]
    if not available_causes:
        return pd.DataFrame()

    sums = {}
    for col in available_causes:
        sums[cause_cols[col]] = df[col].dropna().sum()

    total_mins = sum(sums.values())
    if total_mins == 0:
        return pd.DataFrame()

    data = []
    for category, mins in sums.items():
        data.append({
            "Delay Cause": category,
            "Total Delay Minutes": round(mins, 1),
            "Share (%)": round((mins / total_mins) * 100.0, 2)
        })

    res = pd.DataFrame(data)
    res.sort_values(by="Total Delay Minutes", ascending=False, inplace=True)
    res.reset_index(drop=True, inplace=True)
    return res


# =========================================================================
# SQLite Database Integration & Query Engine
# =========================================================================

def init_sqlite_database(df: pd.DataFrame, db_path: str = ":memory:") -> sqlite3.Connection:
    """
    Load cleaned flight operations data into SQLite database and create indexed table `flights`.
    """
    con = sqlite3.connect(db_path, check_same_thread=False)
    
    # Store flight_date as ISO string for reliable strftime queries
    export_df = df.copy()
    if "flight_date" in export_df.columns:
        export_df["flight_date"] = export_df["flight_date"].dt.strftime("%Y-%m-%d")

    # Drop columns that are objects or unnecessary for SQL analysis
    export_df.to_sql("flights", con, if_exists="replace", index=False)
    
    # Create indexes for fast query execution
    with con:
        con.execute("CREATE INDEX IF NOT EXISTS idx_fl_date ON flights (flight_date);")
        con.execute("CREATE INDEX IF NOT EXISTS idx_airline ON flights (airline);")
        con.execute("CREATE INDEX IF NOT EXISTS idx_origin ON flights (origin);")
        con.execute("CREATE INDEX IF NOT EXISTS idx_dest ON flights (destination);")
        con.execute("CREATE INDEX IF NOT EXISTS idx_cancelled ON flights (cancelled);")

    return con


def run_sql_query(query: str, con: sqlite3.Connection) -> Tuple[Optional[pd.DataFrame], Optional[str], float]:
    """
    Execute SQL query safely against SQLite database and track execution duration in ms.
    
    Returns
    -------
    Tuple[Optional[pd.DataFrame], Optional[str], float]
        (result_df, error_message, execution_time_ms)
    """
    import time
    t0 = time.perf_counter()
    try:
        res = pd.read_sql_query(query, con)
        t1 = time.perf_counter()
        return res, None, round((t1 - t0) * 1000, 2)
    except Exception as e:
        t1 = time.perf_counter()
        return None, str(e), round((t1 - t0) * 1000, 2)
