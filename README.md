The app runs using generated demonstration records when `flights.csv` is absent.

To use a real dataset, place `flights.csv` here with these columns:
- `flight_date` (date parseable by pandas)
- `airline`
- `origin`
- `destination`
- `departure_delay_min`
- `arrival_delay_min`
- `cancelled` (0 or 1)

Check source licensing, column definitions, and missing-value conventions. Demonstration records are synthetic and must not be presented as actual airline statistics.
