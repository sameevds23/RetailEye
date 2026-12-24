import pandas as pd
import streamlit as st
from modules.supabase_repository import download_evidence, list_incidents, update_incident_status
from modules.ui import render_workspace_header


def render_incidents():
    render_workspace_header("Incidents")
    st.markdown('<div class="eyebrow">Review queue · Supabase records</div>', unsafe_allow_html=True)
    st.title("Incidents")
    st.markdown('<p class="muted">Review alerts generated from processed recordings.</p>', unsafe_allow_html=True)
    try:
        data = list_incidents()
    except Exception as exc:
        st.error(f"Could not load incidents from Supabase ({type(exc).__name__}).")
        return
    a, b, c = st.columns([1, 1, 2])
    with a: event = st.selectbox("Event type", ["All events", "ENTRY", "STAY"])
    with b: status = st.selectbox("Review status", ["All statuses", "Pending", "Reviewed", "Dismissed"])
    with c: query = st.text_input("Search", placeholder="Incident ID, zone or video filename")
    shown = [x for x in data if (event == "All events" or x["event_type"] == event) and (status == "All statuses" or x["status"] == status) and query.lower() in (x["id"] + str(x["zone"]) + str(x["video"])).lower()]
    st.markdown(f'<div class="mono" style="margin:12px 0">{len(shown)} INCIDENTS</div>', unsafe_allow_html=True)
    if data:
        csv_rows = pd.DataFrame(data).drop(columns=["evidence_path"], errors="ignore").to_csv(index=False).encode("utf-8")
        st.download_button("Export incidents as CSV", csv_rows, "retaileye_incidents.csv", "text/csv")
    if not shown:
        st.markdown('<div class="alert-note">No incidents match these filters.</div>', unsafe_allow_html=True)
        return
    for item in shown:
        key = str(item["id"])
        with st.container(border=True):
            x, y, z = st.columns([3, 2, 1.45])
            with x:
                st.markdown(f"**{key}** &nbsp; `{item['event_type']}` &nbsp; · &nbsp; {item['zone']}<div class='muted'>{item['video']} &nbsp; · &nbsp; Tracking {item['tracking_id']} &nbsp; · &nbsp; {item['timestamp']} &nbsp; · &nbsp; video {float(item.get('video_timestamp') or 0):.2f}s</div>", unsafe_allow_html=True)
            with y:
                st.markdown(f'<span class="status {item["status"].lower()}">{item["status"]}</span>', unsafe_allow_html=True)
            with z:
                if st.button("Details", key="detail_" + key): st.session_state["detail"] = key
                if item["status"] != "Reviewed" and st.button("Mark reviewed", key="review_" + key):
                    try: update_incident_status(key, "Reviewed"); st.rerun()
                    except Exception as exc: st.error(f"Status update failed ({type(exc).__name__}).")
                if item["status"] != "Dismissed" and st.button("Dismiss", key="dismiss_" + key):
                    try: update_incident_status(key, "Dismissed"); st.rerun()
                    except Exception as exc: st.error(f"Status update failed ({type(exc).__name__}).")
        if st.session_state.get("detail") == key:
            with st.expander(f"Incident details · {key}", expanded=True):
                if item.get("evidence_path"):
                    try:
                        st.image(download_evidence(item["evidence_path"]), caption="Private incident evidence", alt=f"Evidence frame for {item['event_type']} alert in {item['zone']}", width="stretch")
                    except Exception as exc:
                        st.warning(f"Evidence could not be loaded ({type(exc).__name__}).")
                else:
                    st.caption("No evidence path is available for this incident.")
                st.json({k: v for k, v in item.items() if k != "evidence_path"})
                if st.button("Close details", key="close_" + key): del st.session_state["detail"]; st.rerun()
