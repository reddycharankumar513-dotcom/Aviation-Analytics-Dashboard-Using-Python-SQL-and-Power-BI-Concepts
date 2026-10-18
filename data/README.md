# Data Architecture & Schemas

This directory manages flight operations data files for the Aviation Analytics Dashboard.

## Available Datasets

1. **Real Aviation Dataset**: Located at `archive/flights_sample_3m.csv`
   - Source: United States Bureau of Transportation Statistics (BTS) Airline On-Time Performance dataset.
   - Record Count: 3,000,000 genuine flights across 2019–2023.
   - Size: ~614 MB.
   - Contains carrier delay, weather delay, NAS delay, aircraft routing, and cancellation codes.

2. **Synthetic Demonstration Dataset**: Located at `data/synthetic_flights.csv`
   - Generated via `generate_synthetic_data.py`.
   - Record Count: 25,000 records tagged with `is_synthetic = True`.
   - Designed for offline portfolio demonstration, CI/CD testing, and benchmarking without relying on 600MB+ archive downloads.

## Canonical Flight Schema

When uploading custom CSV files, the dashboard automatically detects and maps column headers to the canonical schema below:

| Column Name | Data Type | Required | Description | Validation Rule |
| :--- | :--- | :---: | :--- | :--- |
| `flight_date` | Date / DateTime | Yes | Flight departure calendar date (YYYY-MM-DD) | Unparseable dates are dropped. |
| `airline` | String | Yes | Operating airline carrier name or code | Trimmed of whitespace. |
| `origin` | String | Yes | 3-letter IATA origin airport code (e.g. ATL) | Uppercase 3-chars; must not equal destination. |
| `destination` | String | Yes | 3-letter IATA destination airport code (e.g. LAX) | Uppercase 3-chars; must not equal origin. |
| `scheduled_departure`| Integer (HHMM) | No | Scheduled CRS departure time in local military format | 0 to 2359. |
| `actual_departure` | Float (HHMM) | No | Actual departure time in local military format | Must be null for cancelled flights. |
| `departure_delay_min`| Float | Yes | Delay in minutes at gate departure. Early = negative | Strictly set to NaN for cancelled flights. |
| `scheduled_arrival` | Integer (HHMM) | No | Scheduled CRS arrival time in local military format | 0 to 2359. |
| `actual_arrival` | Float (HHMM) | No | Actual gate arrival time in local military format | Must be null for cancelled/diverted flights. |
| `arrival_delay_min` | Float | Yes | Delay in minutes at gate arrival. Early = negative | Strictly set to NaN for cancelled flights. |
| `cancelled` | Integer (0/1) | Yes | Binary indicator (1 = Cancelled, 0 = Operated) | Enforces NaN delays for all cancellations. |
| `cancellation_reason`| String | No | Reason: Carrier, Weather, National Air System, Security | Mapped from US DOT A/B/C/D codes. |
| `diverted` | Integer (0/1) | No | 1 = Diverted to alternate airport, 0 = Normal | Arrival delay set to NaN if diverted. |
| `distance_miles` | Float | No | Great-circle flight distance in statute miles | Must be > 0. |
| `delay_carrier_min` | Float | No | Minutes of delay attributed to airline carrier | Only valid when arrival delay > 15m. |
| `delay_weather_min` | Float | No | Minutes of delay attributed to severe weather | Only valid when arrival delay > 15m. |
| `delay_nas_min` | Float | No | Minutes of delay attributed to National Air System / ATC | Only valid when arrival delay > 15m. |
| `delay_security_min`| Float | No | Minutes of delay attributed to terminal security | Only valid when arrival delay > 15m. |
| `delay_late_aircraft_min`| Float | No | Minutes of delay attributed to late inbound aircraft | Only valid when arrival delay > 15m. |
| `is_synthetic` | Boolean | No | Provenance flag: True = Demo data, False = Real data | Prominently displayed in dashboard banner. |
