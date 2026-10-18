-- =========================================================================
-- Aviation Operations Analysis Queries (Canonical Schema)
-- See sql/queries.sql for the complete 12-query analytical suite.
-- =========================================================================

-- 1. Monthly flight volume and average arrival delay
SELECT strftime('%Y-%m', flight_date) AS month, 
       COUNT(*) AS flights,
       ROUND(AVG(CASE WHEN cancelled = 0 THEN arrival_delay_min END), 2) AS avg_arrival_delay_min
FROM flights
GROUP BY month
ORDER BY month;

-- 2. Average arrival delay by airline (excluding cancelled flights)
SELECT airline, 
       ROUND(AVG(arrival_delay_min), 2) AS avg_arrival_delay_min,
       ROUND(100.0 * SUM(CASE WHEN arrival_delay_min <= 15 THEN 1 ELSE 0 END) / COUNT(*), 2) AS ontime_pct
FROM flights
WHERE cancelled = 0 AND arrival_delay_min IS NOT NULL
GROUP BY airline
ORDER BY avg_arrival_delay_min ASC;

-- 3. Cancellation rate by airline
SELECT airline,
       COUNT(*) AS total_flights,
       SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS cancelled_flights,
       ROUND(100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancellation_rate_pct
FROM flights
GROUP BY airline
ORDER BY cancellation_rate_pct DESC;

-- 4. Origin airports with highest average departure delay
SELECT origin, 
       COUNT(*) AS departures,
       ROUND(AVG(departure_delay_min), 2) AS avg_departure_delay_min
FROM flights
WHERE cancelled = 0
GROUP BY origin
HAVING COUNT(*) >= 25
ORDER BY avg_departure_delay_min DESC
LIMIT 15;

-- 5. Daily volume with a window-based 7-row moving average (SQLite)
WITH daily AS (
  SELECT flight_date AS day, COUNT(*) AS flight_count
  FROM flights
  GROUP BY flight_date
)
SELECT day, flight_count,
       ROUND(AVG(flight_count) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS moving_avg_7_rows
FROM daily
ORDER BY day;
