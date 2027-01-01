import os
from datetime import UTC, datetime

import altair as alt
import httpx
import streamlit as st

st.set_page_config(page_title="LLM Cost Autopilot", page_icon="◈", layout="wide")
st.title("LLM Cost Autopilot")
api = os.getenv("AUTOPILOT_API", "http://localhost:8000")
st.button("Refresh")
try:
    response = httpx.get(f"{api}/v1/stats", timeout=15)
    response.raise_for_status()
    stats = response.json()
except (httpx.HTTPError, ValueError):
    st.error("Start the API to load routing metrics.")
    st.stop()

if stats["mode"] == "demo":
    st.info("Simulated traffic and evaluation. Dollar values use illustrative model rates.")
else:
    st.caption("Estimated API cost from token usage and configured rates. Billing data is available in Hugging Face.")
rows = stats["rows"]
if not rows:
    st.info("Send a completion to populate the dashboard.")
    st.stop()

savings = stats["estimated_savings_pct"]
columns = st.columns(4)
columns[0].metric("Estimated cost reduction", f"{savings:.1f}%" if savings is not None else "—")
columns[1].metric("Estimated cost", f"${stats['estimated_cost_usd']:.4f}")
columns[2].metric("Premium-only estimate", f"${stats['estimated_baseline_usd']:.4f}")
columns[3].metric("Requests", stats["requests"])
pass_rate = stats["quality_pass_pct"]
columns = st.columns(4)
columns[0].metric("Initial answer pass rate", f"{pass_rate:.1f}%" if pass_rate is not None else "—")
columns[1].metric("Graded requests", stats["verified"])
columns[2].metric("Escalations", stats["escalations"])
columns[3].metric("Verification errors", stats["verification_errors"])
interval = st.radio("Time interval", ["Day", "Week"], horizontal=True)
points = []
for row in rows:
    day = datetime.fromtimestamp(row["created"], UTC)
    window = day.date().isoformat() if interval == "Day" else day.strftime("%G-W%V")
    points.append({**row, "window": window, "routed_total": row["routed_cost"] + row["verification_cost"],
                   "escalated": int(row["status"] == "escalated")})
source = alt.Data(values=points)
st.subheader("Estimated cost over time")
st.altair_chart(alt.Chart(source).transform_fold(
    ["routed_total", "baseline"], as_=["series", "usd"]
).mark_line(point=True).encode(
    x=alt.X("window:O", title=interval), y=alt.Y("sum(usd):Q", title="USD"),
    color=alt.Color("series:N", scale=alt.Scale(domain=["routed_total", "baseline"], range=["#007c78", "#6b6ad0"]),
                    legend=alt.Legend(title="Cost series", labelExpr="datum.label == 'baseline' ? 'Premium only' : 'Routed + verification'")),
    tooltip=["window:O", "series:N", "sum(usd):Q"]
), width="stretch")
left, right = st.columns(2)
with left:
    st.subheader("Routing distribution")
    st.altair_chart(alt.Chart(source).mark_arc(innerRadius=45).encode(
        theta="count():Q", color="model:N", tooltip=["model:N", "count():Q"]
    ), width="stretch")
with right:
    st.subheader("Quality scores")
    st.altair_chart(alt.Chart(source).transform_filter("isValid(datum.score)").mark_bar(color="#007c78").encode(
        x=alt.X("score:O", title="Score out of 5"), y=alt.Y("count():Q", title="Requests")
    ), width="stretch")
st.subheader("Escalation rate over time")
st.altair_chart(alt.Chart(source).transform_filter("isValid(datum.score)").mark_line(point=True).encode(
    x=alt.X("window:O", title=interval),
    y=alt.Y("mean(escalated):Q", title="Escalations among graded requests", axis=alt.Axis(format="%")),
), width="stretch")
st.subheader("Recent requests")
st.dataframe([{key: row[key] for key in ("id", "tier", "model", "status", "latency_ms", "score")}
              for row in reversed(rows[-25:])], width="stretch", hide_index=True)
