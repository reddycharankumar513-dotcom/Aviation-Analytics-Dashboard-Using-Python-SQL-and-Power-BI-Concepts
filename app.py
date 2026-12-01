"""
app.py
======
Aviation Operations Analytics Dashboard
An enterprise-grade analytics dashboard demonstrating data cleaning,
statistical KPI evaluation, SQL analysis, and interactive business intelligence.
"""

import hashlib
import io
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analytics import (
    calculate_airline_performance,
    calculate_airport_bottlenecks,
    calculate_delay_attribution,
    calculate_hourly_patterns,
    calculate_overall_kpis,
    calculate_route_performance,
    calculate_temporal_trends,
    init_sqlite_database,
    run_sql_query,
)
from data_processing import (
    SCHEMA_DOCUMENTATION,
    clean_flight_data,
    get_data_quality_report,
    load_and_clean_file,
    validate_schema,
)
from synthetic_data import generate_synthetic_flights

# -----------------------------------------------------------------------------
# Streamlit Page Configuration
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Aviation Operations Analytics",
    page_icon=":material/flight_takeoff:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# Paths & Cached Data Loaders
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
ARCHIVE_CSV_PATH = BASE_DIR / "archive" / "flights_sample_3m.csv"
SYNTHETIC_CSV_PATH = BASE_DIR / "data" / "synthetic_flights.csv"
DATA_DIR = BASE_DIR / "data"


@st.cache_data(show_spinner="Loading and cleaning flight dataset...", ttl=3600, max_entries=8)
def load_archive_dataset(sample_size: int) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Loads a high-performance sample from the real 3M BTS archive CSV."""
    if not ARCHIVE_CSV_PATH.exists():
        raise FileNotFoundError(f"Archive file not found at {ARCHIVE_CSV_PATH}")
    return load_and_clean_file(ARCHIVE_CSV_PATH, nrows=sample_size, is_synthetic=False)


@st.cache_data(show_spinner="Generating realistic synthetic demonstration data...", ttl=3600, max_entries=8)
def load_synthetic_dataset(n_records: int, seed: int, cancel_rate: float) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Loads pre-generated demo data when parameters match, or generates synthetic flights."""
    if (
        n_records == 25000
        and seed == 42
        and abs(cancel_rate - 0.028) < 1e-9
        and SYNTHETIC_CSV_PATH.exists()
    ):
        return load_and_clean_file(SYNTHETIC_CSV_PATH, is_synthetic=True)

    df_raw = generate_synthetic_flights(
        n_records=n_records,
        start_date="2024-01-01",
        end_date="2024-12-31",
        cancellation_rate=cancel_rate,
        random_seed=seed,
    )
    return clean_flight_data(df_raw, is_synthetic_override=True)


@st.cache_data(show_spinner="Validating and cleaning uploaded CSV...", ttl=3600, max_entries=4)
def load_uploaded_dataset(file_bytes: bytes) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Validates schema and cleans an uploaded CSV payload."""
    raw_df = pd.read_csv(io.BytesIO(file_bytes), low_memory=False)
    is_valid, missing_cols = validate_schema(raw_df)
    if not is_valid:
        raise ValueError(f"Missing required column(s): {', '.join(missing_cols)}")
    return clean_flight_data(raw_df, is_synthetic_override=False)


@st.cache_resource(max_entries=10)
def get_sqlite_connection(cache_key: Tuple[Any, ...], _df: pd.DataFrame) -> sqlite3.Connection:
    """Initializes an in-memory indexed SQLite database keyed by the active dataset slice."""
    return init_sqlite_database(_df)


@st.cache_data(show_spinner=False, ttl=3600, max_entries=4)
def build_sqlite_download_bytes(cache_key: Tuple[Any, ...], _df: pd.DataFrame) -> bytes:
    """Exports the filtered dataframe to a downloadable SQLite database binary."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = Path(tmpdir) / "aviation.db"
        con = init_sqlite_database(_df, db_path=str(tmp_db))
        con.close()
        return tmp_db.read_bytes()


# -----------------------------------------------------------------------------
# Sidebar: Data Source Selection & Filtering
# -----------------------------------------------------------------------------
st.sidebar.title("Aviation Operations")
st.sidebar.markdown("Operational intelligence, delay attribution, and SQL analysis.")

st.sidebar.header("1. Data ingestion")
data_source_mode = st.sidebar.radio(
    "Select flight data source:",
    [
        "Real BTS dataset (3M sample)",
        "Synthetic demonstration data",
        "Upload custom CSV",
    ],
    index=0 if ARCHIVE_CSV_PATH.exists() else 1,
    key="data_source_mode",
)

df_cleaned: Optional[pd.DataFrame] = None
data_audit: Dict[str, Any] = {}
source_label = ""
is_synthetic_mode = False
upload_digest = ""

if data_source_mode == "Real BTS dataset (3M sample)":
    if not ARCHIVE_CSV_PATH.exists():
        st.sidebar.warning(
            "Real BTS archive (`archive/flights_sample_3m.csv`) is not bundled in this environment. "
            "Showing synthetic demonstration data instead.",
            icon=":material/info:",
        )
        df_cleaned, data_audit = load_synthetic_dataset(25000, 42, 0.028)
        source_label = "Synthetic Demonstration Data (25,000 records)"
        is_synthetic_mode = True
    else:
        sample_size = st.sidebar.select_slider(
            "Sample size (records to load):",
            options=[25000, 50000, 100000, 250000],
            value=50000,
            key="sample_size",
            help="Higher record counts provide broader coverage; lower counts ensure sub-second chart interactivity.",
        )
        try:
            df_cleaned, data_audit = load_archive_dataset(sample_size)
            source_label = f"Real BTS Dataset ({sample_size:,} records sample)"
            is_synthetic_mode = False
        except Exception as e:
            st.sidebar.error(f"Error loading archive data: {e}")
            st.stop()

elif data_source_mode == "Synthetic demonstration data":
    st.sidebar.markdown("**Synthetic model parameters**")
    synth_records = st.sidebar.slider(
        "Number of flights:",
        min_value=5000,
        max_value=50000,
        value=20000,
        step=5000,
        key="synth_records",
    )
    synth_cancel_pct = (
        st.sidebar.slider(
            "Baseline cancellation rate (%):",
            min_value=0.5,
            max_value=8.0,
            value=2.8,
            step=0.1,
            key="synth_cancel_pct",
        )
        / 100.0
    )
    synth_seed = st.sidebar.number_input("Random seed:", value=42, step=1, key="synth_seed")

    df_cleaned, data_audit = load_synthetic_dataset(synth_records, int(synth_seed), synth_cancel_pct)
    source_label = f"Synthetic Demonstration Data ({synth_records:,} records)"
    is_synthetic_mode = True

else:
    uploaded_file = st.sidebar.file_uploader("Upload flight CSV", type=["csv"], key="uploaded_csv")
    if uploaded_file is not None:
        try:
            file_bytes = uploaded_file.getvalue()
            upload_digest = hashlib.sha256(file_bytes).hexdigest()[:12]
            df_cleaned, data_audit = load_uploaded_dataset(file_bytes)
            source_label = f"Uploaded Dataset: {uploaded_file.name} ({len(df_cleaned):,} records)"
            is_synthetic_mode = bool(df_cleaned["is_synthetic"].any()) if "is_synthetic" in df_cleaned.columns else False
        except Exception as e:
            st.sidebar.error(f"Failed to process CSV: {e}")
            st.stop()
    else:
        st.info(
            "Upload a CSV file in the sidebar, or select 'Real BTS dataset' or 'Synthetic demonstration data'.",
            icon=":material/upload_file:",
        )
        df_cleaned, data_audit = load_synthetic_dataset(10000, 42, 0.028)
        source_label = "Synthetic Demonstration Data (Fallback)"
        is_synthetic_mode = True

if df_cleaned is None or df_cleaned.empty:
    st.error("No flight records available to display.")
    st.stop()


# -----------------------------------------------------------------------------
# Sidebar: Interactive Analytical Filters
# -----------------------------------------------------------------------------
st.sidebar.header("2. Analytical filters")

min_date = df_cleaned["flight_date"].min().date()
max_date = df_cleaned["flight_date"].max().date()

if min_date < max_date:
    selected_date_range = st.sidebar.date_input(
        "Date range:",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        key="date_range",
    )
    if isinstance(selected_date_range, (tuple, list)) and len(selected_date_range) == 2:
        start_filter, end_filter = selected_date_range
    else:
        start_filter, end_filter = min_date, max_date
else:
    start_filter, end_filter = min_date, max_date
    st.sidebar.info(f"Dataset date: {min_date}")

all_airlines = sorted(df_cleaned["airline"].dropna().unique().tolist())
select_all_airlines = st.sidebar.checkbox("Select all airlines", value=True, key="select_all_airlines")
if select_all_airlines:
    selected_airlines = all_airlines
else:
    selected_airlines = st.sidebar.multiselect(
        "Filter airlines:",
        options=all_airlines,
        default=all_airlines[: min(5, len(all_airlines))],
        key="selected_airlines",
    )

all_origins = sorted(df_cleaned["origin"].dropna().unique().tolist())
selected_origins = st.sidebar.multiselect(
    "Origin airport(s) (optional):",
    options=all_origins,
    default=[],
    key="selected_origins",
    help="Leave empty to include all origin airports",
)

all_destinations = sorted(df_cleaned["destination"].dropna().unique().tolist())
selected_destinations = st.sidebar.multiselect(
    "Destination airport(s) (optional):",
    options=all_destinations,
    default=[],
    key="selected_destinations",
    help="Leave empty to include all destination airports",
)

status_filter = st.sidebar.selectbox(
    "Flight status filter:",
    options=[
        "All Flights",
        "Completed Only (Non-Cancelled)",
        "On-Time Only (Arrival Delay <= 15m)",
        "Delayed Only (Arrival Delay > 15m)",
        "Severe Delay Only (> 60m)",
        "Cancelled Flights Only",
    ],
    index=0,
    key="status_filter",
)

# Apply Filters
filtered_df = df_cleaned[
    (df_cleaned["flight_date"].dt.date >= start_filter)
    & (df_cleaned["flight_date"].dt.date <= end_filter)
]

if selected_airlines:
    filtered_df = filtered_df[filtered_df["airline"].isin(selected_airlines)]
else:
    st.warning("Please select at least one airline from the sidebar.")
    st.stop()

if selected_origins:
    filtered_df = filtered_df[filtered_df["origin"].isin(selected_origins)]

if selected_destinations:
    filtered_df = filtered_df[filtered_df["destination"].isin(selected_destinations)]

if status_filter == "Completed Only (Non-Cancelled)":
    filtered_df = filtered_df[filtered_df["cancelled"] == 0]
elif status_filter == "On-Time Only (Arrival Delay <= 15m)":
    filtered_df = filtered_df[(filtered_df["cancelled"] == 0) & (filtered_df["arrival_delay_min"] <= 15.0)]
elif status_filter == "Delayed Only (Arrival Delay > 15m)":
    filtered_df = filtered_df[(filtered_df["cancelled"] == 0) & (filtered_df["arrival_delay_min"] > 15.0)]
elif status_filter == "Severe Delay Only (> 60m)":
    filtered_df = filtered_df[(filtered_df["cancelled"] == 0) & (filtered_df["arrival_delay_min"] > 60.0)]
elif status_filter == "Cancelled Flights Only":
    filtered_df = filtered_df[filtered_df["cancelled"] == 1]

if filtered_df.empty:
    st.warning("No flights match the selected filter criteria. Please broaden your filter selections.")
    st.stop()

active_slice_key: Tuple[Any, ...] = (
    source_label,
    upload_digest,
    str(start_filter),
    str(end_filter),
    tuple(selected_airlines),
    tuple(selected_origins),
    tuple(selected_destinations),
    status_filter,
    len(filtered_df),
)


# -----------------------------------------------------------------------------
# Main Header & Provenance Banner
# -----------------------------------------------------------------------------
st.title("Aviation Operations Analytics Dashboard")

if is_synthetic_mode:
    st.warning(
        "All metrics and charts below are computed on synthetically generated demonstration flight records. "
        "These numbers are designed to test analytics logic and dashboard interactions and do **not** "
        "represent real-world airline operations or actual carrier performance.",
        title="Synthetic demonstration mode active",
        icon=":material/science:",
    )
else:
    st.success(
        f"Displaying flight operations records from **{source_label}**.",
        title="Actual aviation dataset active",
        icon=":material/verified:",
    )


# -----------------------------------------------------------------------------
# Executive KPI Ribbon & Metric Cards
# -----------------------------------------------------------------------------
kpis = calculate_overall_kpis(filtered_df)

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric(
    "Total Flights",
    f"{kpis['total_flights']:,}",
    delta=f"{kpis['completed_flights']:,} operated",
    delta_color="off",
    delta_arrow="off",
    border=True,
    height="stretch",
)
c2.metric(
    "On-Time Arrival %",
    f"{kpis['ontime_rate_pct']:.1f}%",
    delta="FAA <= 15 min rule",
    delta_color="off",
    delta_arrow="off",
    border=True,
    height="stretch",
)
c3.metric(
    "Avg Arrival Delay",
    f"{kpis['avg_arrival_delay_min']:.1f} min",
    delta=f"Median: {kpis['median_arrival_delay_min']:.1f} min",
    delta_color="off",
    delta_arrow="off",
    border=True,
    height="stretch",
)
c4.metric(
    "Avg Departure Delay",
    f"{kpis['avg_departure_delay_min']:.1f} min",
    delta="Gate pushback mean",
    delta_color="off",
    delta_arrow="off",
    border=True,
    height="stretch",
)
c5.metric(
    "Cancellation Rate",
    f"{kpis['cancellation_rate_pct']:.1f}%",
    delta=f"{kpis['cancelled_flights']:,} cancelled",
    delta_color="off",
    delta_arrow="off",
    border=True,
    height="stretch",
)
c6.metric(
    "Severe Delay Rate",
    f"{kpis['severe_delay_rate_pct']:.1f}%",
    delta="> 60 min delay",
    delta_color="off",
    delta_arrow="off",
    border=True,
    height="stretch",
)

methodology_exp = st.expander(
    "KPI methodology, denominators & missing delay treatment",
    icon=":material/info:",
    on_change="rerun",
)
if methodology_exp.open:
    with methodology_exp:
        st.markdown(
            """
            **Executive KPI Definitions & Rigorous Denominator Treatment**

            - **Total Scheduled Flights:** All unique flight records meeting filter criteria ($N$).
            - **Cancellation Rate (%):** `(Cancelled Flights / Total Flights) * 100`.
            - **Cancelled Flight Delay Handling:** Cancelled flights never operated. Their departure and arrival delays are strictly treated as `NaN` and **never** imputed as 0 minutes (which would improperly bias average delays downwards).
            - **Average Arrival / Departure Delays:** Evaluated strictly over *completed flights with reported delay values*:
            """
        )
        st.latex(r"\text{Avg Delay} = \frac{\sum \text{Delay Minutes}}{\text{Count of Completed Flights with Valid Delay Record}}")
        st.markdown(
            """
            - **FAA On-Time Arrival Standard (A14):** Percentage of flights arriving within 15 minutes of scheduled gate arrival time. The denominator strictly represents completed flights with non-null arrival records.
            - **Missing Delay Treatment:** Operated flights with unrecorded delays are tracked in the Data Quality tab and excluded from delay means rather than fabricated.
            """
        )


# -----------------------------------------------------------------------------
# Main Navigation Tabs
# -----------------------------------------------------------------------------
tab_overview, tab_delays, tab_airlines, tab_routes, tab_sql, tab_quality = st.tabs(
    [
        ":material/analytics: Executive Overview",
        ":material/schedule: Delay & Bottlenecks",
        ":material/flight: Airline Performance",
        ":material/route: Route Operations",
        ":material/terminal: SQL Analytics Studio",
        ":material/fact_check: Data Quality & Schema",
    ],
    key="main_tabs",
    on_change="rerun",
)


# -----------------------------------------------------------------------------
# TAB 1: Executive Overview
# -----------------------------------------------------------------------------
if tab_overview.open:
    with tab_overview:
        st.subheader("Monthly Trends & Operational Volume")

        monthly_df = calculate_temporal_trends(filtered_df)

        if not monthly_df.empty:
            col_m1, col_m2 = st.columns(2)
            with col_m1:
                fig_vol = px.bar(
                    monthly_df,
                    x="month",
                    y="flight_volume",
                    text="flight_volume",
                    title="Monthly Scheduled Flight Volume",
                    labels={"month": "Month", "flight_volume": "Total Flights"},
                    color_discrete_sequence=["#0284C7"],
                )
                fig_vol.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
                fig_vol.update_layout(margin=dict(t=40, b=20, l=20, r=20), height=360)
                st.plotly_chart(fig_vol, width="stretch", alt="Bar chart of monthly scheduled flight volume")

            with col_m2:
                fig_trend = go.Figure()
                fig_trend.add_trace(
                    go.Scatter(
                        x=monthly_df["month"],
                        y=monthly_df["avg_arr_delay"],
                        mode="lines+markers",
                        name="Avg Arrival Delay (min)",
                        line=dict(color="#EF4444", width=2.5),
                    )
                )
                fig_trend.add_trace(
                    go.Scatter(
                        x=monthly_df["month"],
                        y=monthly_df["avg_dep_delay"],
                        mode="lines+markers",
                        name="Avg Departure Delay (min)",
                        line=dict(color="#F59E0B", width=2, dash="dash"),
                    )
                )
                fig_trend.update_layout(
                    title="Monthly Average Delays (Departure vs Arrival)",
                    xaxis_title="Month",
                    yaxis_title="Delay (minutes)",
                    margin=dict(t=40, b=20, l=20, r=20),
                    height=360,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                )
                st.plotly_chart(fig_trend, width="stretch", alt="Line chart comparing monthly departure and arrival delays")

        col_sub1, col_sub2 = st.columns(2)
        with col_sub1:
            st.subheader("Carrier Volume Share")
            airline_counts = filtered_df["airline"].value_counts().reset_index()
            airline_counts.columns = ["airline", "flights"]
            fig_carrier_pie = px.pie(
                airline_counts.head(8),
                names="airline",
                values="flights",
                hole=0.45,
                title="Flight Volume Distribution (Top Carriers)",
                color_discrete_sequence=px.colors.qualitative.Prism,
            )
            fig_carrier_pie.update_layout(margin=dict(t=40, b=20, l=20, r=20), height=350)
            st.plotly_chart(fig_carrier_pie, width="stretch", alt="Donut chart of flight volume share across top airlines")

        with col_sub2:
            st.subheader("Top Busiest Origin Airports")
            top_origins = filtered_df["origin"].value_counts().head(10).reset_index()
            top_origins.columns = ["origin", "departures"]
            fig_origins = px.bar(
                top_origins,
                x="departures",
                y="origin",
                orientation="h",
                title="Top 10 Origin Airports by Departure Count",
                color="departures",
                color_continuous_scale="Blues",
            )
            fig_origins.update_layout(
                yaxis=dict(autorange="reversed"),
                margin=dict(t=40, b=20, l=20, r=20),
                height=350,
            )
            st.plotly_chart(fig_origins, width="stretch", alt="Horizontal bar chart of top 10 origin airports by departures")


# -----------------------------------------------------------------------------
# TAB 2: Delay & Bottleneck Analysis
# -----------------------------------------------------------------------------
if tab_delays.open:
    with tab_delays:
        st.subheader("Arrival Delay Distribution & Categorical Breakdown")

        col_d1, col_d2 = st.columns(2)
        operated_df = filtered_df[filtered_df["cancelled"] == 0]
        valid_delays = operated_df["arrival_delay_min"].dropna()

        with col_d1:
            clipped_delays = valid_delays.clip(-30, 180)
            fig_hist = px.histogram(
                clipped_delays,
                nbins=45,
                title="Arrival Delay Distribution (Clipped -30m to +180m)",
                labels={"value": "Arrival Delay (minutes)"},
                color_discrete_sequence=["#3B82F6"],
            )
            fig_hist.add_vline(
                x=15, line_width=2, line_dash="dash", line_color="red", annotation_text="FAA 15m Threshold"
            )
            fig_hist.update_layout(margin=dict(t=40, b=20, l=20, r=20), height=350, showlegend=False)
            st.plotly_chart(fig_hist, width="stretch", alt="Histogram of arrival delays with 15-minute FAA threshold")

        with col_d2:
            cat_counts = filtered_df["delay_category"].value_counts().reset_index()
            cat_counts.columns = ["Category", "Flights"]
            fig_cats = px.pie(
                cat_counts,
                names="Category",
                values="Flights",
                title="Flight Delay Severity Breakdown",
                hole=0.4,
                color="Category",
                color_discrete_map={
                    "Early / On-Schedule": "#10B981",
                    "Minor Delay (1-15m)": "#38BDF8",
                    "Moderate Delay (16-45m)": "#FBBF24",
                    "Significant Delay (46-90m)": "#F97316",
                    "Severe Delay (>90m)": "#EF4444",
                    "Cancelled": "#6B7280",
                },
            )
            fig_cats.update_layout(margin=dict(t=40, b=20, l=20, r=20), height=350)
            st.plotly_chart(fig_cats, width="stretch", alt="Donut chart of flight delay severity categories")

        st.markdown("---")
        st.subheader("Airport Operational Bottlenecks")

        orig_bottlenecks, dest_bottlenecks = calculate_airport_bottlenecks(filtered_df, min_flights=15)

        col_b1, col_b2 = st.columns(2)
        with col_b1:
            if not orig_bottlenecks.empty:
                fig_orig_bot = px.bar(
                    orig_bottlenecks.head(10),
                    x="origin",
                    y="avg_departure_delay_min",
                    text="avg_departure_delay_min",
                    title="Top 10 Origin Airports with Worst Average Departure Delays (min)",
                    labels={"avg_departure_delay_min": "Avg Departure Delay (min)", "origin": "Airport"},
                    color="avg_departure_delay_min",
                    color_continuous_scale="Reds",
                )
                fig_orig_bot.update_traces(texttemplate="%{text:.1f}m", textposition="outside")
                fig_orig_bot.update_layout(margin=dict(t=40, b=20, l=20, r=20), height=360)
                st.plotly_chart(fig_orig_bot, width="stretch", alt="Bar chart of worst origin airport departure delays")
            else:
                st.info("Not enough flights to calculate origin airport bottlenecks.")

        with col_b2:
            if not dest_bottlenecks.empty:
                fig_dest_bot = px.bar(
                    dest_bottlenecks.head(10),
                    x="destination",
                    y="avg_arrival_delay_min",
                    text="avg_arrival_delay_min",
                    title="Top 10 Destination Airports with Worst Average Arrival Delays (min)",
                    labels={"avg_arrival_delay_min": "Avg Arrival Delay (min)", "destination": "Airport"},
                    color="avg_arrival_delay_min",
                    color_continuous_scale="Oranges",
                )
                fig_dest_bot.update_traces(texttemplate="%{text:.1f}m", textposition="outside")
                fig_dest_bot.update_layout(margin=dict(t=40, b=20, l=20, r=20), height=360)
                st.plotly_chart(fig_dest_bot, width="stretch", alt="Bar chart of worst destination airport arrival delays")
            else:
                st.info("Not enough flights to calculate destination airport bottlenecks.")

        st.markdown("---")
        st.subheader("Diurnal Delay Curve: Delays Across Scheduled Departure Hours")
        hourly_df = calculate_hourly_patterns(filtered_df)
        if not hourly_df.empty:
            fig_hourly = go.Figure()
            fig_hourly.add_trace(
                go.Bar(
                    x=hourly_df["dep_hour"],
                    y=hourly_df["flights"],
                    name="Operated Flights",
                    opacity=0.35,
                    marker_color="#94A3B8",
                    yaxis="y2",
                )
            )
            fig_hourly.add_trace(
                go.Scatter(
                    x=hourly_df["dep_hour"],
                    y=hourly_df["avg_departure_delay_min"],
                    name="Avg Departure Delay (min)",
                    mode="lines+markers",
                    line=dict(color="#EF4444", width=3),
                )
            )
            fig_hourly.add_trace(
                go.Scatter(
                    x=hourly_df["dep_hour"],
                    y=hourly_df["avg_arrival_delay_min"],
                    name="Avg Arrival Delay (min)",
                    mode="lines+markers",
                    line=dict(color="#0284C7", width=2.5, dash="dash"),
                )
            )
            fig_hourly.update_layout(
                title="Flight Volume vs Average Delay by Departure Hour (Local Time)",
                xaxis=dict(title="Scheduled Hour of Day (0 - 23)", dtick=1),
                yaxis=dict(title="Average Delay (min)"),
                yaxis2=dict(title="Flight Count", overlaying="y", side="right", showgrid=False),
                height=380,
                margin=dict(t=40, b=20, l=20, r=20),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_hourly, width="stretch", alt="Dual-axis diurnal delay curve by departure hour")


# -----------------------------------------------------------------------------
# TAB 3: Airline Performance
# -----------------------------------------------------------------------------
if tab_airlines.open:
    with tab_airlines:
        st.subheader("Carrier Performance Benchmarking")

        airline_perf = calculate_airline_performance(filtered_df)

        if not airline_perf.empty:
            st.dataframe(
                airline_perf.rename(
                    columns={
                        "airline": "Airline",
                        "total_flights": "Scheduled Flights",
                        "completed_flights": "Operated Flights",
                        "cancelled_flights": "Cancelled Flights",
                        "cancellation_rate_pct": "Cancellation Rate (%)",
                        "ontime_rate_pct": "On-Time Arrival Rate (%)",
                        "avg_departure_delay_min": "Avg Dep Delay (m)",
                        "avg_arrival_delay_min": "Avg Arr Delay (m)",
                        "severe_delay_rate_pct": "Severe Delay (>60m) Rate (%)",
                    }
                ),
                width="stretch",
                hide_index=True,
                alt="Carrier performance benchmarking leaderboard",
            )

            col_a1, col_a2 = st.columns(2)
            with col_a1:
                fig_ontime = px.bar(
                    airline_perf,
                    x="ontime_rate_pct",
                    y="airline",
                    orientation="h",
                    text="ontime_rate_pct",
                    title="On-Time Arrival Rate (%) by Airline",
                    color="ontime_rate_pct",
                    color_continuous_scale="Teal",
                )
                fig_ontime.add_vline(
                    x=80.0, line_dash="dash", line_color="orange", annotation_text="80% Industry Benchmark"
                )
                fig_ontime.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
                fig_ontime.update_layout(yaxis=dict(autorange="reversed"), margin=dict(t=40, b=20, l=20, r=20), height=400)
                st.plotly_chart(fig_ontime, width="stretch", alt="Horizontal bar chart of on-time arrival rate by airline")

            with col_a2:
                fig_cancels = px.bar(
                    airline_perf.sort_values(by="cancellation_rate_pct", ascending=False),
                    x="cancellation_rate_pct",
                    y="airline",
                    orientation="h",
                    text="cancellation_rate_pct",
                    title="Cancellation Rate (%) by Airline",
                    color="cancellation_rate_pct",
                    color_continuous_scale="Reds",
                )
                fig_cancels.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
                fig_cancels.update_layout(yaxis=dict(autorange="reversed"), margin=dict(t=40, b=20, l=20, r=20), height=400)
                st.plotly_chart(fig_cancels, width="stretch", alt="Horizontal bar chart of cancellation rate by airline")

        st.markdown("---")
        st.subheader("Root Cause Delay Attribution (US DOT Categories)")
        st.caption(
            "Decomposition of delay minutes across Carrier, Weather, National Air System (ATC), Security, and Late Aircraft."
        )

        attribution_df = calculate_delay_attribution(filtered_df)
        if not attribution_df.empty:
            col_att1, col_att2 = st.columns([1, 1.2])
            with col_att1:
                st.dataframe(
                    attribution_df,
                    width="stretch",
                    hide_index=True,
                    alt="Delay attribution breakdown table",
                )
            with col_att2:
                fig_att = px.pie(
                    attribution_df,
                    names="Delay Cause",
                    values="Total Delay Minutes",
                    hole=0.45,
                    title="Share of Total Delay Minutes by Cause",
                    color_discrete_sequence=px.colors.qualitative.Pastel,
                )
                fig_att.update_layout(margin=dict(t=40, b=20, l=20, r=20), height=320)
                st.plotly_chart(fig_att, width="stretch", alt="Donut chart of total delay minutes by root cause")
        else:
            st.info("Delay cause decomposition columns not available in the current dataset slice.")


# -----------------------------------------------------------------------------
# TAB 4: Route Operations
# -----------------------------------------------------------------------------
if tab_routes.open:
    with tab_routes:
        st.subheader("Route-Level Operations (Origin -> Destination)")

        min_route_flights = st.slider(
            "Minimum flight volume threshold for route ranking:",
            min_value=5,
            max_value=100,
            value=15,
            step=5,
            key="min_route_flights",
        )
        routes_df = calculate_route_performance(filtered_df, min_flights=min_route_flights)

        if not routes_df.empty:
            col_r1, col_r2 = st.columns(2)
            with col_r1:
                st.markdown("##### Top 10 Most Delayed Routes")
                worst_routes = routes_df.sort_values(by="avg_arrival_delay_min", ascending=False).head(10)
                st.dataframe(
                    worst_routes[
                        ["origin", "destination", "total_flights", "avg_arrival_delay_min", "ontime_rate_pct", "distance_miles"]
                    ].rename(
                        columns={
                            "origin": "Origin",
                            "destination": "Dest",
                            "total_flights": "Flights",
                            "avg_arrival_delay_min": "Avg Arr Delay (m)",
                            "ontime_rate_pct": "On-Time %",
                            "distance_miles": "Distance (mi)",
                        }
                    ),
                    width="stretch",
                    hide_index=True,
                    alt="Top 10 most delayed routes",
                )

            with col_r2:
                st.markdown("##### Top 10 Most Reliable Routes (Highest On-Time %)")
                best_routes = routes_df.sort_values(by=["ontime_rate_pct", "total_flights"], ascending=[False, False]).head(
                    10
                )
                st.dataframe(
                    best_routes[
                        ["origin", "destination", "total_flights", "avg_arrival_delay_min", "ontime_rate_pct", "distance_miles"]
                    ].rename(
                        columns={
                            "origin": "Origin",
                            "destination": "Dest",
                            "total_flights": "Flights",
                            "avg_arrival_delay_min": "Avg Arr Delay (m)",
                            "ontime_rate_pct": "On-Time %",
                            "distance_miles": "Distance (mi)",
                        }
                    ),
                    width="stretch",
                    hide_index=True,
                    alt="Top 10 most reliable routes",
                )

            st.markdown("---")
            st.subheader("Flight Distance vs Average Arrival Delay")
            fig_dist = px.scatter(
                routes_df,
                x="distance_miles",
                y="avg_arrival_delay_min",
                size="total_flights",
                hover_name="origin",
                hover_data=["destination", "ontime_rate_pct"],
                title="Route Distance (Miles) vs Average Arrival Delay (Minutes)",
                labels={"distance_miles": "Great-Circle Distance (miles)", "avg_arrival_delay_min": "Avg Arrival Delay (min)"},
                color="ontime_rate_pct",
                color_continuous_scale="Viridis",
            )
            fig_dist.update_layout(height=400, margin=dict(t=40, b=20, l=20, r=20))
            st.plotly_chart(fig_dist, width="stretch", alt="Scatter plot of route distance versus average arrival delay")
        else:
            st.info("No routes met the minimum flight threshold. Lower the threshold slider above.")


# -----------------------------------------------------------------------------
# TAB 5: SQL Analytics Studio
# -----------------------------------------------------------------------------
if tab_sql.open:
    with tab_sql:
        st.subheader("Embedded SQLite Analytics Engine")
        st.markdown(
            "Execute analytical queries directly against an indexed, in-memory SQLite table `flights` "
            "reflecting your active filters. Select a pre-configured query or compose custom SQL below."
        )

        sqlite_con = get_sqlite_connection(active_slice_key, filtered_df)

        PRESET_QUERIES = {
            "1. Executive Operational KPI Summary": (
                "SELECT COUNT(*) AS total_flights,\n"
                "       SUM(CASE WHEN cancelled = 0 THEN 1 ELSE 0 END) AS operated_flights,\n"
                "       SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS cancelled_flights,\n"
                "       ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct,\n"
                "       ROUND(AVG(CASE WHEN cancelled = 0 THEN departure_delay_min END), 2) AS avg_dep_delay_min,\n"
                "       ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arr_delay_min,\n"
                "       ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) /\n"
                "             NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_arrival_rate_pct\n"
                "FROM flights;"
            ),
            "2. Monthly Volume & Delay Trends": (
                "SELECT strftime('%Y-%m', flight_date) AS flight_month,\n"
                "       COUNT(*) AS total_flights,\n"
                "       ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct,\n"
                "       ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arr_delay_min,\n"
                "       ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) /\n"
                "             NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_pct\n"
                "FROM flights\n"
                "GROUP BY flight_month\n"
                "ORDER BY flight_month ASC;"
            ),
            "3. Carrier On-Time Performance Ranking": (
                "SELECT airline,\n"
                "       COUNT(*) AS total_flights,\n"
                "       ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arrival_delay_min,\n"
                "       ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) /\n"
                "             NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_pct\n"
                "FROM flights\n"
                "GROUP BY airline\n"
                "HAVING COUNT(*) >= 25\n"
                "ORDER BY ontime_pct DESC;"
            ),
            "4. Carrier Cancellation Risk Ranking": (
                "SELECT airline,\n"
                "       COUNT(*) AS total_flights,\n"
                "       SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS cancelled_flights,\n"
                "       ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct\n"
                "FROM flights\n"
                "GROUP BY airline\n"
                "HAVING COUNT(*) >= 25\n"
                "ORDER BY cancellation_rate_pct DESC;"
            ),
            "5. Top 10 Origin Airport Bottlenecks": (
                "SELECT origin,\n"
                "       COUNT(*) AS departures,\n"
                "       ROUND(AVG(departure_delay_min), 2) AS avg_dep_delay_min,\n"
                "       ROUND(100.0 * SUM(CASE WHEN departure_delay_min > 15 THEN 1 ELSE 0 END) / COUNT(*), 2) AS delayed_dep_rate_pct\n"
                "FROM flights\n"
                "WHERE cancelled = 0\n"
                "GROUP BY origin\n"
                "HAVING COUNT(*) >= 20\n"
                "ORDER BY avg_dep_delay_min DESC\n"
                "LIMIT 10;"
            ),
            "6. Rolling 7-Day Moving Average (Window Function)": (
                "WITH daily_counts AS (\n"
                "    SELECT flight_date, COUNT(*) AS daily_flights,\n"
                "           ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS daily_delay\n"
                "    FROM flights\n"
                "    GROUP BY flight_date\n"
                ")\n"
                "SELECT flight_date, daily_flights,\n"
                "       ROUND(AVG(daily_flights) OVER (ORDER BY flight_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS moving_avg_flights_7d,\n"
                "       daily_delay,\n"
                "       ROUND(AVG(daily_delay) OVER (ORDER BY flight_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS moving_avg_delay_7d\n"
                "FROM daily_counts\n"
                "ORDER BY flight_date ASC\n"
                "LIMIT 30;"
            ),
        }

        def sync_preset_sql() -> None:
            chosen = st.session_state["selected_preset_query"]
            st.session_state["sql_query_editor"] = PRESET_QUERIES[chosen]

        st.session_state.setdefault("sql_query_editor", next(iter(PRESET_QUERIES.values())))

        st.selectbox(
            "Choose a pre-configured business query:",
            options=list(PRESET_QUERIES.keys()),
            key="selected_preset_query",
            on_change=sync_preset_sql,
        )

        sql_input = st.text_area("SQL query editor:", height=180, key="sql_query_editor")

        execute_clicked = st.button("Execute query", type="primary", icon=":material/play_arrow:", key="execute_sql_btn")

        if execute_clicked or sql_input:
            res_df, err_msg, exec_ms = run_sql_query(sql_input, sqlite_con)
            if err_msg:
                st.error(f"SQL syntax / execution error: {err_msg}")
            elif res_df is not None:
                st.success(f"Query returned {len(res_df):,} rows in {exec_ms:.2f} ms.")
                st.dataframe(res_df, width="stretch", hide_index=True, alt="SQL query result table")

                csv_data = res_df.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "Download query results (CSV)",
                    data=csv_data,
                    file_name="sql_query_result.csv",
                    mime="text/csv",
                    icon=":material/download:",
                )


# -----------------------------------------------------------------------------
# TAB 6: Data Quality & Schema
# -----------------------------------------------------------------------------
if tab_quality.open:
    with tab_quality:
        st.subheader("Data Architecture, Schema & Quality Governance")

        quality_report = get_data_quality_report(filtered_df, data_audit)

        st.markdown("##### Data Quality Summary")
        q_summary = quality_report["summary"]

        col_q1, col_q2, col_q3, col_q4 = st.columns(4)
        col_q1.metric("Clean Records Active", f"{q_summary['Total Cleaned Records']:,}", border=True, height="stretch")
        col_q2.metric("Duplicates Dropped", f"{q_summary['Duplicate Records Removed']:,}", border=True, height="stretch")
        col_q3.metric(
            "Core Completeness Score", f"{q_summary['Overall Core Completeness (%)']}%", border=True, height="stretch"
        )
        col_q4.metric(
            "Synthetic Provenance Flag",
            "YES (DEMO)" if q_summary["Is Synthetic Demonstration Data"] else "NO (REAL)",
            border=True,
            height="stretch",
        )

        st.markdown("---")
        st.subheader("Column Level Completeness Diagnostics")
        st.dataframe(
            quality_report["column_diagnostics"],
            width="stretch",
            hide_index=True,
            alt="Column-level completeness diagnostics",
        )

        st.markdown("---")
        st.subheader("Formal Flight Data Schema Specification")
        schema_df = pd.DataFrame(SCHEMA_DOCUMENTATION)
        st.dataframe(
            schema_df.rename(
                columns={
                    "column": "Column Name",
                    "data_type": "Data Type",
                    "required": "Required",
                    "description": "Description",
                    "validation_rule": "Validation Rule",
                }
            ),
            width="stretch",
            hide_index=True,
            alt="Canonical flight data schema specification",
        )

        st.markdown("---")
        st.subheader("Raw Data Explorer (First 200 Filtered Rows)")
        st.dataframe(
            filtered_df.head(200),
            width="stretch",
            hide_index=True,
            alt="Sample of first 200 filtered flight records",
        )

        st.markdown("---")
        st.subheader("Export Center")
        col_exp1, col_exp2, col_exp3, col_exp4 = st.columns(4)

        with col_exp1:
            st.download_button(
                "Download filtered data (CSV)",
                data=filtered_df.to_csv(index=False).encode("utf-8"),
                file_name="filtered_aviation_data.csv",
                mime="text/csv",
                icon=":material/download:",
                width="stretch",
            )
        with col_exp2:
            st.download_button(
                "Download master dataset (CSV)",
                data=df_cleaned.head(50000).to_csv(index=False).encode("utf-8"),
                file_name="master_cleaned_flights.csv",
                mime="text/csv",
                icon=":material/download:",
                width="stretch",
            )
        with col_exp3:
            st.download_button(
                "Download SQLite DB (.db)",
                data=build_sqlite_download_bytes(active_slice_key, filtered_df),
                file_name="aviation.db",
                mime="application/x-sqlite3",
                icon=":material/database:",
                width="stretch",
            )
        with col_exp4:
            if st.button(
                "Persist SQLite DB locally",
                icon=":material/save:",
                width="stretch",
                key="persist_sqlite_btn",
            ):
                try:
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    db_file_path = DATA_DIR / "aviation.db"
                    con = init_sqlite_database(filtered_df, db_path=str(db_file_path))
                    con.close()
                    st.success(f"Persisted {len(filtered_df):,} records to `{db_file_path}` table `flights`.")
                except OSError as e:
                    st.error(f"Could not write to local filesystem (use Download SQLite DB instead): {e}")
