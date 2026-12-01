"""
app.py
======
ASGI entrypoint exposing top-level `app` for ASGI servers and platforms
(e.g. Uvicorn, Vercel), while remaining compatible with `streamlit run app.py`.
"""

from pathlib import Path

import streamlit as st

STREAMLIT_SCRIPT = Path(__file__).resolve().parent / "streamlit_app.py"

app = st.App(STREAMLIT_SCRIPT)


if __name__ == "__main__":
    app.run()
