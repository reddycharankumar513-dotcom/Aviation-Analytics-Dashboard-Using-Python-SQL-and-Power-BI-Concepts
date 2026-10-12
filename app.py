import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from pathlib import Path
import sqlite3

st.set_page_config(page_title="Aviation Analytics Dashboard", layout="wide")
st.title("Aviation Operations Analytics")
st.caption("Portfolio dashboard using historical or demonstration flight records. Not a live operational system.")
DATA_PATH = Path("data/flights.csv")

def demo_data(n=2500, seed=11):
    rng = np.random.default_rng(seed)
    airlines = ["Airline A", "Airline B", "Airline C", "Airline D"]
    airports = ["Airport BLR", "Airport DEL", "Airport HYD", "Airport BOM", "Airport MAA"]
    dates = pd.date_range("2025-01-01", periods=365, freq="D")
    dep_delay = np.maximum(-15, rng.normal(12, 28, n)).round(0)
    arr_delay = (dep_delay + rng.normal(3, 12, n)).round(0)
    cancelled = rng.choice([0, 1], n, p=[0.97, 0.03])
    df = pd.DataFrame({
        "flight_date": rng.choice(dates, n),
        "airline": rng.choice(airlines, n),
        "origin": rng.choice(airports, n),
        "destination": rng.choice(airports, n),
        "departure_delay_min": dep_delay,
        "arrival_delay_min": arr_delay,
        "cancelled": cancelled
    })
    df.loc[df["cancelled"] == 1, ["departure_delay_min", "arrival_delay_min"]] = np.nan
    return df

@st.cache_data
def load_data():
    if DATA_PATH.exists():
        d = pd.read_csv(DATA_PATH)
        if {"flight_date","airline","origin","destination","departure_delay_min","arrival_delay_min","cancelled"}.issubset(d.columns):
            return d, "CSV file"
    return demo_data(), "generated demonstration data"

df, source = load_data()
st.info(f"Data source: {source}. Upload/replace data/flights.csv to use your own data.")
df["flight_date"] = pd.to_datetime(df["flight_date"], errors="coerce")
for col in ["departure_delay_min", "arrival_delay_min", "cancelled"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
df = df.dropna(subset=["flight_date", "airline", "origin", "destination"])
df["cancelled"] = df["cancelled"].fillna(0).astype(int)
df["month"] = df["flight_date"].dt.to_period("M").astype(str)
df["on_time"] = (df["arrival_delay_min"].fillna(0) <= 15) & (df["cancelled"] == 0)

airline_options = sorted(df["airline"].dropna().unique().tolist())
selected = st.multiselect("Filter airlines", airline_options, default=airline_options)
filtered = df[df["airline"].isin(selected)].copy()
if filtered.empty:
    st.warning("Select at least one airline to view results.")
    st.stop()

total = len(filtered)
cancel_rate = filtered["cancelled"].mean() * 100
avg_dep = filtered["departure_delay_min"].mean()
avg_arr = filtered["arrival_delay_min"].mean()
ontime_rate = filtered["on_time"].mean() * 100
a,b,c,d = st.columns(4)
a.metric("Flights", f"{total:,}")
b.metric("Cancellation rate", f"{cancel_rate:.1f}%")
c.metric("Avg departure delay", "N/A" if pd.isna(avg_dep) else f"{avg_dep:.1f} min")
d.metric("On-time arrival rate", f"{ontime_rate:.1f}%")

left, right = st.columns(2)
with left:
    monthly = filtered.groupby("month", as_index=False).agg(
        flights=("month","size"),
        avg_arrival_delay=("arrival_delay_min","mean")
    )
    st.plotly_chart(px.line(monthly, x="month", y="flights", markers=True, title="Monthly flight volume"), use_container_width=True)
with right:
    airline_perf = filtered.groupby("airline", as_index=False).agg(
        avg_delay=("arrival_delay_min","mean"),
        cancellation_rate=("cancelled","mean")
    )
    airline_perf["cancellation_rate"] *= 100
    st.plotly_chart(px.bar(airline_perf, x="airline", y="avg_delay", title="Average arrival delay by airline"), use_container_width=True)

st.plotly_chart(px.bar(filtered.groupby("origin", as_index=False).agg(
    avg_departure_delay=("departure_delay_min","mean")
), x="origin", y="avg_departure_delay", title="Average departure delay by origin airport"), use_container_width=True)

st.subheader("Data quality")
q1, q2, q3 = st.columns(3)
q1.metric("Missing arrival delays", int(filtered["arrival_delay_min"].isna().sum()))
q2.metric("Duplicate rows", int(filtered.duplicated().sum()))
q3.metric("Rows after filters", len(filtered))

st.subheader("Sample records")
st.dataframe(filtered.head(100), use_container_width=True)

st.subheader("Export filtered data")
st.download_button("Download filtered CSV", filtered.drop(columns=["month","on_time"], errors="ignore").to_csv(index=False).encode("utf-8"),
                   file_name="filtered_flights.csv", mime="text/csv")

st.subheader("Optional: create a SQLite database")
if st.button("Create / refresh data/aviation.db"):
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect("data/aviation.db") as con:
        filtered.to_sql("flights", con, if_exists="replace", index=False)
    st.success("Created data/aviation.db with table `flights`.")
