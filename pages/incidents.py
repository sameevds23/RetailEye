import pandas as pd
import re
import streamlit as st

from modules.auth import current_role, is_developer
from modules.supabase_repository import download_evidence, list_incidents, list_video_runs, update_incident_status
from modules.ui import render_workspace_header

PAGE_SIZE = 9
_FORMATTED_PAGE_RE = re.compile(r"page\s+(\d+)\s+of\s+\d+", re.IGNORECASE)


def _normalize_gallery_page(value, page_count: int) -> int:
    """Coerce persisted selectbox state to an in-range page number."""
    if page_count <= 0:
        return 1
    candidate = None
    if isinstance(value, int) and not isinstance(value, bool):
        candidate = value
    elif isinstance(value, str):
        text = value.strip()
        if text.isdecimal():
            candidate = int(text)
        else:
            match = _FORMATTED_PAGE_RE.fullmatch(text)
            if match:
                candidate = int(match.group(1))
    if candidate is None:
        candidate = 1
    return min(max(candidate, 1), page_count)


def _on_gallery_page_change(page_count: int) -> None:
    st.session_state["gallery_page"] = _normalize_gallery_page(
        st.session_state.get("gallery_page_select"), page_count
    )


@st.cache_data(ttl=120, max_entries=256, show_spinner=False)
def _load_evidence(path: str) -> bytes:
    """Fetch private evidence server-side and briefly cache image bytes."""
    return download_evidence(path)


def _video_time(value) -> str:
    try:
        seconds = max(0, int(float(value or 0)))
    except (TypeError, ValueError):
        seconds = 0
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _event_badge(event_type: str) -> str:
    if event_type == "ENTRY":
        return '<span style="display:inline-block;padding:4px 9px;border-radius:16px;background:#F8E9E7;color:#A65450;font-size:11px;font-weight:700;letter-spacing:.04em">ENTRY</span>'
    return '<span style="display:inline-block;padding:4px 9px;border-radius:16px;background:#FBF1DD;color:#9A7028;font-size:11px;font-weight:700;letter-spacing:.04em">STAY</span>'


def _filter_incidents(data: list[dict], event: str, status: str, video: str, query: str) -> list[dict]:
    query_text = query.casefold().strip()
    def matches_video(row: dict) -> bool:
        if video in {"all", "All Videos"}:
            return True
        if video.startswith("run:"):
            return str(row.get("processing_run_id") or "") == video[4:]
        if video.startswith("name:"):
            return not row.get("processing_run_id") and (row.get("video_name") or row.get("video") or "Unknown video") == video[5:]
        # Keep compatibility with callers using the earlier filename-only filter.
        return (row.get("video_name") or row.get("video") or "Unknown video") == video
    return [row for row in data
            if (event == "All incidents" or row["event_type"] == event)
            and (status == "All statuses" or row["status"] == status)
            and matches_video(row)
            and query_text in " ".join((row["id"], str(row["zone"]), str(row["video"]))).casefold()]


@st.dialog("Incident evidence", width="large")
def _show_evidence(item: dict, image_bytes: bytes) -> None:
    st.markdown(f"**{item['event_type']}** · {item['zone']}")
    st.image(image_bytes, width="stretch", alt=f"CCTV evidence for {item['event_type']} in {item['zone']}")
    st.caption(f"{item['video']} · video time {_video_time(item.get('video_timestamp'))}")
    if st.button("Close evidence", key="close_evidence_dialog", width="content"):
        st.rerun()


def _render_card(item: dict) -> None:
    incident_id = str(item["id"])
    image_bytes = None
    image_path = item.get("evidence_path")
    image_error = False
    if image_path:
        try:
            image_bytes = _load_evidence(str(image_path))
        except Exception:
            image_error = True

    with st.container(border=True):
        if image_bytes:
            st.image(image_bytes, width="stretch", alt=f"CCTV evidence thumbnail for {item['event_type']} in {item['zone']}")
        else:
            message = "Evidence unavailable"
            detail = "This incident has no stored evidence path." if not image_path else "The private evidence image could not be loaded."
            st.markdown(
                '<div style="height:180px;display:flex;flex-direction:column;align-items:center;justify-content:center;'
                'border:1px solid #E5E9E3;border-radius:8px;background:#F7F7F2;color:#78827C">'
                f'<strong style="color:#26332F">{message}</strong><span style="font-size:12px;margin-top:5px">{detail}</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown(_event_badge(item["event_type"]), unsafe_allow_html=True)
        st.markdown(f"### {item['zone']}")
        st.markdown(f"**{item['video']}**")
        st.caption(f"Video time {_video_time(item.get('video_timestamp'))}")
        if image_bytes:
            if st.button("Inspect evidence", key="inspect_" + incident_id, width="stretch"):
                _show_evidence(item, image_bytes)
        elif image_error:
            st.caption("Evidence could not be retrieved from private storage.")

        status = item.get("status", "Pending")
        st.markdown(f'<span class="status {status.lower()}">{status}</span>', unsafe_allow_html=True)
        if is_developer():
            reviewed, dismissed = st.columns(2)
            with reviewed:
                if st.button("Mark Reviewed", key="review_" + incident_id, disabled=status == "Reviewed", width="stretch"):
                    try:
                        update_incident_status(incident_id, "Reviewed")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not update status ({type(exc).__name__}).")
            with dismissed:
                if st.button("Dismiss", key="dismiss_" + incident_id, disabled=status == "Dismissed", width="stretch"):
                    try:
                        update_incident_status(incident_id, "Dismissed")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not update status ({type(exc).__name__}).")
        with st.expander("Incident details"):
            st.markdown(f"**Incident ID:** `{incident_id}`")
            st.markdown(f"**Tracking ID:** `{item.get('tracking_id', '—')}`")
            st.markdown(f"**Recorded at:** {item.get('timestamp') or 'Unavailable'}")
            st.markdown(f"**Evidence path:** `{image_path or 'Unavailable'}`")


def render_incidents():
    role = current_role()
    if role not in {"Viewer", "Developer"}:
        st.error("Please sign in to view Incidents.")
        return
    render_workspace_header("Incidents")
    st.title("Incidents")
    description = "Review CCTV evidence, incident details and recorded video times."
    if role == "Developer":
        description += " Update each incident’s review status when appropriate."
    st.markdown(f'<p class="muted">{description}</p>', unsafe_allow_html=True)
    try:
        data = list_incidents()
    except Exception as exc:
        st.error(f"Could not load incidents from Supabase ({type(exc).__name__}).")
        return

    try:
        runs = list_video_runs()
    except Exception:
        runs = []
        st.info("Processing-run filters will be available after the approved database migration is applied.")
    video_labels = {"all": "All Videos"}
    for run in runs:
        run_id = str(run.get("id", ""))
        if run_id:
            timestamp = str(run.get("started_at") or "Processing time unavailable")
            video_labels[f"run:{run_id}"] = f"{run.get('video_name') or 'Unknown video'} · {timestamp}"
    legacy_names = sorted({
        str(row.get("video_name") or row.get("video") or "Unknown video")
        for row in data if not row.get("processing_run_id")
    }, key=str.casefold)
    for name in legacy_names:
        video_labels[f"name:{name}"] = f"{name} · Existing records"
    video_options = list(video_labels)
    selected_video = st.session_state.get("gallery_video_filter", "all")
    if selected_video not in video_options:
        st.session_state["gallery_video_filter"] = "all"
    a, b, c, d = st.columns([1, 1, 1.5, 2])
    with a:
        event = st.selectbox("Event type", ["All incidents", "ENTRY", "STAY"], key="gallery_event_filter")
    with b:
        status = st.selectbox("Review status", ["All statuses", "Pending", "Reviewed", "Dismissed"], key="gallery_status_filter")
    with c:
        video = st.selectbox("Video", video_options, key="gallery_video_filter", format_func=lambda value: video_labels[value])
    with d:
        query = st.text_input("Search incidents", placeholder="Zone, video filename or incident ID", key="gallery_search")

    shown = _filter_incidents(data, event, status, video, query)
    csv_rows = pd.DataFrame(data).drop(columns=["evidence_path"], errors="ignore").to_csv(index=False).encode("utf-8") if data else b""
    summary_left, summary_right = st.columns([3, 1])
    with summary_left:
        st.markdown(f'<div class="mono" style="margin:12px 0">{len(shown)} INCIDENTS · {len(data)} TOTAL</div>', unsafe_allow_html=True)
    with summary_right:
        if data:
            st.download_button("Export CSV", csv_rows, "retaileye_incidents.csv", "text/csv", width="stretch")
    page_count = (len(shown) + PAGE_SIZE - 1) // PAGE_SIZE
    raw_page = st.session_state.get("gallery_page")
    normalized_page = _normalize_gallery_page(raw_page, page_count)
    if raw_page != normalized_page:
        # Keep canonical app state separate from the selectbox's client state.
        st.session_state["gallery_page"] = normalized_page
    if not shown:
        message = "No incidents have been recorded yet." if not data else "No incidents match these filters."
        st.markdown(f'<div class="alert-note">{message}</div>', unsafe_allow_html=True)
        return

    widget_page = _normalize_gallery_page(st.session_state.get("gallery_page_select", normalized_page), page_count)
    if st.session_state.get("gallery_page_select") != widget_page:
        st.session_state["gallery_page_select"] = widget_page
    selected_page = st.selectbox(
        "Gallery page",
        range(1, page_count + 1),
        key="gallery_page_select",
        on_change=_on_gallery_page_change,
        args=(page_count,),
        format_func=lambda value: f"Page {value} of {page_count}",
    )
    page = _normalize_gallery_page(selected_page, page_count)
    st.session_state["gallery_page"] = page
    page_rows = shown[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    columns = st.columns(3, gap="medium")
    for index, item in enumerate(page_rows):
        with columns[index % 3]:
            _render_card(item)
