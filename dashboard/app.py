"""Synthetic timetable analytics dashboard."""
from __future__ import annotations

from pathlib import Path
import time as clock
from datetime import datetime
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import psycopg
import streamlit as st

from classwire_analytics.dashboard_data import load_snapshot

def display_time(value: object) -> str:
    if not value:
        return "None"
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    return parsed.astimezone(ZoneInfo("Asia/Karachi")).strftime("%d %b %Y, %H:%M PKT")


st.set_page_config(page_title="ClassWire Analytics", layout="wide")
st.markdown(f"<style>{Path(__file__).with_name('style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
st.markdown('<div class="cw-eyebrow">ClassWire / Analytics</div>', unsafe_allow_html=True)
st.title("Timetable overview")
st.markdown('<div class="cw-intro">Class schedules, campus capacity, and data quality.</div>', unsafe_allow_html=True)


@st.fragment(run_every="30s")
def refresh_snapshot():
    now = clock.monotonic()
    previous = st.session_state.setdefault("snapshot_refreshed_at", now)
    if now - previous >= 30:
        st.session_state["snapshot_refreshed_at"] = now
        st.rerun()


refresh_snapshot()

try:
    snapshot = load_snapshot()
except (psycopg.Error, ValueError, OSError):
    st.error("Analytics data is unavailable. Check the database and whether the models have been built.")
    st.stop()

sources_present = {row.get("source_id", "") for rows in snapshot["tables"].values() for row in rows}
real = any(source.startswith("real-classwire-") for source in sources_present)
other = any(not source.startswith("real-classwire-") for source in sources_present)
if real:
    st.caption("Mixed timetable sources · Real ClassWire imports and demonstration data" if other else "Real timetable data · Imported from ClassWire; faculty and room identifiers are pseudonymized")
else:
    st.caption("Synthetic data only · Fictional timetables, people, rooms, and courses" if snapshot["status"].get("data_status") == "fresh" else "Timetable analytics · Source labels available after a successful build")
status = snapshot["status"]
state = status.get("data_status", "unknown")
st.markdown('<div class="cw-section">Pipeline status</div>', unsafe_allow_html=True)
a, b, c = st.columns(3)
a.metric("Data status", state.replace("_", " ").title())
b.metric("Last successful build", display_time(status.get("last_successful_at")))
c.metric("Latest build", str(status.get("last_run_status") or "None").title())
if status.get("last_run_started_at"):
    st.caption(f"Last build started: {display_time(status['last_run_started_at'])} · Finished: {display_time(status.get('last_run_finished_at'))}")
if state != "fresh":
    st.warning("Analytics are unavailable until the latest recorded build succeeds. A failed or running build can leave tables partially updated.")
    st.stop()
if snapshot["truncated"]:
    st.warning("Showing up to 5,000 rows per table. Counts and filters reflect the displayed rows only: " + ", ".join(snapshot["truncated"]))

tables = {name: pd.DataFrame(rows) for name, rows in snapshot["tables"].items()}
classes = tables["classes"]
if classes.empty:
    st.info("No current class occurrences are available for this snapshot.")
available = [frame for frame in tables.values() if not frame.empty]
if available:
    st.sidebar.markdown("## ClassWire")
    st.sidebar.caption("TIMETABLE ANALYTICS")
    st.sidebar.divider()
    st.sidebar.header("Filters")
    sources = sorted({value for frame in available for value in frame["source_id"].unique()})
    default_source = next((i + 1 for i, value in enumerate(sources) if value.startswith("real-classwire-")), 0)
    source = st.sidebar.selectbox("Source", ["All"] + sources, index=default_source)
    dates = sorted({value for frame in available for value in frame["teaching_date"].unique()})
    selected_dates = st.sidebar.multiselect("Teaching dates", dates, default=dates)
    for name in ("classes", "courses", "rooms", "conflicts", "quality"):
        frame = tables[name]
        if frame.empty:
            continue
        if source != "All":
            frame = frame[frame["source_id"] == source]
        frame = frame[frame["teaching_date"].isin(selected_dates)]
        tables[name] = frame

classes, courses, rooms, conflicts, quality = (tables[n] for n in ("classes", "courses", "rooms", "conflicts", "quality"))
st.markdown('<div class="cw-section">At a glance</div>', unsafe_allow_html=True)
x, y, z = st.columns(3)
x.metric("Class occurrences", len(classes))
y.metric("Faculty conflicts", len(conflicts))
z.metric("Quality issues", len(quality))

if not classes.empty:
    left, right = st.columns([1.65, 1])
    with left:
        st.subheader("Teaching activity")
        st.caption("Class occurrences by teaching date")
        daily = classes.groupby("teaching_date").size().reset_index(name="Classes")
        chart = alt.Chart(daily).mark_bar(color="#4169a1", cornerRadiusTopLeft=5, cornerRadiusTopRight=5, size=28).encode(
            x=alt.X("teaching_date:T", title=None, axis=alt.Axis(format="%d %b", labelAngle=0)),
            y=alt.Y("Classes:Q", title=None), tooltip=["teaching_date:T", "Classes:Q"]
        ).properties(height=190).configure_view(strokeWidth=0)
        st.altair_chart(chart, width="stretch")
    with right:
        st.subheader("Quality review")
        st.caption("Issue counts across the selected source and dates")
        if quality.empty:
            st.success("No reported issues for this selection.")
        else:
            counts = quality.groupby("issue_code").size().reset_index(name="Issues")
            counts["Issue"] = counts["issue_code"].str.replace("_", " ").str.capitalize()
            chart = alt.Chart(counts).mark_bar(color="#b57a47", cornerRadiusEnd=4).encode(
                x=alt.X("Issues:Q", title=None), y=alt.Y("Issue:N", sort="-x", title=None),
                tooltip=["Issue:N", "Issues:Q"]
            ).properties(height=190).configure_view(strokeWidth=0)
            st.altair_chart(chart, width="stretch")

st.markdown('<div class="cw-section">Explore the data</div>', unsafe_allow_html=True)
schedule_tab, course_tab, room_tab, faculty_tab, quality_tab = st.tabs(["Schedule", "Courses", "Rooms", "Faculty conflicts", "Data quality"])

def show(frame: pd.DataFrame, columns: list[str], empty_message: str) -> None:
    if frame.empty:
        st.info(empty_message)
    else:
        st.dataframe(frame[columns], hide_index=True, width="stretch")

with schedule_tab:
    show(classes, ["teaching_date", "start_time", "end_time", "course_code", "course_name", "section_code", "faculty_id", "room_id", "delivery_mode", "source_id"], "No classes match the selected filters.")
with course_tab:
    if not courses.empty:
        st.bar_chart(courses.groupby("course_code", as_index=True)["class_count"].sum())
    show(courses, ["teaching_date", "course_code", "class_count", "source_id"], "No course counts match the selected filters.")
with room_tab:
    st.caption("In-person occupancy is unioned and clipped to campus hours; overlapping classes are not double counted.")
    if not rooms.empty:
        st.bar_chart(rooms.groupby("room_id", as_index=True)["occupied_minutes"].sum())
    show(rooms, ["teaching_date", "room_id", "class_count", "occupied_minutes", "available_minutes", "utilization_percent", "overlap_pair_count", "source_id"], "No in-person room usage matches the selected filters.")
with faculty_tab:
    st.caption("Each row is one pair of overlapping classes for a faculty member within the same source.")
    show(conflicts, ["teaching_date", "faculty_id", "overlap_minutes", "left_bulletin_id", "left_row_id", "right_bulletin_id", "right_row_id", "source_id"], "No faculty conflicts match the selected filters.")
with quality_tab:
    st.caption("Issues include rejected rows and revisions. Real ClassWire snapshots publish valid rows; malformed rows remain excluded. A reused bulletin can appear once per batch.")
    show(quality, ["teaching_date", "source_format", "issue_code", "explanation", "batch_id", "bulletin_id", "row_id", "source_id"], "No quality issues match the selected filters.")
