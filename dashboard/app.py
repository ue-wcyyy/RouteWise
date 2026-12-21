"""Streamlit interface — KPI strip, route table, plan comparison, explanation panel.

Run:  streamlit run dashboard/app.py

This is the v0 skeleton: it runs with no data and shows where the three method plans will appear.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]

st.set_page_config(page_title="RouteWise", page_icon="🚚", layout="wide")
st.title("RouteWise — daily delivery planning")
st.caption("Decision Support Systems · Group ROUTEWISE")

with st.sidebar:
    st.header("Inputs")
    instance = st.selectbox("Instance", ["C101", "C201", "R101", "RC101"], disabled=True)
    fleet = st.slider("Fleet size", 1, 10, 4)
    speed = st.slider("Travel-time factor", 0.8, 1.2, 1.0, 0.05)
    budget = st.slider("Time budget (s)", 10, 180, 60)
    st.button("Re-solve", disabled=True, help="wired once the models are implemented")

cols = st.columns(4)
cols[0].metric("Distance", "—")
cols[1].metric("Vehicles used", "—")
cols[2].metric("On time", "—")
cols[3].metric("Runtime", "—")

st.subheader("Plan comparison")
st.info("No plans in the database yet. Build the database with `python -m routewise.etl` "
        "and run B1/H1/S1; the comparison table will appear here.")
st.dataframe(pd.DataFrame(columns=["Method", "Distance", "Vehicles", "On-time %", "Gap to BKS"]))

st.subheader("Explanation")
st.caption("Once implemented: the binding constraint per stop, and a diagnosis when no plan is feasible.")
