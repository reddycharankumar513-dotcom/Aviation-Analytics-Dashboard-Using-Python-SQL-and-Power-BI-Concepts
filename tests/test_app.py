"""
tests/test_app.py
=================
Headless UI and ASGI entrypoint tests for the Streamlit dashboard.
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "streamlit_app.py"


def test_asgi_entrypoint_exports_app():
    """Verify app.py exports a top-level ASGI `app` callable."""
    import app as entrypoint

    assert hasattr(entrypoint, "app")
    assert callable(entrypoint.app)


def test_app_initial_load():
    """Verify the dashboard renders cleanly on default synthetic demonstration data."""
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    assert not at.exception
    assert not at.error
    assert len(at.metric) == 6
    assert at.metric[0].label == "Total Flights"
    assert at.metric[0].value == "20,000"
    assert len(at.get("plotly_chart")) == 4


def test_app_all_tabs_render_without_error():
    """Verify every tab renders cleanly when selected."""
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    tab_labels = [
        ":material/analytics: Executive Overview",
        ":material/schedule: Delay & Bottlenecks",
        ":material/flight: Airline Performance",
        ":material/route: Route Operations",
        ":material/terminal: SQL Analytics Studio",
        ":material/fact_check: Data Quality & Schema",
    ]
    for label in tab_labels:
        at.session_state["main_tabs"] = label
        at.run()
        assert not at.exception, f"Exception on tab {label}: {at.exception}"
        assert not at.error, f"Error on tab {label}: {at.error}"


def test_app_sql_studio_reflects_active_filters_and_preset_switching():
    """Verify SQL Analytics Studio updates with sidebar filters and preset selection."""
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()

    # Filter to a single origin airport
    at.multiselect(key="selected_origins").select("ATL").run()
    assert not at.exception
    filtered_total = int(at.metric[0].value.replace(",", ""))
    assert 0 < filtered_total < 20000

    # Open SQL Studio and verify query 1 matches filtered_total
    at.session_state["main_tabs"] = ":material/terminal: SQL Analytics Studio"
    at.run()
    assert not at.exception
    sql_result = at.dataframe[0].value
    assert int(sql_result.loc[0, "total_flights"]) == filtered_total

    # Switch preset query to Carrier On-Time Performance Ranking
    at.selectbox(key="selected_preset_query").select("3. Carrier On-Time Performance Ranking").run()
    assert not at.exception
    carrier_result = at.dataframe[0].value
    assert "airline" in carrier_result.columns
    assert not carrier_result.empty
