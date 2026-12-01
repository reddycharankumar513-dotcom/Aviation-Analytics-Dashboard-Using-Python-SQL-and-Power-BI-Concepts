"""
test_analytics.py
=================
Unit tests for core operational KPI formulas, rankings, and edge case resilience.
"""

import pytest
import pandas as pd
import numpy as np

from analytics import (
    calculate_overall_kpis,
    calculate_airline_performance,
    calculate_route_performance,
    calculate_airport_bottlenecks,
    calculate_temporal_trends,
    calculate_hourly_patterns,
    calculate_delay_attribution
)


def test_calculate_overall_kpis(cleaned_sample_df):
    """
    Verify KPI formulas:
    - Total: 5
    - Cancelled: 1 (20%)
    - Completed: 4 (80%)
    - Delay denominator: 4 completed flights
    - On-Time (<= 15m): 10m, -5m, -10m (3 of 4 = 75%)
    - Average arrival delay: (10 + (-5) + 40 + (-10)) / 4 = 35 / 4 = 8.75m
    """
    kpis = calculate_overall_kpis(cleaned_sample_df)
    assert kpis["total_flights"] == 5
    assert kpis["completed_flights"] == 4
    assert kpis["cancelled_flights"] == 1
    assert kpis["cancellation_rate_pct"] == 20.0
    assert kpis["ontime_rate_pct"] == 75.0
    assert kpis["avg_arrival_delay_min"] == 8.75
    assert kpis["avg_departure_delay_min"] == round((10 + 5 + 35 - 5) / 4, 2)


def test_kpis_empty_dataframe():
    """Verify that empty dataframe handles gracefully without zero division error."""
    empty_df = pd.DataFrame()
    kpis = calculate_overall_kpis(empty_df)
    assert kpis["total_flights"] == 0
    assert kpis["cancellation_rate_pct"] == 0.0
    assert kpis["ontime_rate_pct"] == 0.0
    assert kpis["avg_arrival_delay_min"] == 0.0


def test_kpis_all_cancelled_edge_case():
    """Verify edge case where 100% of flights are cancelled."""
    all_cancelled_df = pd.DataFrame({
        "cancelled": [1, 1, 1],
        "departure_delay_min": [np.nan, np.nan, np.nan],
        "arrival_delay_min": [np.nan, np.nan, np.nan],
        "diverted": [0, 0, 0]
    })
    kpis = calculate_overall_kpis(all_cancelled_df)
    assert kpis["total_flights"] == 3
    assert kpis["cancelled_flights"] == 3
    assert kpis["cancellation_rate_pct"] == 100.0
    assert kpis["ontime_rate_pct"] == 0.0
    assert kpis["avg_arrival_delay_min"] == 0.0


def test_calculate_airline_performance(cleaned_sample_df):
    """Verify airline performance aggregation and on-time ordering."""
    airline_df = calculate_airline_performance(cleaned_sample_df)
    assert not airline_df.empty
    assert "airline" in airline_df.columns
    assert "ontime_rate_pct" in airline_df.columns
    assert "cancellation_rate_pct" in airline_df.columns
    
    # Delta had 2 flights: 1 cancelled, 1 on-time (10m delay)
    delta_row = airline_df[airline_df["airline"] == "Delta Air Lines"].iloc[0]
    assert delta_row["total_flights"] == 2
    assert delta_row["cancelled_flights"] == 1
    assert delta_row["cancellation_rate_pct"] == 50.0
    assert delta_row["ontime_rate_pct"] == 100.0  # completed flight was on-time

    # United had 2 operated flights: dep_delays=[5.0, -5.0] (avg 0.0), arr_delays=[-5.0, -10.0] (avg -7.5)
    united_row = airline_df[airline_df["airline"] == "United Airlines"].iloc[0]
    assert united_row["avg_departure_delay_min"] == 0.0
    assert united_row["avg_arrival_delay_min"] == -7.5


def test_calculate_route_performance(cleaned_sample_df):
    """Verify route aggregation and minimum flights threshold."""
    # With min_flights=1, all routes should be returned
    routes_df = calculate_route_performance(cleaned_sample_df, min_flights=1)
    assert len(routes_df) == 5
    assert "route" in routes_df.columns
    assert "avg_arrival_delay_min" in routes_df.columns

    # With min_flights=5, no routes meet the threshold
    routes_empty = calculate_route_performance(cleaned_sample_df, min_flights=5)
    assert routes_empty.empty


def test_calculate_airport_bottlenecks(cleaned_sample_df):
    """Verify origin and destination airport bottleneck calculations."""
    orig, dest = calculate_airport_bottlenecks(cleaned_sample_df, min_flights=1)
    assert not orig.empty
    assert not dest.empty
    assert "origin" in orig.columns
    assert "avg_departure_delay_min" in orig.columns
    assert "destination" in dest.columns
    assert "avg_arrival_delay_min" in dest.columns


def test_calculate_temporal_trends(cleaned_sample_df):
    """Verify monthly aggregation for flight volume and average delays."""
    trends = calculate_temporal_trends(cleaned_sample_df)
    assert len(trends) == 1
    assert trends.iloc[0]["flight_volume"] == 5
    assert trends.iloc[0]["cancelled_count"] == 1


def test_calculate_delay_attribution(cleaned_sample_df):
    """Verify breakdown of delay minutes by cause."""
    attr = calculate_delay_attribution(cleaned_sample_df)
    assert not attr.empty
    assert "Delay Cause" in attr.columns
    assert "Total Delay Minutes" in attr.columns
    assert "Share (%)" in attr.columns
    total_share = attr["Share (%)"].sum()
    assert pytest.approx(total_share, 0.1) == 100.0
