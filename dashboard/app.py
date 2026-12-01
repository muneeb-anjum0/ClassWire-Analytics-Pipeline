"""Synthetic timetable analytics dashboard."""
from __future__ import annotations

import pandas as pd
import psycopg
import streamlit as st

from classwire_analytics.dashboard_data import load_snapshot

st.set_page_config(page_title="ClassWire Analytics", layout="wide")
st.title("ClassWire Analytics")
st.caption("Synthetic data only · Fictional timetables, people, rooms, and courses")

try:
    snapshot = load_snapshot()
except (psycopg.Error, ValueError, OSError):
    st.error("Analytics data is unavailable. Check the database and whether the models have been built.")
    st.stop()

status = snapshot["status"]
state = status.get("data_status", "unknown")
st.subheader("Pipeline status")
a, b, c = st.columns(3)
a.metric("Data status", state.replace("_", " ").title())
b.metric("Last successful build", str(status.get("last_successful_at") or "None"))
c.metric("Latest build", str(status.get("last_run_status") or "None").title())
if status.get("last_run_started_at"):
    st.caption(f"Last build started: {status['last_run_started_at']} · Finished: {status.get('last_run_finished_at') or 'Not finished'}")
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
    st.sidebar.header("Filters")
    sources = sorted({value for frame in available for value in frame["source_id"].unique()})
    source = st.sidebar.selectbox("Source", ["All"] + sources)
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
x, y, z = st.columns(3)
x.metric("Class occurrences", len(classes))
y.metric("Faculty conflicts", len(conflicts))
z.metric("Quality issues", len(quality))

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
    st.caption("Issues include rejected bulletin revisions; the current schedule uses the latest eligible snapshot. A reused bulletin can appear once per batch.")
    show(quality, ["teaching_date", "source_format", "issue_code", "explanation", "batch_id", "bulletin_id", "row_id", "source_id"], "No quality issues match the selected filters.")
