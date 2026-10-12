-- Assumes a table named flights with the columns shown in data/README.md.

-- 1. Monthly flight volume
SELECT strftime('%Y-%m', flight_date) AS month, COUNT(*) AS flights
FROM flights
GROUP BY month
ORDER BY month;

-- 2. Average arrival delay by airline
SELECT airline, ROUND(AVG(arrival_delay_min), 2) AS avg_arrival_delay_min
FROM flights
WHERE cancelled = 0
GROUP BY airline
ORDER BY avg_arrival_delay_min DESC;

-- 3. Cancellation rate by airline
SELECT airline,
       100.0 * SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) / COUNT(*) AS cancellation_rate_pct
FROM flights
GROUP BY airline
ORDER BY cancellation_rate_pct DESC;

-- 4. Origin airports with highest average departure delay
SELECT origin, ROUND(AVG(departure_delay_min), 2) AS avg_departure_delay_min
FROM flights
WHERE cancelled = 0
GROUP BY origin
ORDER BY avg_departure_delay_min DESC;

-- 5. Daily volume with a window-based 7-row moving average (SQLite)
WITH daily AS (
  SELECT date(flight_date) AS day, COUNT(*) AS flight_count
  FROM flights
  GROUP BY date(flight_date)
)
SELECT day, flight_count,
       AVG(flight_count) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS moving_avg_7_rows
FROM daily
ORDER BY day;
