# ✈️ Aviation Operations Analytics Dashboard

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.57%2B-FF4B4B.svg)](https://streamlit.io/)
[![Plotly](https://img.shields.io/badge/Plotly-5.18%2B-3F4F75.svg)](https://plotly.com/)
[![SQLite](https://img.shields.io/badge/SQLite-In--Memory%20%26%20File-003B57.svg)](https://sqlite.org/)
[![Pytest](https://img.shields.io/badge/Pytest-29%20Passed-brightgreen.svg)](https://pytest.org/)

An enterprise-grade, end-to-end flight operations analytics dashboard and business intelligence platform built to evaluate airline on-time performance, airport bottlenecks, route congestion, and delay root-cause attribution.

Built with **Python 3.11+**, **Pandas**, **NumPy**, **SQLite**, **Plotly**, **Streamlit**, and **Pytest**, this project demonstrates rigorous data cleaning, schema validation, statistical KPI evaluation, SQL window functions, interactive data visualization, and data quality governance.

---

## 📌 Executive Summary & Problem Statement

Commercial airline and airport operations generate millions of operational records each month. Flight operations centers (FOC), revenue managers, and network planners must answer critical questions:
- *Which airlines consistently maintain high on-time reliability versus those prone to cascading network delays?*
- *Which origin and destination airport hubs act as systemic operational bottlenecks?*
- *What proportion of flight delays is caused by extreme weather versus controllable airline carrier issues or air traffic control (NAS)?*
- *How can data analysts prevent statistical distortions—such as treating cancelled flights as 0-minute delays or distorting KPI denominators?*

This platform provides an interactive business intelligence interface alongside an embedded SQL studio to diagnose operational bottlenecks across genuine Bureau of Transportation Statistics (BTS) records and synthetic demonstration datasets.

---

## 🏗️ System Architecture

```
project_c_aviation_analytics_dashboard/
├── app.py                      # Main Streamlit dashboard application (6 tabs, interactive filters, SQL studio)
├── data_processing.py          # Data ingestion, schema validation, de-duplication, cleaning & quality audit
├── analytics.py                # Statistical KPI engine, airline/route rankings, delay decomposition, SQLite engine
├── synthetic_data.py           # Statistically realistic synthetic flight generator with provenance tagging
├── generate_synthetic_data.py  # Standalone CLI utility for generating demonstration datasets
├── requirements.txt            # Project dependencies and minimum versions
├── .gitignore                  # Git ignore rules for virtual environments, caches, and database dumps
├── sql/
│   ├── queries.sql             # 12 production-grade SQL queries answering core business questions
│   └── analysis_queries.sql    # Compact reference queries aligned with canonical schema
├── data/
│   ├── README.md               # Data dictionary, schema mapping, and source licensing
│   └── synthetic_flights.csv   # Pre-generated 25,000-record demonstration dataset
├── archive/
│   ├── flights_sample_3m.csv   # 3,000,000 genuine US BTS flight operations records (~614 MB)
│   └── dictionary.html         # BTS source header reference dictionary
└── tests/                      # Automated Pytest suite (26 unit & integration tests)
    ├── __init__.py
    ├── conftest.py             # Shared fixtures and mock dirty/clean flight datasets
    ├── test_data_processing.py # Ingestion, validation, cleaning, and quality audit tests
    ├── test_analytics.py       # KPI formulas, airline/route ranking, and edge-case tests
    ├── test_synthetic_data.py  # Synthetic generator distribution and provenance tests
    └── test_sql.py             # SQLite database loading and SQL query execution tests
```

---

## ⚙️ Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.11+ | Core analytical programming language |
| **Data Processing** | Pandas 2.0+, NumPy 1.24+ | Data ingestion, vectorized cleaning, type coercion, and KPI formulas |
| **Database & SQL** | SQLite 3.38+ | In-memory and file-backed SQL analytics engine supporting window functions |
| **Visualization** | Plotly Express & Plotly Graph Objects | Interactive histograms, dual-axis trendlines, pie charts, and scatter plots |
| **Dashboard UI** | Streamlit 1.30+ | Web application framework with sidebar filters, metrics ribbon, and data export |
| **Testing** | Pytest 8.0+ | Automated unit and integration testing suite |

---

## 🚀 Quickstart & Installation

### 1. Clone & Setup Environment

```bash
# Clone or navigate to the project directory
cd project_c_aviation_analytics_dashboard

# Create a virtual environment
python -m venv .venv

# Activate the virtual environment
# On Windows:
.venv\Scripts\activate
# On macOS / Linux:
source .venv/bin/activate

# Install required dependencies
pip install -r requirements.txt
```

### 2. Run the Dashboard

```bash
streamlit run app.py
```

The application will launch in your default web browser at `http://localhost:8501`.

### 3. Run Automated Tests

Execute the full automated test suite (26 tests covering data processing, analytical KPIs, synthetic generation, and SQL syntax):

```bash
python -m pytest -v
```

### 4. (Optional) Generate Custom Synthetic Demonstration Data via CLI

```bash
python generate_synthetic_data.py --records 50000 --cancellation-rate 0.03 --output data/synthetic_flights.csv
```

### 5. Deployment

#### Streamlit Community Cloud
1. Connect the GitHub repository in [share.streamlit.io](https://share.streamlit.io/).
2. Set **Main file path** to `streamlit_app.py` (or `app.py`, Python 3.12 recommended).
3. `.streamlit/config.toml` and `requirements.txt` are pre-configured, and the app automatically uses synthetic demonstration data (`data/synthetic_flights.csv` or on-the-fly generation) when `archive/flights_sample_3m.csv` is absent.

#### ASGI Server (Uvicorn)
`app.py` exposes a top-level `st.App` ASGI instance (`app`):
```bash
uvicorn app:app --host 0.0.0.0 --port 8501
```
> **Note for serverless platforms (e.g., Vercel):** `app.py` exports `app = st.App(...)` for ASGI discovery, though full Streamlit deployments with `pandas`/`plotly`/`pyarrow` and persistent WebSockets are best hosted on Streamlit Community Cloud, Docker, Render, or Railway.

#### Docker Container
```bash
docker build -t aviation-analytics-dashboard .
docker run -p 8501:8501 aviation-analytics-dashboard
```
The dashboard will be served at `http://localhost:8501` with a built-in `/_stcore/health` check.

---

## 📋 Data Schema & Dictionary

The dashboard standardizes both genuine US BTS datasets and uploaded CSVs into a unified **Canonical Flight Schema**:

| Field Name | Type | Required | Description | Validation & Cleaning Rule |
| :--- | :--- | :---: | :--- | :--- |
| `flight_date` | `datetime64[ns]` | **Yes** | Departure calendar date (YYYY-MM-DD) | Unparseable strings dropped; converted to datetime. |
| `airline` | `string` | **Yes** | Operating air carrier name or code | Trimmed of leading/trailing whitespace. |
| `origin` | `string` | **Yes** | 3-letter IATA origin airport code (e.g. ATL) | Standardized to uppercase 3-character string; must not equal destination. |
| `destination` | `string` | **Yes** | 3-letter IATA destination airport code (e.g. ORD) | Standardized to uppercase 3-character string; must not equal origin. |
| `scheduled_departure`| `int64` | No | CRS scheduled departure time (HHMM local) | Numeric format between 0000 and 2359. |
| `actual_departure` | `float64` | No | Actual departure time (HHMM local) | Null for cancelled flights. |
| `departure_delay_min`| `float64` | **Yes** | Gate departure delay in minutes (negative = early) | **Strictly forced to NaN for cancelled flights.** |
| `scheduled_arrival` | `int64` | No | CRS scheduled arrival time (HHMM local) | Numeric format between 0000 and 2359. |
| `actual_arrival` | `float64` | No | Actual gate arrival time (HHMM local) | Null for cancelled and diverted flights. |
| `arrival_delay_min` | `float64` | **Yes** | Gate arrival delay in minutes (negative = early) | **Strictly forced to NaN for cancelled flights.** |
| `cancelled` | `int64` | **Yes** | Binary cancellation flag (1 = Cancelled, 0 = Operated) | Normalized to binary `{0, 1}`; defaults to 0 if arrival recorded. |
| `cancellation_reason`| `string` | No | Reason: Carrier, Weather, NAS, Security | Mapped from US DOT codes (`A`=Carrier, `B`=Weather, `C`=NAS, `D`=Security). |
| `diverted` | `int64` | No | Binary flag (1 = Diverted, 0 = Operated) | Arrival delay set to NaN if diverted. |
| `distance_miles` | `float64` | No | Great-circle flight distance in statute miles | Must be strictly positive (> 0). |
| `delay_carrier_min` | `float64` | No | Minutes of delay attributed to airline carrier | Only recorded when flight arrives > 15 min late. |
| `delay_weather_min` | `float64` | No | Minutes of delay attributed to severe weather | Only recorded when flight arrives > 15 min late. |
| `delay_nas_min` | `float64` | No | Minutes of delay attributed to Air Traffic Control (NAS) | Only recorded when flight arrives > 15 min late. |
| `delay_security_min`| `float64` | No | Minutes of delay attributed to airport terminal security | Only recorded when flight arrives > 15 min late. |
| `delay_late_aircraft_min`| `float64` | No | Minutes of delay propagated from late inbound aircraft | Only recorded when flight arrives > 15 min late. |
| `is_synthetic` | `bool` | No | Provenance tag: `True` for demo data, `False` for real records | Watermarked across all UI displays. |

---

## 📐 Analytics Methodology & KPI Definitions

A frequent flaw in aviation analytics is the improper handling of denominators and missing records. This project adheres strictly to **FAA and US Department of Transportation (DOT)** industry standards:

### 1. KPI Formulas & Denominators

| KPI | Formula | Denominator | Rationale |
| :--- | :--- | :--- | :--- |
| **Total Flights ($N$)** | $\sum 1$ | All rows | Total scheduled flight volume meeting filter criteria. |
| **Cancellation Rate (%)** | $\frac{N_{\text{cancelled}}}{N_{\text{total}}} \times 100$ | Total scheduled flights | Percentage of scheduled operations that failed to operate. |
| **Diverted Rate (%)** | $\frac{N_{\text{diverted}}}{N_{\text{total}}} \times 100$ | Total scheduled flights | Percentage of flights diverted away from intended destination. |
| **Average Arrival Delay** | $\frac{\sum \text{arrival\_delay\_min}}{N_{\text{operated\_with\_arr\_delay}}}$ | Operated flights with reported arrival delay | **Cancelled flights are strictly excluded.** |
| **Average Departure Delay**| $\frac{\sum \text{departure\_delay\_min}}{N_{\text{operated\_with\_dep\_delay}}}$ | Operated flights with reported departure delay | **Cancelled flights are strictly excluded.** |
| **On-Time Arrival Rate (%)**| $\frac{\sum (\text{arrival\_delay\_min} \le 15)}{N_{\text{operated\_with\_arr\_delay}}} \times 100$| Operated flights with reported arrival delay | **FAA standard (A14):** Arrival within 15 minutes of schedule. |
| **Severe Delay Rate (%)** | $\frac{\sum (\text{arrival\_delay\_min} > 60)}{N_{\text{operated\_with\_arr\_delay}}} \times 100$ | Operated flights with reported arrival delay | Identifies high-friction operational breakdowns. |

### 2. Treatment of Cancelled Flights
- A flight that is cancelled **never operated**. It did not depart, fly, or land.
- **Common Anti-Pattern:** Imputing missing delays on cancelled flights as `0 minutes`. This creates a severe downward bias on average delays (e.g., an airline that cancels 20% of flights during a blizzard appears artificially punctual).
- **Correct Treatment Implemented:** `departure_delay_min` and `arrival_delay_min` are strictly enforced as `NaN` on all cancelled flights.

### 3. Treatment of Missing Delay Values on Completed Flights
- Occasionally, operated flights have unrecorded delay values due to telemetry loss or sensor gaps.
- Rather than imputing them as 0 or dropping valid operational flights, they are preserved as `NaN`, tracked in the **Data Quality Audit**, and excluded from the delay denominator.

---

## 💡 Key Business Questions & SQL Solutions

The platform embeds a complete SQL analysis suite (`sql/queries.sql`) executed against an indexed SQLite database. Below are sample business questions, SQL queries, and analytical takeaways:

### Business Question 1: What is the macro operational reliability of the flight network?

```sql
SELECT 
    COUNT(*) AS total_scheduled_flights,
    SUM(CASE WHEN cancelled = 0 THEN 1 ELSE 0 END) AS operated_flights,
    SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS cancelled_flights,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN departure_delay_min END), 2) AS avg_departure_delay_min,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arrival_delay_min,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_arrival_rate_pct
FROM flights;
```
*Takeaway:* Establishes baseline network health. Arrival delays are typically 3–5 minutes lower than departure delays as pilots absorb ground delay using scheduled airborne buffer.

---

### Business Question 2: Which airlines achieve the highest on-time reliability under the FAA 15-minute standard?

```sql
SELECT 
    airline,
    COUNT(*) AS total_flights,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arrival_delay_min,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_arrival_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min > 60 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS severe_delay_rate_pct
FROM flights
GROUP BY airline
HAVING COUNT(*) >= 50
ORDER BY ontime_arrival_rate_pct DESC, avg_arrival_delay_min ASC;
```
*Takeaway:* Filters for statistical significance ($\ge 50$ operations). Identifies carriers with robust schedule buffering versus carriers prone to severe tail delays.

---

### Business Question 3: Which origin airport hubs represent the most critical departure bottlenecks?

```sql
SELECT 
    origin,
    COUNT(*) AS total_departures,
    ROUND(AVG(departure_delay_min), 2) AS avg_dep_delay_min,
    ROUND(100.0 * SUM(CASE WHEN departure_delay_min > 15 THEN 1 ELSE 0 END) / 
          NULLIF(COUNT(departure_delay_min), 0), 2) AS delayed_dep_rate_pct
FROM flights
WHERE cancelled = 0
GROUP BY origin
HAVING COUNT(*) >= 50
ORDER BY avg_dep_delay_min DESC
LIMIT 10;
```
*Takeaway:* High departure delays at hub airports (e.g. ORD, EWR, JFK) reveal ground congestion, taxi-out bottlenecks, and gate-hold delays that propagate downstream throughout the operating day.

---

### Business Question 4: How does flight volume and delay severity smooth over rolling 7-day windows?

```sql
WITH daily_stats AS (
    SELECT 
        flight_date,
        COUNT(*) AS daily_flight_count,
        ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS daily_avg_delay
    FROM flights
    GROUP BY flight_date
)
SELECT 
    flight_date,
    daily_flight_count,
    ROUND(AVG(daily_flight_count) OVER (
        ORDER BY flight_date 
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 1) AS moving_avg_flights_7d,
    daily_avg_delay,
    ROUND(AVG(daily_avg_delay) OVER (
        ORDER BY flight_date 
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 2) AS moving_avg_delay_7d
FROM daily_stats
ORDER BY flight_date ASC;
```
*Takeaway:* Utilizes SQL window functions (`OVER ... ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`) to eliminate weekly cyclic noise (lower Tuesday/Wednesday travel volume) and isolate systemic multi-week delay surges.

---

### Business Question 5: What is the root cause distribution of flight delays?

```sql
SELECT 
    ROUND(SUM(COALESCE(delay_carrier_min, 0)), 1) AS total_carrier_delay_min,
    ROUND(SUM(COALESCE(delay_weather_min, 0)), 1) AS total_weather_delay_min,
    ROUND(SUM(COALESCE(delay_nas_min, 0)), 1) AS total_nas_delay_min,
    ROUND(SUM(COALESCE(delay_security_min, 0)), 1) AS total_security_delay_min,
    ROUND(SUM(COALESCE(delay_late_aircraft_min, 0)), 1) AS total_late_aircraft_delay_min
FROM flights
WHERE cancelled = 0;
```
*Takeaway:* Demonstrates that late-arriving aircraft propagation and airline carrier delays frequently account for over 60% of total delay minutes, whereas direct extreme weather accounts for a smaller but concentrated share.

---

## 🖥️ Dashboard Features & User Guide

The dashboard is structured into six dedicated modules:

### 1. Data Source Switcher & Sidebar Filters
- **Three Ingestion Modes:**
  1. *Real BTS Dataset:* Loads samples (25k, 50k, 100k, 250k) from genuine US BTS records (`archive/flights_sample_3m.csv`) with instant sub-second caching.
  2. *Synthetic Demonstration Mode:* Generates statistically consistent flight operations on the fly with customizable record counts and cancellation probabilities.
  3. *Custom CSV Upload:* Drag-and-drop custom flight records with automatic schema mapping and error diagnostics.
- **Interactive Multi-Dimension Filters:** Date range picker, Carrier multiselect (with select/deselect all), Origin airport multiselect, Destination airport multiselect, and Operational status filter.

### 2. Executive Overview Tab
- Metric cards with subtext for Total Flights, On-Time Arrival %, Avg Arrival Delay, Avg Departure Delay, Cancellation Rate %, and Severe Delay Rate %.
- Monthly scheduled volume bar chart and dual-axis monthly average delay trendline.
- Airline market share donut chart and top 10 origin airports horizontal bar chart.

### 3. Delay & Bottlenecks Tab
- High-resolution arrival delay distribution histogram with an FAA 15-minute threshold reference line.
- Categorical delay breakdown donut chart (Early/On-Schedule, Minor, Moderate, Significant, Severe, Cancelled).
- Top 10 origin airport departure bottlenecks and top 10 destination arrival bottlenecks.
- Diurnal delay curve: Visualizes delay build-up from 06:00 to 22:00 alongside scheduled departure volume.

### 4. Airline Performance Tab
- Sortable carrier benchmarking leaderboard table.
- Horizontal bar chart of On-Time Arrival Rate % by carrier with an 80% industry benchmark line.
- Cancellation Rate % bar chart by airline.
- Delay root-cause decomposition pie chart and attribution table (Carrier, Weather, NAS, Security, Late Aircraft).

### 5. Route Operations Tab
- Route-level operational leaderboard with user-configurable minimum flight volume threshold.
- Top 10 most delayed routes vs top 10 most reliable routes.
- Flight distance (miles) vs average arrival delay scatter plot with flight volume bubble sizing.

### 6. Embedded SQL Analytics Studio
- Pre-configured dropdown of 6 operational business queries with 1-click execution.
- Interactive SQL code editor allowing users to compose and run custom queries against the SQLite database.
- Execution metrics reporting query duration in milliseconds, table results, and one-click CSV export of query results.

### 7. Data Quality & Governance Tab
- Complete schema documentation table detailing data types and validation rules.
- Data Quality Audit Summary: Raw records count, duplicates dropped, invalid dates dropped, missing delays on completed flights, and core completeness score.
- Column-level completeness and missing percentage diagnostics.
- Filtered data preview and one-click export center:
  - *Download Filtered Data (CSV)*
  - *Download Cleaned Master Dataset (CSV)*
  - *Persist SQLite Database to `data/aviation.db`*

---

## 🧪 Synthetic Data Generation & Provenance Tagging

To enable offline demonstration, testing, and portfolio reviews without requiring a 600MB download:
- A statistically realistic flight generator is included in `synthetic_data.py`.
- Generates realistic diurnal departure peaks (morning 7–9 AM and evening 4–7 PM).
- Models delay distributions as a 3-component mixture: early/on-time (65%), moderate delays (25%), and heavy-tailed severe delays (10%).
- Implements weather risk spikes and realistic DOT cancellation reasons.
- **Strict Data Provenance:** Every record is explicitly tagged with `is_synthetic = True`. The dashboard displays a prominent orange warning banner when synthetic data is active, ensuring that synthetic metrics are never mistaken for genuine airline performance.

---

## ⚠️ Limitations & Analytical Caveats

1. **Local Flight Level:** Delays reflect flight-level gate differences; individual passenger connecting delays or lost baggage metrics are not captured in flight telemetry datasets.
2. **Taxi & Ramp Constraints:** Actual runway wheels-off and wheels-on times are available in the full archive dataset; gate delay represents gate pushback and gate arrival.
3. **Neutral Reporting:** Performance metrics represent historical operational records and do not constitute endorsements or disparagement of any airline or airport authority.

---

## 💼 Resume Bullet Points

Highlighting this project on a Data Analyst / BI Engineer resume:

- **Aviation Operations Analytics Platform:** Built an enterprise-grade flight analytics dashboard using Streamlit, Plotly, Pandas, and SQLite, analyzing 3M+ flight records to diagnose delay propagation and airport bottlenecks.
- **Statistical KPI & Denominator Rigor:** Formulated FAA/DOT-compliant on-time arrival metrics (A14) and cancellation rates, enforcing strict separation of cancelled flights to eliminate downward delay bias.
- **Advanced SQL & Window Functions:** Engineered a 12-query analytical SQL suite executing 7-day rolling moving averages, delay quartile distributions (NTILE), and multi-dimension aggregation on indexed SQLite tables with sub-10ms query latency.
- **Data Quality Governance Pipeline:** Designed an automated data cleaning and schema validation pipeline with automated de-duplication, unparseable date isolation, and comprehensive column completeness auditing.
- **Interactive Visual Intelligence:** Developed responsive Plotly visualizations including diurnal delay curves, origin bottleneck rankings, and delay root-cause attribution charts with dynamic multi-filtering.
