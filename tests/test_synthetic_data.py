"""
test_synthetic_data.py
======================
Unit tests for synthetic data generation, consistency, and provenance tagging.
"""

import pytest
import pandas as pd
import numpy as np

from synthetic_data import generate_synthetic_flights


def test_generate_synthetic_flights_basic():
    """Verify generated dataset shape, column names, and row count."""
    n = 200
    df = generate_synthetic_flights(n_records=n, random_seed=42)
    assert len(df) == n
    assert "is_synthetic" in df.columns
    assert df["is_synthetic"].all()  # all rows must be tagged True
    assert "flight_date" in df.columns
    assert "airline" in df.columns
    assert "origin" in df.columns
    assert "destination" in df.columns
    assert "departure_delay_min" in df.columns
    assert "arrival_delay_min" in df.columns
    assert "cancelled" in df.columns


def test_synthetic_data_provenance_flag():
    """Ensure synthetic data is strictly labeled and distinct from real data."""
    df = generate_synthetic_flights(n_records=50, random_seed=123)
    assert (df["is_synthetic"] == True).all()


def test_synthetic_cancellation_and_delays_consistency():
    """Ensure cancelled flights in synthetic data have NaN delays."""
    df = generate_synthetic_flights(n_records=500, cancellation_rate=0.1, random_seed=99)
    cancelled_df = df[df["cancelled"] == 1]
    assert len(cancelled_df) > 0
    assert cancelled_df["departure_delay_min"].isna().all()
    assert cancelled_df["arrival_delay_min"].isna().all()


def test_synthetic_origin_different_from_dest():
    """Ensure no flights have origin identical to destination."""
    df = generate_synthetic_flights(n_records=500, random_seed=77)
    assert (df["origin"] == df["destination"]).sum() == 0


def test_synthetic_reproducibility():
    """Verify that using the same random seed produces identical datasets."""
    df1 = generate_synthetic_flights(n_records=100, random_seed=101)
    df2 = generate_synthetic_flights(n_records=100, random_seed=101)
    pd.testing.assert_frame_equal(df1, df2)
