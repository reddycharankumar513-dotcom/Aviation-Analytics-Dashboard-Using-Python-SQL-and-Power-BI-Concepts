-- =========================================================================
-- Aviation Analytics SQL Query Suite
-- Target Database: SQLite 3.38+ / Standard ANSI SQL
-- Schema: flights (flight_date, airline, origin, destination, 
--                  scheduled_departure, actual_departure, departure_delay_min, 
--                  scheduled_arrival, actual_arrival, arrival_delay_min, 
--                  cancelled, cancellation_reason, diverted, distance_miles,
--                  delay_carrier_min, delay_weather_min, delay_nas_min,
--                  delay_security_min, delay_late_aircraft_min, is_synthetic)
-- =========================================================================

-- -------------------------------------------------------------------------
-- Query 1: Executive KPI Operational Summary
-- Business Question: What are our macro-level volume, reliability, and delay metrics?
-- Analytical Context: Denominator for delays must exclude cancelled flights.
-- -------------------------------------------------------------------------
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


-- -------------------------------------------------------------------------
-- Query 2: Monthly Flight Volume and Delay Trends
-- Business Question: How does flight demand and delay severity trend month-over-month?
-- Analytical Context: Identifies seasonal peaks (holiday travel vs off-peak).
-- -------------------------------------------------------------------------
SELECT 
    strftime('%Y-%m', flight_date) AS flight_month,
    COUNT(*) AS total_flights,
    SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS cancelled_flights,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN departure_delay_min END), 2) AS avg_dep_delay_min,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arr_delay_min,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_pct
FROM flights
GROUP BY flight_month
ORDER BY flight_month ASC;


-- -------------------------------------------------------------------------
-- Query 3: Airline Performance Leaderboard (FAA 15-Minute Rule)
-- Business Question: Which airlines achieve the highest on-time arrival rate?
-- Analytical Context: Evaluates carrier reliability, and filters for statistical significance (>= 50 flights).
-- -------------------------------------------------------------------------
SELECT 
    airline,
    COUNT(*) AS total_flights,
    SUM(CASE WHEN cancelled = 0 THEN 1 ELSE 0 END) AS completed_flights,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arrival_delay_min,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN departure_delay_min END), 2) AS avg_departure_delay_min,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_arrival_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min > 60 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS severe_delay_rate_pct
FROM flights
GROUP BY airline
HAVING COUNT(*) >= 50
ORDER BY ontime_arrival_rate_pct DESC, avg_arrival_delay_min ASC;


-- -------------------------------------------------------------------------
-- Query 4: Airline Cancellation Risk Ranking
-- Business Question: Which airlines have the highest cancellation rates, and what are the main causes?
-- Analytical Context: Essential for passenger risk assessment and operational audits.
-- -------------------------------------------------------------------------
SELECT 
    airline,
    COUNT(*) AS total_flights,
    SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS cancelled_flights,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct,
    SUM(CASE WHEN cancelled = 1 AND cancellation_reason = 'Weather' THEN 1 ELSE 0 END) AS weather_cancellations,
    SUM(CASE WHEN cancelled = 1 AND cancellation_reason = 'Carrier' THEN 1 ELSE 0 END) AS carrier_cancellations,
    SUM(CASE WHEN cancelled = 1 AND cancellation_reason = 'National Air System' THEN 1 ELSE 0 END) AS nas_cancellations
FROM flights
GROUP BY airline
HAVING COUNT(*) >= 50
ORDER BY cancellation_rate_pct DESC;


-- -------------------------------------------------------------------------
-- Query 5: Top 10 Origin Airport Departure Bottlenecks
-- Business Question: Which airports suffer from the worst departure delays?
-- Analytical Context: Identifies ground congestion, runway constraints, and gate hold issues.
-- -------------------------------------------------------------------------
SELECT 
    origin,
    COUNT(*) AS total_departures,
    ROUND(AVG(departure_delay_min), 2) AS avg_dep_delay_min,
    ROUND(100.0 * SUM(CASE WHEN departure_delay_min > 15 THEN 1 ELSE 0 END) / 
          NULLIF(COUNT(departure_delay_min), 0), 2) AS delayed_dep_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct
FROM flights
WHERE cancelled = 0
GROUP BY origin
HAVING COUNT(*) >= 50
ORDER BY avg_dep_delay_min DESC
LIMIT 10;


-- -------------------------------------------------------------------------
-- Query 6: Top 10 Destination Airport Arrival Bottlenecks
-- Business Question: Which destination hubs experience the greatest inbound arrival delays?
-- Analytical Context: Highlights terminal airspace congestion and gate availability bottlenecks.
-- -------------------------------------------------------------------------
SELECT 
    destination,
    COUNT(*) AS total_arrivals,
    ROUND(AVG(arrival_delay_min), 2) AS avg_arr_delay_min,
    ROUND(100.0 * SUM(CASE WHEN arrival_delay_min <= 15 THEN 1 ELSE 0 END) / 
          NULLIF(COUNT(arrival_delay_min), 0), 2) AS ontime_arrival_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN arrival_delay_min > 60 THEN 1 ELSE 0 END) / 
          NULLIF(COUNT(arrival_delay_min), 0), 2) AS severe_delay_pct
FROM flights
WHERE cancelled = 0
GROUP BY destination
HAVING COUNT(*) >= 50
ORDER BY avg_arr_delay_min DESC
LIMIT 10;


-- -------------------------------------------------------------------------
-- Query 7: Worst Delayed Route Pairs (Origin -> Destination)
-- Business Question: Which specific city-pairs experience the worst average delay?
-- Analytical Context: Enables network planners to adjust schedule padding and aircraft turnaround.
-- -------------------------------------------------------------------------
SELECT 
    origin || ' -> ' || destination AS route,
    COUNT(*) AS total_flights,
    ROUND(AVG(distance_miles), 0) AS avg_distance_miles,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arrival_delay_min,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_pct,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct
FROM flights
GROUP BY route
HAVING COUNT(*) >= 25
ORDER BY avg_arrival_delay_min DESC
LIMIT 10;


-- -------------------------------------------------------------------------
-- Query 8: Rolling 7-Day Moving Average of Daily Volume and Delays
-- Business Question: How do daily operational metrics smooth out over rolling 7-day windows?
-- Analytical Context: SQL window functions eliminate day-of-week volatility for clearer trend analysis.
-- -------------------------------------------------------------------------
WITH daily_stats AS (
    SELECT 
        flight_date,
        COUNT(*) AS daily_flight_count,
        ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS daily_avg_delay,
        SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS daily_cancellations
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
    ), 2) AS moving_avg_delay_7d,
    daily_cancellations
FROM daily_stats
ORDER BY flight_date ASC;


-- -------------------------------------------------------------------------
-- Query 9: Peak Departure Hour Congestion Curve
-- Business Question: At what hours of the day are flights most prone to departure delays?
-- Analytical Context: Identifies scheduling banks causing runway demand surges.
-- -------------------------------------------------------------------------
SELECT 
    CAST(COALESCE(scheduled_departure, 0) / 100 AS INT) AS dep_hour,
    COUNT(*) AS scheduled_flights,
    ROUND(AVG(departure_delay_min), 2) AS avg_dep_delay_min,
    ROUND(100.0 * SUM(CASE WHEN departure_delay_min > 15 THEN 1 ELSE 0 END) / 
          NULLIF(COUNT(departure_delay_min), 0), 2) AS delayed_departure_pct
FROM flights
WHERE cancelled = 0 AND scheduled_departure IS NOT NULL
GROUP BY dep_hour
HAVING dep_hour BETWEEN 0 AND 23
ORDER BY dep_hour ASC;


-- -------------------------------------------------------------------------
-- Query 10: Day-of-Week Operational Reliability
-- Business Question: Which days of the week experience the highest volume and worst delays?
-- Analytical Context: Helps airlines calibrate crew reserve levels and gate allocation.
-- -------------------------------------------------------------------------
SELECT 
    CASE CAST(strftime('%w', flight_date) AS INT)
        WHEN 0 THEN 'Sunday'
        WHEN 1 THEN 'Monday'
        WHEN 2 THEN 'Tuesday'
        WHEN 3 THEN 'Wednesday'
        WHEN 4 THEN 'Thursday'
        WHEN 5 THEN 'Friday'
        WHEN 6 THEN 'Saturday'
    END AS day_name,
    COUNT(*) AS total_flights,
    ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arrival_delay_min,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 0 AND arrival_delay_min <= 15 THEN 1 ELSE 0 END) / 
          NULLIF(SUM(CASE WHEN cancelled = 0 AND arrival_delay_min IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS ontime_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct
FROM flights
GROUP BY strftime('%w', flight_date)
ORDER BY CAST(strftime('%w', flight_date) AS INT) ASC;


-- -------------------------------------------------------------------------
-- Query 11: Delay Attribution Breakdown (Root Causes)
-- Business Question: What fraction of delay minutes stems from airlines vs weather vs air traffic control?
-- Analytical Context: Drives operational investment (crew scheduling vs de-icing vs ATC coordination).
-- -------------------------------------------------------------------------
SELECT 
    ROUND(SUM(COALESCE(delay_carrier_min, 0)), 1) AS total_carrier_delay_min,
    ROUND(SUM(COALESCE(delay_weather_min, 0)), 1) AS total_weather_delay_min,
    ROUND(SUM(COALESCE(delay_nas_min, 0)), 1) AS total_nas_delay_min,
    ROUND(SUM(COALESCE(delay_security_min, 0)), 1) AS total_security_delay_min,
    ROUND(SUM(COALESCE(delay_late_aircraft_min, 0)), 1) AS total_late_aircraft_delay_min,
    ROUND(
        SUM(COALESCE(delay_carrier_min, 0)) + 
        SUM(COALESCE(delay_weather_min, 0)) + 
        SUM(COALESCE(delay_nas_min, 0)) + 
        SUM(COALESCE(delay_security_min, 0)) + 
        SUM(COALESCE(delay_late_aircraft_min, 0)), 
        1
    ) AS total_categorized_delay_min
FROM flights
WHERE cancelled = 0;


-- -------------------------------------------------------------------------
-- Query 12: Delay Quartile Spread by Airline (Window Function NTILE)
-- Business Question: How dispersed are arrival delays across each carrier's flights?
-- Analytical Context: Distinguishes airlines with consistent minor delays from those with severe outliers.
-- -------------------------------------------------------------------------
WITH ranked_flights AS (
    SELECT 
        airline,
        arrival_delay_min,
        NTILE(4) OVER (PARTITION BY airline ORDER BY arrival_delay_min ASC) AS quartile
    FROM flights
    WHERE cancelled = 0 AND arrival_delay_min IS NOT NULL
)
SELECT 
    airline,
    ROUND(MIN(arrival_delay_min), 1) AS min_delay_min,
    ROUND(AVG(CASE WHEN quartile = 2 THEN arrival_delay_min END), 1) AS q2_approx_median_delay,
    ROUND(AVG(CASE WHEN quartile = 4 THEN arrival_delay_min END), 1) AS q4_top_quartile_avg_delay,
    ROUND(MAX(arrival_delay_min), 1) AS max_delay_min
FROM ranked_flights
GROUP BY airline
HAVING COUNT(*) >= 50
ORDER BY q4_top_quartile_avg_delay ASC;
