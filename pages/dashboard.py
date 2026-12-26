import streamlit as st

from modules.supabase_repository import group_incidents_by_video, list_incidents
from modules.ui import render_workspace_header
from pages.incidents import _load_evidence, _video_time


def _navigate_to_incidents(status: str | None = None, incident_id: str | None = None,
                           video_name: str = "All Videos") -> None:
    st.session_state["main_navigation"] = "Incidents"
    st.session_state["gallery_event_filter"] = "All incidents"
    st.session_state["gallery_status_filter"] = status or "All statuses"
    st.session_state["gallery_search"] = incident_id or ""
    st.session_state["gallery_video_filter"] = video_name
    st.session_state["gallery_page"] = 1


def _evidence_thumb(item: dict, key: str) -> None:
    path = item.get("evidence_path")
    if path:
        try:
            image = _load_evidence(str(path))
            st.image(image, width="stretch", alt=f"CCTV evidence for {item['event_type']} in {item['zone']}")
            return
        except Exception:
            pass
    st.markdown(
        '<div style="height:125px;display:flex;align-items:center;justify-content:center;'
        'border:1px solid #E5E9E3;border-radius:8px;background:#F7F7F2;color:#78827C">'
        '<span>Evidence unavailable</span></div>',
        unsafe_allow_html=True,
    )


def _incident_tile(item: dict, key: str) -> None:
    with st.container(border=True):
        _evidence_thumb(item, key)
        event_class = "entry" if item["event_type"] == "ENTRY" else "stay"
        st.markdown(
            f'<span class="dashboard-event {event_class}">{item["event_type"]}</span> '
            f'<span class="status {item["status"].lower()}">{item["status"]}</span>',
            unsafe_allow_html=True,
        )
        st.markdown(f"**{item['zone']}**")
        st.caption(f"{item['video']} · {_video_time(item.get('video_timestamp'))}")
        if st.button("View incident →", key="open_" + key, width="stretch",
                     on_click=_navigate_to_incidents, args=("All statuses", str(item["id"]))):
            pass


def render_dashboard():
    render_workspace_header("Dashboard")
    st.markdown('<div class="eyebrow">Overview · Supabase records</div>', unsafe_allow_html=True)
    st.title("Good morning. Here’s your overview.")
    st.markdown('<p class="muted">See recent activity, review attention and incident trends.</p>', unsafe_allow_html=True)
    try:
        data = list_incidents()
    except Exception as exc:
        st.error(f"Could not load incidents from Supabase ({type(exc).__name__}). Check server-side configuration and connectivity.")
        return

    counts = {status: sum(row.get("status") == status for row in data)
              for status in ("Pending", "Reviewed", "Dismissed")}
    metrics = [
        ("Total Incidents", len(data), "All stored incidents", None),
        ("Pending", counts["Pending"], "Awaiting review", "Pending"),
        ("Reviewed", counts["Reviewed"], "Reviewed incidents", "Reviewed"),
        ("Dismissed", counts["Dismissed"], "Dismissed incidents", "Dismissed"),
    ]
    cols = st.columns(4)
    for index, (col, (label, value, foot, target_status)) in enumerate(zip(cols, metrics)):
        with col:
            with st.container(border=True):
                st.markdown(f'<div class="metric-label">{label}</div><div class="metric-value">{value:02}</div><div class="metric-foot">{foot}</div>', unsafe_allow_html=True)
                st.button("Open →", key=f"dashboard_metric_{index}", width="stretch",
                          on_click=_navigate_to_incidents, args=(target_status, None))

    pending = [row for row in data if row.get("status") == "Pending"][:3]
    st.markdown("<br>", unsafe_allow_html=True)
    title_col, action_col = st.columns([3, 1])
    with title_col:
        st.markdown(f'<div class="panel-title">Review Attention <span class="mono">· {counts["Pending"]} pending</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="muted">These incidents are waiting for a reviewer.</div>', unsafe_allow_html=True)
    with action_col:
        if counts["Pending"]:
            st.button("View all pending →", key="view_all_pending", width="stretch",
                      on_click=_navigate_to_incidents, args=("Pending", None))
    if pending:
        cols = st.columns(3)
        for index, item in enumerate(pending):
            with cols[index]:
                _incident_tile(item, f"pending_{item['id']}")
    else:
        st.markdown('<div class="note">No incidents are waiting for review.</div>', unsafe_allow_html=True)

    recent = data[:3]
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="panel-title">Recent incidents</div>', unsafe_allow_html=True)
    if recent:
        cols = st.columns(3)
        for index, item in enumerate(recent):
            with cols[index]:
                _incident_tile(item, f"recent_{item['id']}")
    else:
        st.markdown('<div class="alert-note">No incidents have been recorded yet. Process a recording in Monitor to get started.</div>', unsafe_allow_html=True)

    entry_count = sum(row.get("event_type") == "ENTRY" for row in data)
    stay_count = sum(row.get("event_type") == "STAY" for row in data)
    total = len(data)
    st.markdown("<br>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown('<div class="panel-title">Incident type breakdown</div>', unsafe_allow_html=True)
        st.caption("Event counts and share of all stored incidents")
        for label, count, color in (("ENTRY", entry_count, "#789B82"), ("STAY", stay_count, "#D5A34F")):
            percentage = (count / total * 100) if total else 0
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin:13px 0 5px">'
                f'<b>{label}</b><span class="mono">{count} · {percentage:.1f}%</span></div>'
                f'<div style="height:8px;border-radius:5px;background:#EAF1E9;overflow:hidden">'
                f'<div style="height:100%;width:{percentage:.2f}%;background:{color};border-radius:5px"></div></div>',
                unsafe_allow_html=True,
            )

    by_video = group_incidents_by_video(data)
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="panel-title">Incidents by Video</div>', unsafe_allow_html=True)
    if by_video:
        for index, summary in enumerate(by_video):
            video_col, counts_col, action_col = st.columns([2.2, 2.8, 1])
            with video_col:
                st.markdown(f"**{summary['video_name']}**")
            with counts_col:
                st.caption(
                    f"{summary['total']} total · {summary['entry']} ENTRY · "
                    f"{summary['stay']} STAY · {summary['pending']} pending"
                )
            with action_col:
                st.button(
                    "View incidents →", key=f"dashboard_video_{index}", width="stretch",
                    on_click=_navigate_to_incidents, args=(None, None, summary["video_name"]),
                )
    else:
        st.markdown('<div class="alert-note">No video groups are available yet.</div>', unsafe_allow_html=True)
