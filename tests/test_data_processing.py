"""
test_data_processing.py
=======================
Unit tests for data validation, cleaning, and quality audit pipeline.
"""

import pytest
import pandas as pd
import numpy as np

from data_processing import (
    standardize_column_names,
    validate_schema,
    clean_flight_data,
    get_data_quality_report
)


def test_standardize_column_names(raw_test_flights_df):
    """Verify that BTS column names are standardized to canonical schema."""
    cleaned_cols = standardize_column_names(raw_test_flights_df)
    assert "flight_date" in cleaned_cols.columns
    assert "airline" in cleaned_cols.columns
    assert "origin" in cleaned_cols.columns
    assert "destination" in cleaned_cols.columns
    assert "departure_delay_min" in cleaned_cols.columns
    assert "arrival_delay_min" in cleaned_cols.columns
    assert "cancelled" in cleaned_cols.columns


def test_validate_schema_success(raw_test_flights_df):
    """Verify validation passes when required columns exist."""
    is_valid, missing = validate_schema(raw_test_flights_df)
    assert is_valid is True
    assert len(missing) == 0


def test_validate_schema_failure():
    """Verify validation fails and reports missing required fields."""
    incomplete_df = pd.DataFrame({
        "flight_date": ["2024-01-01"],
        "airline": ["Delta Air Lines"]
        # origin & destination missing
    })
    is_valid, missing = validate_schema(incomplete_df)
    assert is_valid is False
    assert "origin" in missing
    assert "destination" in missing


def test_clean_flight_data_removes_duplicates(raw_test_flights_df):
    """Verify duplicate flight records are identified and purged."""
    cleaned, audit = clean_flight_data(raw_test_flights_df)
    assert audit["duplicates_removed"] >= 1
    # Check that identical date+airline+origin+dest is not duplicated
    dups = cleaned.duplicated(subset=["flight_date", "airline", "origin", "destination", "scheduled_departure"]).sum()
    assert dups == 0


def test_clean_flight_data_invalid_dates_dropped(raw_test_flights_df):
    """Verify invalid / non-date strings are dropped."""
    cleaned, audit = clean_flight_data(raw_test_flights_df)
    assert audit["invalid_dates_dropped"] == 1
    assert pd.api.types.is_datetime64_any_dtype(cleaned["flight_date"])


def test_clean_flight_data_same_origin_dest_dropped(raw_test_flights_df):
    """Verify impossible routes where origin == destination are dropped."""
    cleaned, audit = clean_flight_data(raw_test_flights_df)
    assert (cleaned["origin"] == cleaned["destination"]).sum() == 0
    assert audit["invalid_airports_dropped"] >= 1


def test_clean_flight_data_cancellation_delay_logic(raw_test_flights_df):
    """
    CRITICAL BUSINESS LOGIC:
    Cancelled flights MUST have departure_delay_min and arrival_delay_min set to NaN.
    """
    cleaned, audit = clean_flight_data(raw_test_flights_df)
    cancelled_rows = cleaned[cleaned["cancelled"] == 1]
    assert len(cancelled_rows) > 0
    assert cancelled_rows["departure_delay_min"].isna().all()
    assert cancelled_rows["arrival_delay_min"].isna().all()


def test_clean_flight_data_missing_delays_preserved(raw_test_flights_df):
    """
    Completed flights with missing delays must NOT be filled with 0.
    They should remain NaN and be tracked in the data audit.
    """
    cleaned, audit = clean_flight_data(raw_test_flights_df)
    completed_missing = cleaned[(cleaned["cancelled"] == 0) & (cleaned["arrival_delay_min"].isna())]
    assert len(completed_missing) >= 1
    assert audit["missing_arr_delay_completed"] >= 1


def test_clean_flight_data_cancellation_reason_mapping(raw_test_flights_df):
    """Verify US DOT codes (e.g. 'B') are mapped to human-readable 'Weather'."""
    cleaned, audit = clean_flight_data(raw_test_flights_df)
    weather_cancels = cleaned[cleaned["cancelled"] == 1]
    assert "Weather" in weather_cancels["cancellation_reason"].values


def test_get_data_quality_report(raw_test_flights_df):
    """Verify structure and completeness of the data quality report."""
    cleaned, audit = clean_flight_data(raw_test_flights_df)
    report = get_data_quality_report(cleaned, audit)
    
    assert "summary" in report
    assert "column_diagnostics" in report
    summary = report["summary"]
    assert "Total Cleaned Records" in summary
    assert "Duplicate Records Removed" in summary
    assert "Overall Core Completeness (%)" in summary
    assert summary["Total Cleaned Records"] == len(cleaned)
