"""Explore validated timetable meetings and review rejected records."""
from datetime import datetime, timedelta, timezone
import os
from time import monotonic
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
import json

import altair as alt
import pandas as pd
import psycopg
import streamlit as st
from classwire_analytics.dashboard_data import load_snapshot


def stamp(value):
    return datetime.fromisoformat(str(value)).astimezone(ZoneInfo("Asia/Karachi")).strftime("%d %b, %H:%M PKT") if value else "Unknown"


def search(frame, label, fields):
    term = st.text_input(label, placeholder="Type a name, code or keyword…").strip()
    if not term or frame.empty:
        return frame
    text = frame.reindex(columns=fields).fillna("").astype(str).agg(" ".join, axis=1).str.casefold()
    mask = pd.Series(True, index=frame.index)
    for word in term.casefold().split():
        mask &= text.str.contains(word, regex=False)
    return frame[mask]


def table(frame, columns):
    if frame.empty:
        st.info("No matching records.")
    else:
        visible = [c for c in columns if c in frame]
        st.dataframe(frame[visible].rename(columns=lambda c: {"faculty_id":"Faculty", "room_id":"Campus / room"}.get(c,c.replace("_", " ").capitalize())), hide_index=True, width="stretch")


def ranking(frame, label, value, details):
    top = frame.nlargest(10, value)
    chart = alt.Chart(top).mark_bar(color="#267568", cornerRadiusEnd=3).encode(
        x=alt.X(value + ":Q", title=value.replace("_", " ").capitalize()),
        y=alt.Y(label + ":N", sort="-x", title=None, axis=alt.Axis(labelLimit=300)),
        tooltip=[alt.Tooltip(c, type="quantitative" if c == value else "nominal", title={"faculty_id":"Faculty", "room_id":"Campus / room"}.get(c,c.replace("_", " ").capitalize())) for c in [label, value, *details]]
    ).properties(height=max(72, 28*len(top))).configure_view(stroke=None)
    st.altair_chart(chart, width="stretch")


st.set_page_config(page_title="ClassWire | Timetable explorer", layout="wide")
st.markdown("<style>"+Path(__file__).with_name("style.css").read_text()+"</style>", unsafe_allow_html=True)
st.markdown('<div class="mast">ClassWire &nbsp; / &nbsp; Campus analytics</div>', unsafe_allow_html=True)
title, action = st.columns([3, 1], vertical_alignment="center")
title.title("Timetable explorer")
if action.button("Refresh from ClassWire", disabled=os.getenv("CLASSWIRE_DEMO") == "1", width="stretch", type="primary", help="Read the latest saved timetable from the ClassWire database."):
    try:
        with st.spinner("Checking the saved ClassWire timetable…"):
            with urlopen(Request("http://classwire-sync:8090/refresh", method="POST"), timeout=180) as response:
                result = json.load(response)
        st.session_state["confirmed"] = f"Checked {stamp(result['checked_at'])} · {result['changed_days']} teaching dates changed"
    except (OSError, ValueError):
        st.error("Could not confirm a refresh. Check the sync worker. The view below uses the last published data.")
if st.session_state.get("confirmed"):
    st.caption(st.session_state["confirmed"])

@st.fragment(run_every="30s")
def update_view():
    now = monotonic()
    if now - st.session_state.setdefault("view_checked", now) >= 30:
        st.session_state["view_checked"] = now
        st.rerun()


update_view()
try:
    snapshot = load_snapshot()
except (psycopg.Error, ValueError, OSError):
    st.error("Analytics data is unavailable.")
    st.stop()
status = snapshot["status"]
for sync in snapshot.get("source_sync", []):
    age = (datetime.now(timezone.utc) - sync["last_attempt_at"]).total_seconds()
    detail = f"Last successful source sync · {stamp(sync.get('last_success_at'))} | ClassWire last checked Gmail · {stamp(sync.get('source_checked_at'))}"
    if sync["status"] == "failed":
        st.warning(f"Source sync failed ({sync.get('error_code')}). Showing the last published data. {detail}")
    elif age > 180:
        st.warning(f"Source sync has not checked in for over 3 minutes. {detail}")
    elif sync["status"] == "running":
        st.info(f"Source sync is running. {detail}")
    else:
        st.caption(f"Source sync healthy · {detail}")
if os.getenv("CLASSWIRE_DEMO") == "1":
    st.caption("Synthetic demonstration · No ClassWire credentials or model required")
if status.get("data_status") != "fresh":
    st.warning("Analytics are temporarily unavailable. A build can leave tables partially updated. Reload after it finishes.")
    st.stop()
if snapshot["truncated"]:
    st.warning("Some tables exceed the 5,000-row display limit. Totals reflect loaded rows only.")
tables = {k:pd.DataFrame(v) for k,v in snapshot["tables"].items()}
sources = sorted({s for f in tables.values() if not f.empty for s in f.source_id})
if not sources:
    st.info("No current class meetings or review records.")
    st.stop()
with st.container(border=True):
    a,b,c = st.columns([2,2,2],vertical_alignment="bottom")
    source = a.selectbox("Timetable source", sources, index=next((i for i,s in enumerate(sources) if s.startswith("real-")),0),
                         format_func=lambda s: "SZABIST Islamabad · ClassWire" if s=="real-classwire-szabist-isb" else s)
    tables = {k:f[f.source_id==source] if not f.empty else f for k,f in tables.items()}
    days = sorted({d for f in tables.values() if not f.empty for d in f.teaching_date})
    window = b.date_input("Teaching date range",(max(days[0], days[-1]-timedelta(days=6)),days[-1]), min_value=days[0],max_value=days[-1],key="period-"+source)
    c.caption("Warehouse last built  ·  "+stamp(status.get("last_successful_at")))
    if len(window)!=2:
        st.info("Select an end date to apply the range.")
        st.stop()
    tables = {k:f[f.teaching_date.between(*window)] if not f.empty else f for k,f in tables.items()}

classes, rooms, conflicts, quality = (tables[k] for k in ("classes","rooms","conflicts","quality"))
a,b,c,d = st.columns(4)
a.metric("Scheduled meetings",f"{len(classes):,}")
b.metric("Distinct course codes",classes.course_code.nunique() if not classes.empty else 0)
c.metric("Faculty overlap pairs",len(conflicts))
d.metric("Current quality findings",len(quality))
schedule, course, room, faculty, review = st.tabs(["Schedule","Courses","Rooms","Faculty conflicts","Data quality"])
fields = ["teaching_date","start_time","end_time","course_name","course_code","section_code","faculty_id","room_id","delivery_mode"]
with schedule:
    st.subheader("Class schedule")
    table(search(classes,"Search schedule",fields),fields)
with course:
    st.subheader("Teaching load by course")
    st.caption("Each meeting counts once per section and time slot. The chart shows up to ten courses. The table includes every match.")
    records = search(classes,"Search courses",["course_name","course_code","section_code"])
    if not records.empty:
        counts = records.groupby(["course_code","course_name"]).agg(meetings=("course_code","size"),sections=("section_code","nunique"),teaching_days=("teaching_date","nunique")).reset_index().sort_values("meetings",ascending=False)
        counts["course"] = counts.course_name+" · "+counts.course_code
        ranking(counts,"course","meetings",["sections","teaching_days"])
        table(counts,["course_name","course_code","meetings","sections","teaching_days"])
    else:
        st.info("No matching courses.")
with room:
    st.subheader("Room occupancy")
    st.caption("Occupied hours combine overlapping bookings within campus hours. Rooms include their campus to distinguish identical room numbers.")
    keys = ["teaching_date","room_id"]
    if not rooms.empty and not classes.empty:
        names = classes.groupby(keys).course_name.agg(lambda v:", ".join(sorted(set(v)))).rename("courses").reset_index()
        rooms = rooms.merge(names,on=keys,how="left")
    rows = search(rooms,"Search rooms or courses",["room_id","courses","teaching_date"])
    if not rows.empty:
        daily = rows.copy()
        daily["occupied_hours"] = (daily.occupied_minutes.astype(float)/60).round(1)
        daily["room_day"] = daily.room_id+" · "+daily.teaching_date.astype(str)
        ranking(daily,"room_day","occupied_hours",["class_count"]+(["courses"] if "courses" in daily else []))
        table(daily,["room_id","teaching_date","occupied_hours","utilization_percent","class_count","overlap_pair_count","courses"])
    else:
        st.info("No matching rooms.")
with faculty:
    st.subheader("Overlapping faculty bookings")
    st.caption("Each record pairs two meetings assigned to the same faculty member at overlapping times.")
    for side in ("left","right"):
        if not conflicts.empty and not classes.empty:
            lookup = classes.set_index(["bulletin_id","row_id"])
            conflicts = conflicts.join(lookup[["course_name","section_code","start_time","end_time"]].add_prefix(side+"_"),on=[side+"_bulletin_id",side+"_row_id"])
    cols = ["teaching_date","faculty_id","overlap_minutes",*[s+"_"+f for s in ("left","right") for f in ("course_name","section_code","start_time","end_time")]]
    table(search(conflicts,"Search faculty, courses or sections",cols),cols)
with review:
    st.subheader("Records needing review")
    st.caption("Findings refer to the latest bulletin for each teaching date. One row can have several findings. Rows with unresolved errors are excluded from the schedule.")
    cols = ["issue_code","course_name","course_code","section_code","teaching_date","explanation","ai_review","row_id"]
    rows = search(quality,"Search quality findings",cols)
    if not rows.empty:
        counts = rows.groupby("issue_code").size().reset_index(name="findings")
        counts["issue"] = counts.issue_code.str.replace("_"," ").str.capitalize()
        ranking(counts,"issue","findings",[])
    table(rows,cols)

with review:
    with st.expander("Assisted repair decisions"):
        st.caption("Only invalid rows appear here. Accepted corrections use values present in the row’s source cells.")
        table(tables.get("repairs", pd.DataFrame()), ["teaching_date","course","decision","model","correction","findings"])

with review:
    st.subheader("Invalid source rows")
    invalid = search(tables.get("invalid", pd.DataFrame()), "Search invalid rows", ["course_name","course_code","faculty_id","room_name","section_code","findings"])
    st.caption(f"{len(invalid)} rows excluded from the schedule for this selection. Findings list every failed check for each row.")
    table(invalid, ["teaching_date","row_id","course_name","course_code","section_code","faculty_id","room_name","campus","start_text","end_text","findings","ai_review","original_source"])
    if not invalid.empty:
        st.download_button("Download invalid rows",invalid.to_csv(index=False).encode(),"invalid-timetable-rows.csv","text/csv")
