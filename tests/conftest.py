"""
conftest.py
===========
Shared pytest fixtures for aviation dashboard test suites.
"""

import pytest
import pandas as pd
import numpy as np
import sqlite3
from typing import Dict, Any


@pytest.fixture
def raw_test_flights_df() -> pd.DataFrame:
    """
    Returns a sample raw dataframe containing common real-world data issues:
    - Uppercase BTS column names
    - Duplicate rows
    - Invalid/unparseable dates
    - Cancelled flights that erroneously contain delay numbers (to be cleaned to NaN)
    - Completed flights with missing delay numbers (to be preserved as NaN)
    - Origin == Destination anomaly (to be dropped)
    """
    return pd.DataFrame({
        "FL_DATE": [
            "2024-01-01",
            "2024-01-01",  # duplicate row
            "not-a-date",   # invalid date
            "2024-01-02",
            "2024-01-02",
            "2024-01-03",
            "2024-01-03",  # same origin & dest
            "2024-01-04",
        ],
        "AIRLINE": [
            "Delta Air Lines",
            "Delta Air Lines",
            "Delta Air Lines",
            "United Airlines",
            "United Airlines",
            "American Airlines",
            "American Airlines",
            "Southwest Airlines",
        ],
        "ORIGIN": ["ATL", "ATL", "ATL", "ORD", "ORD", "DFW", "BOS", "LAX"],
        "DEST": ["JFK", "JFK", "JFK", "LAX", "LAX", "ORD", "BOS", "SFO"],
        "CRS_DEP_TIME": [800, 800, 800, 930, 1600, 1400, 1500, 1700],
        "DEP_DELAY": [10.0, 10.0, 5.0, -2.0, 45.0, 30.0, 0.0, None],
        "ARR_DELAY": [12.0, 12.0, 8.0, -5.0, 50.0, 25.0, 0.0, None],
        "CANCELLED": [0, 0, 0, 0, 1, 0, 0, 0],
        "CANCELLATION_CODE": [None, None, None, None, "B", None, None, None],
        "DISTANCE": [760, 760, 760, 1740, 1740, 800, 0, 340],
    })


@pytest.fixture
def cleaned_sample_df() -> pd.DataFrame:
    """
    Returns a standardized, cleaned dataframe for analytical and SQL tests.
    """
    dates = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"])
    return pd.DataFrame({
        "flight_date": dates,
        "airline": ["Delta Air Lines", "United Airlines", "Delta Air Lines", "American Airlines", "United Airlines"],
        "origin": ["ATL", "ORD", "ATL", "DFW", "ORD"],
        "destination": ["JFK", "LAX", "LGA", "MIA", "SFO"],
        "scheduled_departure": [800, 1200, 1500, 1800, 700],
        "actual_departure": [810, 1205, np.nan, 1835, 655],
        "departure_delay_min": [10.0, 5.0, np.nan, 35.0, -5.0],
        "scheduled_arrival": [1030, 1430, 1730, 2100, 930],
        "actual_arrival": [1040, 1425, np.nan, 2140, 920],
        "arrival_delay_min": [10.0, -5.0, np.nan, 40.0, -10.0],
        "cancelled": [0, 0, 1, 0, 0],
        "cancellation_reason": [None, None, "Weather", None, None],
        "diverted": [0, 0, 0, 0, 0],
        "distance_miles": [760, 1740, 760, 1120, 1840],
        "delay_carrier_min": [0.0, 0.0, np.nan, 20.0, 0.0],
        "delay_weather_min": [0.0, 0.0, np.nan, 0.0, 0.0],
        "delay_nas_min": [0.0, 0.0, np.nan, 10.0, 0.0],
        "delay_security_min": [0.0, 0.0, np.nan, 0.0, 0.0],
        "delay_late_aircraft_min": [0.0, 0.0, np.nan, 10.0, 0.0],
        "is_synthetic": [False, False, False, False, False],
        "route": ["ATL -> JFK", "ORD -> LAX", "ATL -> LGA", "DFW -> MIA", "ORD -> SFO"],
        "month": ["2024-01", "2024-01", "2024-01", "2024-01", "2024-01"],
        "year": [2024, 2024, 2024, 2024, 2024],
        "day_of_week": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        "dep_hour": [8, 12, 15, 18, 7],
        "is_on_time": [1, 1, 0, 0, 1],
        "delay_category": ["Minor Delay (1-15m)", "Early / On-Schedule", "Cancelled", "Moderate Delay (16-45m)", "Early / On-Schedule"]
    })
