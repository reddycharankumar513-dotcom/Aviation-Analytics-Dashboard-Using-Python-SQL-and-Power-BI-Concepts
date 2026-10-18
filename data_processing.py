"""
data_processing.py
==================
Production-grade data ingestion, schema validation, data cleaning,
and data quality auditing pipeline for aviation operations datasets.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Tuple, Dict, Any, Optional, List, Union
import io


# Canonical Flight Data Schema Definition
SCHEMA_DOCUMENTATION: List[Dict[str, Any]] = [
    {
        "column": "flight_date",
        "data_type": "datetime64[ns]",
        "required": True,
        "description": "Flight departure calendar date (YYYY-MM-DD)",
        "validation_rule": "Valid calendar date; rows with null/unparseable dates are removed."
    },
    {
        "column": "airline",
        "data_type": "string",
        "required": True,
        "description": "Name or reporting code of the operating air carrier",
        "validation_rule": "Non-empty string; trimmed of whitespace."
    },
    {
        "column": "origin",
        "data_type": "string",
        "required": True,
        "description": "Three-letter IATA origin airport code (e.g., ATL, ORD)",
        "validation_rule": "Uppercase 3-character string; origin != destination."
    },
    {
        "column": "destination",
        "data_type": "string",
        "required": True,
        "description": "Three-letter IATA destination airport code (e.g., LAX, JFK)",
        "validation_rule": "Uppercase 3-character string; origin != destination."
    },
    {
        "column": "scheduled_departure",
        "data_type": "integer/float",
        "required": False,
        "description": "Computer Reservation System (CRS) scheduled departure time (HHMM local)",
        "validation_rule": "0 <= HHMM <= 2359."
    },
    {
        "column": "actual_departure",
        "data_type": "float",
        "required": False,
        "description": "Actual wheels-moving departure time (HHMM local)",
        "validation_rule": "Null for cancelled flights."
    },
    {
        "column": "departure_delay_min",
        "data_type": "float",
        "required": True,
        "description": "Difference in minutes between scheduled and actual departure. Negative values indicate early departure.",
        "validation_rule": "Enforced NaN for cancelled flights; completed flights with missing delays preserved as NaN (not 0)."
    },
    {
        "column": "scheduled_arrival",
        "data_type": "integer/float",
        "required": False,
        "description": "CRS scheduled arrival time (HHMM local)",
        "validation_rule": "0 <= HHMM <= 2359."
    },
    {
        "column": "actual_arrival",
        "data_type": "float",
        "required": False,
        "description": "Actual gate arrival time (HHMM local)",
        "validation_rule": "Null for cancelled and diverted flights."
    },
    {
        "column": "arrival_delay_min",
        "data_type": "float",
        "required": True,
        "description": "Difference in minutes between scheduled and actual gate arrival. Negative values indicate early arrival.",
        "validation_rule": "Enforced NaN for cancelled flights; completed flights with missing delays preserved as NaN (not 0)."
    },
    {
        "column": "cancelled",
        "data_type": "int64",
        "required": True,
        "description": "Binary indicator for flight cancellation (1 = Cancelled, 0 = Operated)",
        "validation_rule": "Binary {0, 1}; missing values defaulted to 0 if arrival/departure data exists."
    },
    {
        "column": "cancellation_reason",
        "data_type": "string",
        "required": False,
        "description": "Reported category for flight cancellation (Carrier, Weather, NAS, Security)",
        "validation_rule": "Mapped from US DOT codes (A=Carrier, B=Weather, C=NAS, D=Security) if present."
    },
    {
        "column": "diverted",
        "data_type": "int64",
        "required": False,
        "description": "Binary indicator for diverted flight (1 = Diverted, 0 = Normal)",
        "validation_rule": "Binary {0, 1}."
    },
    {
        "column": "distance_miles",
        "data_type": "float",
        "required": False,
        "description": "Great-circle distance between origin and destination airports in statute miles",
        "validation_rule": "Must be > 0."
    },
    {
        "column": "is_synthetic",
        "data_type": "boolean",
        "required": False,
        "description": "Flag identifying demonstration records generated synthetically vs genuine records",
        "validation_rule": "Boolean; explicitly displayed in UI badges to ensure data provenance."
    }
]

# Alias map to translate various dataset naming conventions (e.g. US BTS, Kaggle, legacy CSVs)
COLUMN_ALIASES: Dict[str, str] = {
    # Flight Date
    "fl_date": "flight_date",
    "flightdate": "flight_date",
    "date": "flight_date",
    "fl_date_time": "flight_date",
    # Airline
    "airline": "airline",
    "carrier": "airline",
    "reporting_airline": "airline",
    "airline_code": "airline_code",
    "airline_name": "airline",
    "unique_carrier": "airline",
    # Origin
    "origin": "origin",
    "origin_airport": "origin",
    "orig": "origin",
    "origin_airport_id": "origin_id",
    # Destination
    "dest": "destination",
    "destination": "destination",
    "dest_airport": "destination",
    "dest_airport_id": "destination_id",
    # Scheduled Departure
    "crs_dep_time": "scheduled_departure",
    "crsdeptime": "scheduled_departure",
    "scheduled_departure": "scheduled_departure",
    "sched_dep_time": "scheduled_departure",
    # Actual Departure
    "dep_time": "actual_departure",
    "deptime": "actual_departure",
    "actual_departure": "actual_departure",
    # Departure Delay
    "dep_delay": "departure_delay_min",
    "depdelay": "departure_delay_min",
    "dep_delay_minutes": "departure_delay_min",
    "departure_delay_min": "departure_delay_min",
    "departure_delay": "departure_delay_min",
    # Scheduled Arrival
    "crs_arr_time": "scheduled_arrival",
    "crsarrtime": "scheduled_arrival",
    "scheduled_arrival": "scheduled_arrival",
    "sched_arr_time": "scheduled_arrival",
    # Actual Arrival
    "arr_time": "actual_arrival",
    "arrtime": "actual_arrival",
    "actual_arrival": "actual_arrival",
    # Arrival Delay
    "arr_delay": "arrival_delay_min",
    "arrdelay": "arrival_delay_min",
    "arr_delay_minutes": "arrival_delay_min",
    "arrival_delay_min": "arrival_delay_min",
    "arrival_delay": "arrival_delay_min",
    # Cancelled
    "cancelled": "cancelled",
    "canceled": "cancelled",
    "is_cancelled": "cancelled",
    # Cancellation Code / Reason
    "cancellation_code": "cancellation_reason",
    "cancellationcode": "cancellation_reason",
    "cancellation_reason": "cancellation_reason",
    # Diverted
    "diverted": "diverted",
    "is_diverted": "diverted",
    # Distance
    "distance": "distance_miles",
    "distance_miles": "distance_miles",
    # Delay Causes
    "delay_due_carrier": "delay_carrier_min",
    "carrierdelay": "delay_carrier_min",
    "delay_carrier_min": "delay_carrier_min",
    "delay_due_weather": "delay_weather_min",
    "weatherdelay": "delay_weather_min",
    "delay_weather_min": "delay_weather_min",
    "delay_due_nas": "delay_nas_min",
    "nasdelay": "delay_nas_min",
    "delay_nas_min": "delay_nas_min",
    "delay_due_security": "delay_security_min",
    "securitydelay": "delay_security_min",
    "delay_security_min": "delay_security_min",
    "delay_due_late_aircraft": "delay_late_aircraft_min",
    "lateaircraftdelay": "delay_late_aircraft_min",
    "delay_late_aircraft_min": "delay_late_aircraft_min",
    # Synthetic flag
    "is_synthetic": "is_synthetic",
}

US_DOT_CANCELLATION_MAP = {
    "A": "Carrier",
    "B": "Weather",
    "C": "National Air System",
    "D": "Security",
    "1": "Carrier",
    "2": "Weather",
    "3": "National Air System",
    "4": "Security"
}


def standardize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map various column naming schemes (BTS uppercase, snake_case, etc.)
    to the canonical schema used across the dashboard.
    """
    renamed_df = df.copy()
    col_mapping = {}
    
    for col in renamed_df.columns:
        norm_col = str(col).strip().lower()
        if norm_col in COLUMN_ALIASES:
            col_mapping[col] = COLUMN_ALIASES[norm_col]
        else:
            col_mapping[col] = norm_col
            
    renamed_df.rename(columns=col_mapping, inplace=True)
    return renamed_df


def validate_schema(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """
    Validate that required core flight columns are present.
    
    Returns
    -------
    Tuple[bool, List[str]]
        (is_valid, list of missing required column names)
    """
    standardized = standardize_column_names(df)
    required_cols = ["flight_date", "airline", "origin", "destination"]
    missing = [c for c in required_cols if c not in standardized.columns]
    
    # We also check for delay or cancellation columns
    has_delay = "departure_delay_min" in standardized.columns or "arrival_delay_min" in standardized.columns
    if not has_delay and "cancelled" not in standardized.columns:
        missing.append("at least one of departure_delay_min, arrival_delay_min, or cancelled")
        
    return len(missing) == 0, missing


def clean_flight_data(
    raw_df: pd.DataFrame,
    is_synthetic_override: Optional[bool] = None
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Complete data cleaning and transformation pipeline:
    1. Standardize column names.
    2. Convert flight_date to datetime; discard rows with invalid dates.
    3. Standardize airport codes (trim, uppercase) and airlines (trim).
    4. Detect and remove duplicate flight records.
    5. Clean cancellation flag and enforce business logic:
       - Cancelled flights have departure and arrival delays set to NaN.
    6. Convert numeric fields (delays, distance, times).
    7. Clean and map cancellation reasons (US DOT codes A/B/C/D to descriptions).
    8. Calculate derived analytical dimensions (month, year, day_of_week, route, FAA on-time flag).
    9. Assemble data quality audit metrics.
    """
    df = standardize_column_names(raw_df)
    raw_row_count = len(df)
    audit: Dict[str, Any] = {
        "raw_rows": raw_row_count,
        "duplicates_removed": 0,
        "invalid_dates_dropped": 0,
        "invalid_airports_dropped": 0,
        "cancelled_flights_count": 0,
        "missing_dep_delay_completed": 0,
        "missing_arr_delay_completed": 0,
        "cleaned_rows": 0,
    }

    # 1. Date cleaning
    if "flight_date" in df.columns:
        df["flight_date"] = pd.to_datetime(df["flight_date"], errors="coerce")
        null_dates = df["flight_date"].isna().sum()
        audit["invalid_dates_dropped"] = int(null_dates)
        df = df.dropna(subset=["flight_date"]).copy()
    else:
        raise ValueError("Missing required column: 'flight_date'.")

    # 2. String standardizations
    if "airline" in df.columns:
        df["airline"] = df["airline"].astype(str).str.strip()
    else:
        df["airline"] = "Unknown Airline"

    if "origin" in df.columns:
        df["origin"] = df["origin"].astype(str).str.strip().str.upper()
    else:
        raise ValueError("Missing required column: 'origin'.")

    if "destination" in df.columns:
        df["destination"] = df["destination"].astype(str).str.strip().str.upper()
    else:
        raise ValueError("Missing required column: 'destination'.")

    # Drop impossible routes where origin == destination or empty
    invalid_airports_mask = (df["origin"] == df["destination"]) | (df["origin"] == "") | (df["destination"] == "")
    audit["invalid_airports_dropped"] = int(invalid_airports_mask.sum())
    df = df[~invalid_airports_mask].copy()

    # 3. De-duplication
    # Identify duplicates by date, airline, origin, destination, and scheduled departure (if present)
    dedup_subset = ["flight_date", "airline", "origin", "destination"]
    if "scheduled_departure" in df.columns:
        dedup_subset.append("scheduled_departure")
    elif "departure_delay_min" in df.columns:
        dedup_subset.append("departure_delay_min")

    initial_len = len(df)
    df = df.drop_duplicates(subset=dedup_subset, keep="first").copy()
    audit["duplicates_removed"] = int(initial_len - len(df))

    # 4. Numeric and cancellation cleaning
    if "cancelled" in df.columns:
        df["cancelled"] = pd.to_numeric(df["cancelled"], errors="coerce").fillna(0).astype(int)
        df["cancelled"] = df["cancelled"].apply(lambda x: 1 if x == 1 else 0)
    else:
        df["cancelled"] = 0

    audit["cancelled_flights_count"] = int(df["cancelled"].sum())

    # Numeric conversion for delay columns
    for delay_col in ["departure_delay_min", "arrival_delay_min"]:
        if delay_col in df.columns:
            df[delay_col] = pd.to_numeric(df[delay_col], errors="coerce")
        else:
            df[delay_col] = np.nan

    # CRITICAL BUSINESS LOGIC:
    # A cancelled flight NEVER operated. Its departure and arrival delays MUST be NaN.
    # Setting them to 0 would falsely dilute average delay calculations.
    cancelled_mask = df["cancelled"] == 1
    df.loc[cancelled_mask, "departure_delay_min"] = np.nan
    df.loc[cancelled_mask, "arrival_delay_min"] = np.nan

    # Completed flights missing delay values
    completed_mask = df["cancelled"] == 0
    audit["missing_dep_delay_completed"] = int(df.loc[completed_mask, "departure_delay_min"].isna().sum())
    audit["missing_arr_delay_completed"] = int(df.loc[completed_mask, "arrival_delay_min"].isna().sum())

    # Diverted flights
    if "diverted" in df.columns:
        df["diverted"] = pd.to_numeric(df["diverted"], errors="coerce").fillna(0).astype(int)
        df.loc[df["diverted"] == 1, "arrival_delay_min"] = np.nan
    else:
        df["diverted"] = 0

    # Distance
    if "distance_miles" in df.columns:
        df["distance_miles"] = pd.to_numeric(df["distance_miles"], errors="coerce")
        df.loc[df["distance_miles"] <= 0, "distance_miles"] = np.nan
    else:
        df["distance_miles"] = np.nan

    # Cancellation Reason mapping
    if "cancellation_reason" in df.columns:
        df["cancellation_reason"] = (
            df["cancellation_reason"]
            .astype(str)
            .str.strip()
            .replace(US_DOT_CANCELLATION_MAP)
            .replace({"nan": None, "None": None, "": None})
        )
    else:
        df["cancellation_reason"] = None

    # Synthetic data flag
    if is_synthetic_override is not None:
        df["is_synthetic"] = is_synthetic_override
    elif "is_synthetic" in df.columns:
        df["is_synthetic"] = df["is_synthetic"].fillna(False).astype(bool)
    else:
        df["is_synthetic"] = False

    # 5. Delay causes conversion (if present)
    for cause_col in [
        "delay_carrier_min", "delay_weather_min", "delay_nas_min",
        "delay_security_min", "delay_late_aircraft_min"
    ]:
        if cause_col in df.columns:
            df[cause_col] = pd.to_numeric(df[cause_col], errors="coerce")
        else:
            df[cause_col] = np.nan

    # 6. Derived dimensions
    df["route"] = df["origin"] + " -> " + df["destination"]
    df["month"] = df["flight_date"].dt.to_period("M").astype(str)
    df["year"] = df["flight_date"].dt.year
    df["day_of_week"] = df["flight_date"].dt.day_name()

    # Scheduled departure hour (0-23)
    if "scheduled_departure" in df.columns:
        df["scheduled_departure"] = pd.to_numeric(df["scheduled_departure"], errors="coerce")
        df["dep_hour"] = (df["scheduled_departure"].fillna(0) // 100).clip(0, 23).astype(int)
    else:
        df["dep_hour"] = 12

    # FAA Standard On-Time Arrival Metric:
    # Flight arrived within 15 minutes of scheduled time AND was not cancelled.
    # Note: If arrival delay is NaN on a completed flight, is_on_time is NaN (or False).
    df["is_on_time"] = np.where(
        df["cancelled"] == 1,
        0,
        np.where(
            df["arrival_delay_min"].isna(),
            np.nan,
            (df["arrival_delay_min"] <= 15.0).astype(int)
        )
    )

    # Delay severity categorical classification
    def categorize_delay(row):
        if row["cancelled"] == 1:
            return "Cancelled"
        if pd.isna(row["arrival_delay_min"]):
            return "Unknown / Unreported"
        d = row["arrival_delay_min"]
        if d <= 0:
            return "Early / On-Schedule"
        elif d <= 15:
            return "Minor Delay (1-15m)"
        elif d <= 45:
            return "Moderate Delay (16-45m)"
        elif d <= 90:
            return "Significant Delay (46-90m)"
        else:
            return "Severe Delay (>90m)"

    df["delay_category"] = df.apply(categorize_delay, axis=1)

    audit["cleaned_rows"] = len(df)
    return df, audit


def get_data_quality_report(
    cleaned_df: pd.DataFrame,
    audit_dict: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Produce a structured data quality audit report summarizing completeness,
    validity, and missing value diagnostics.
    """
    total_clean = len(cleaned_df)
    completed_flights = int((cleaned_df["cancelled"] == 0).sum()) if total_clean > 0 else 0
    cancelled_flights = int((cleaned_df["cancelled"] == 1).sum()) if total_clean > 0 else 0
    
    # Missing value matrix
    missing_counts = cleaned_df.isna().sum().to_dict()
    missing_pcts = ((cleaned_df.isna().sum() / total_clean) * 100).round(2).to_dict() if total_clean > 0 else {}

    col_stats = []
    for col in cleaned_df.columns:
        col_stats.append({
            "Column": col,
            "Type": str(cleaned_df[col].dtype),
            "Non-Null Count": int(cleaned_df[col].notna().sum()),
            "Missing Count": int(cleaned_df[col].isna().sum()),
            "Missing Pct (%)": missing_pcts.get(col, 0.0),
        })

    completeness_score = (
        (1.0 - (cleaned_df[["flight_date", "airline", "origin", "destination", "cancelled"]].isna().sum().sum() /
                (total_clean * 5))) * 100.0
    ) if total_clean > 0 else 0.0

    return {
        "summary": {
            "Total Raw Records": audit_dict.get("raw_rows", 0),
            "Total Cleaned Records": total_clean,
            "Duplicate Records Removed": audit_dict.get("duplicates_removed", 0),
            "Invalid Dates Dropped": audit_dict.get("invalid_dates_dropped", 0),
            "Invalid Routes Dropped": audit_dict.get("invalid_airports_dropped", 0),
            "Operated Flights": completed_flights,
            "Cancelled Flights": cancelled_flights,
            "Cancellation Rate (%)": round((cancelled_flights / total_clean * 100), 2) if total_clean > 0 else 0.0,
            "Operated Flights Missing Arr Delay": audit_dict.get("missing_arr_delay_completed", 0),
            "Operated Flights Missing Dep Delay": audit_dict.get("missing_dep_delay_completed", 0),
            "Overall Core Completeness (%)": round(completeness_score, 1),
            "Is Synthetic Demonstration Data": bool(cleaned_df["is_synthetic"].any()) if "is_synthetic" in cleaned_df.columns else False,
        },
        "column_diagnostics": pd.DataFrame(col_stats)
    }


def load_and_clean_file(
    source: Union[str, Path, io.BytesIO, io.StringIO],
    nrows: Optional[int] = None,
    is_synthetic: Optional[bool] = None
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Convenience helper to read CSV from a path or file-like buffer,
    validate, and clean it.
    """
    df_raw = pd.read_csv(source, nrows=nrows, low_memory=False)
    return clean_flight_data(df_raw, is_synthetic_override=is_synthetic)
