import pandas as pd
import streamlit as st
from modules.supabase_repository import list_incidents
from modules.ui import render_workspace_header


def render_dashboard():
    render_workspace_header("Dashboard")
    st.markdown('<div class="eyebrow">Overview · Supabase records</div>', unsafe_allow_html=True)
    st.title("Good morning. Here’s your overview.")
    st.markdown('<p class="muted">A clear view of incidents generated from recorded footage.</p>', unsafe_allow_html=True)
    try:
        data = list_incidents()
    except Exception as exc:
        st.error(f"Could not load incidents from Supabase ({type(exc).__name__}). Check server-side configuration and connectivity.")
        data = []
    counts = {s: sum(item.get("status") == s for item in data) for s in ("Pending", "Reviewed", "Dismissed")}
    cols = st.columns(4)
    for col, (label, value, foot) in zip(cols, [("Total incidents", len(data), "Stored records"), ("Pending", counts["Pending"], "Awaiting review"), ("Reviewed", counts["Reviewed"], "Marked reviewed"), ("Dismissed", counts["Dismissed"], "Dismissed records")]):
        with col:
            st.markdown(f'<div class="metric-card"><div class="metric-label">{label}</div><div class="metric-value">{value:02}</div><div class="metric-foot">{foot}</div></div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    left, right = st.columns([1.55, 1])
    with left:
        st.markdown('<div class="panel-title">Recent incidents</div>', unsafe_allow_html=True)
        if data:
            df = pd.DataFrame(data[:5])[['id', 'event_type', 'zone', 'timestamp', 'status']].rename(columns={'id':'Incident','event_type':'Event','zone':'Zone','timestamp':'Timestamp','status':'Status'})
            st.dataframe(df, hide_index=True, width="stretch", height=238, alt="Five most recent stored incidents")
        else:
            st.markdown('<div class="muted">No incidents have been stored yet.</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="panel-title">Incident type breakdown</div>', unsafe_allow_html=True)
        types = pd.Series([item.get("event_type") for item in data]).value_counts().reindex(["ENTRY", "STAY"], fill_value=0)
        st.bar_chart(types, color="#789B82", height=180, alt="Stored ENTRY and STAY incident counts")
        st.markdown(f'<div class="muted">ENTRY <b style="color:#26332F">{types.ENTRY}</b> &nbsp; · &nbsp; STAY <b style="color:#26332F">{types.STAY}</b></div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    a, b = st.columns([1.25, 1])
    with a:
        st.markdown('<div class="panel-title">Monitoring overview</div>', unsafe_allow_html=True)
        st.markdown('<div class="note">● &nbsp;Ready for footage<br><span style="color:#78827C">Upload a recording in Monitor to process it locally.</span></div>', unsafe_allow_html=True)
    with b:
        st.markdown('<div class="panel-title">Recent activity</div><div class="muted">Incidents and review actions are stored in Supabase.</div>', unsafe_allow_html=True)
