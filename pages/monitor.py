import tempfile
from pathlib import Path
import streamlit as st
from modules.supabase_repository import delete_zone, list_zones, save_incident, save_zone
from modules.ui import render_workspace_header
from modules.video_processor import process_video


def _size(n):
    return f"{n / 1024 / 1024:.1f} MB" if n else "0 MB"


def render_monitor():
    render_workspace_header("Monitor")
    st.markdown('<div class="eyebrow">Recorded footage · Phase 2</div>', unsafe_allow_html=True)
    st.title("Monitor")
    st.markdown('<p class="muted">Process local footage and configure restricted areas.</p>', unsafe_allow_html=True)
    st.session_state.setdefault("video_bytes", None)
    st.session_state.setdefault("video_meta", None)
    col, info = st.columns([1.7, 1], gap="large")
    with col:
        st.markdown('<div class="panel-title">CCTV footage</div>', unsafe_allow_html=True)
        up = st.file_uploader("Upload a recording", type=["mp4", "avi", "mov"], help="MP4, AVI or MOV · processed locally")
        if up is not None and (st.session_state.video_meta is None or st.session_state.video_meta["name"] != up.name or st.session_state.video_meta["size"] != up.size):
            st.session_state.video_bytes = up.getvalue()
            st.session_state.video_meta = {"name": up.name, "size": up.size, "type": up.type}
        meta = st.session_state.video_meta
        if meta and st.session_state.video_bytes:
            st.video(st.session_state.video_bytes, format=meta["type"] or None, alt="Selected recorded CCTV footage")
            st.markdown(f'<div class="muted"><b style="color:#26332F">{meta["name"]}</b> &nbsp; · &nbsp; {_size(meta["size"])}</div>', unsafe_allow_html=True)
            if st.button("Remove current upload", key="remove_upload"):
                st.session_state.video_bytes = None; st.session_state.video_meta = None; st.rerun()
        else:
            st.markdown('<div class="alert-note">Choose an MP4, AVI or MOV file to preview it here.</div>', unsafe_allow_html=True)
    with info:
        st.markdown('<div class="panel-title">Session status</div>', unsafe_allow_html=True)
        st.markdown('<div class="note">● &nbsp;CPU processing<br><span style="color:#78827C">YOLO11n person detection with ByteTrack.</span></div>', unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<div class="panel-title">Video information</div>', unsafe_allow_html=True)
        if meta:
            st.markdown(f'<div class="muted">Filename<br><b style="color:#26332F">{meta["name"]}</b><br><br>File size<br><b style="color:#26332F">{_size(meta["size"])}</b></div>', unsafe_allow_html=True)
        else: st.markdown('<div class="muted">No recording selected.</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown('<div class="panel-title">Processing controls</div>', unsafe_allow_html=True)
        linger = st.selectbox("Lingering threshold · time before a STAY alert", [5, 10, 15, 20, 30], index=2, format_func=lambda x: f"{x} seconds", key="monitor_linger")
        if st.button("Start processing", disabled=not bool(meta and st.session_state.video_bytes), width="stretch"):
            try:
                zones = list_zones(video_name=meta["name"])
                if not zones:
                    st.warning("Add and save at least one restricted zone before processing.")
                else:
                    progress_bar = st.progress(0, text="Starting CPU video processing…")
                    status = st.empty()
                    def save_event(event, jpeg):
                        return save_incident(event, video_name=meta["name"], evidence_jpeg=jpeg)
                    def on_progress(done, total, seconds):
                        if total: progress_bar.progress(min(1.0, done / total), text=f"Processed {done:,} of {total:,} frames · video time {seconds:.1f}s")
                        status.info("Person detection and tracking are running on the video timeline.")
                    with tempfile.NamedTemporaryFile(suffix=Path(meta["name"]).suffix.lower(), delete=False) as temp:
                        temp.write(st.session_state.video_bytes)
                        temp_path = temp.name
                    try:
                        result = process_video(temp_path, zones, linger, save_event, on_progress)
                    finally:
                        Path(temp_path).unlink(missing_ok=True)
                    progress_bar.progress(1.0, text=f"Finished · {result.frame_count:,} frames · {result.duration_seconds:.1f}s of video")
                    st.success(f"Processing complete. {len(result.incidents)} incident(s) saved with evidence.")
                    st.session_state["last_processing"] = {"frames": result.frame_count, "duration": result.duration_seconds, "incidents": len(result.incidents), "tracks": result.unique_tracks}
            except Exception as exc:
                st.error(f"Processing failed ({type(exc).__name__}). Check the selected video, model availability, and Supabase connectivity.")
        if st.session_state.get("last_processing"):
            result = st.session_state.last_processing
            st.caption(f"Last run: {result['frames']:,} frames · {result['duration']:.1f}s video · {result['tracks']} tracked person track(s) · {result['incidents']} incident(s)")
    with right:
        st.markdown('<div class="panel-title">Restricted zones</div>', unsafe_allow_html=True)
        try:
            zones = list_zones(video_name=meta["name"] if meta else None)
        except Exception as exc:
            zones = []
            st.error(f"Could not load zones from Supabase ({type(exc).__name__}).")
        with st.form("zone_form", clear_on_submit=True):
            name = st.text_input("Zone name", placeholder="e.g. Stockroom")
            c1, c2 = st.columns(2)
            with c1: x = st.number_input("Left (x)", 0, 99, 10); y = st.number_input("Top (y)", 0, 99, 10)
            with c2: width = st.number_input("Width", 1, 100, 30); height = st.number_input("Height", 1, 100, 25)
            add = st.form_submit_button("＋ Add zone", width="stretch")
        if add:
            if not name.strip(): st.warning("Enter a zone name first.")
            elif x + width > 100 or y + height > 100: st.warning("The rectangle must fit within the 0–100 frame coordinates.")
            elif not meta: st.warning("Select a recording first so this zone is saved for that video.")
            else:
                try: save_zone({"name": name.strip(), "x": x, "y": y, "width": width, "height": height}, video_name=meta["name"]); st.rerun()
                except Exception as exc: st.error(f"Could not save zone ({type(exc).__name__}).")
        if zones:
            st.caption("Coordinates are percentages of the video frame. Person zone checks use the bottom centre of each box.")
            preview = '<div style="height:160px;position:relative;overflow:hidden;border:1px solid #D9E1D9;border-radius:7px;background:repeating-linear-gradient(0deg,#F8FAF7,#F8FAF7 39px,#E8EEE7 40px),repeating-linear-gradient(90deg,transparent,transparent 39px,#E8EEE7 40px)">'
            for z in zones:
                zx, zy = float(z.get("x", 0)), float(z.get("y", 0)); zw = min(float(z.get("width", z.get("w", 1))), 100-zx); zh = min(float(z.get("height", z.get("h", 1))), 100-zy)
                preview += f'<div style="position:absolute;box-sizing:border-box;left:{zx}%;top:{zy}%;width:{zw}%;height:{zh}%;border:2px solid #789B82;background:rgba(120,155,130,.18);font-size:10px;color:#36543D;padding:2px 4px">{z.get("name", "Zone")}</div>'
            st.markdown(preview + '</div>', unsafe_allow_html=True)
            for i, zone in enumerate(zones):
                a, b = st.columns([4, 1]); a.markdown(f"**{zone.get('name', 'Zone')}** <span class='mono'>x {zone.get('x')} · y {zone.get('y')} · w {zone.get('width', zone.get('w'))} · h {zone.get('height', zone.get('h'))}</span>", unsafe_allow_html=True)
                if b.button("Remove", key=f"zone_remove_{zone.get('id', i)}"):
                    try: delete_zone(str(zone["id"])); st.rerun()
                    except Exception as exc: st.error(f"Could not delete zone ({type(exc).__name__}).")
        else:
            st.markdown('<div class="alert-note">No zones configured. Add a rectangle to define a restricted area.</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="panel-title">Alert preview</div><div class="alert-note">Alerts are saved as ENTRY or STAY incidents during processing.</div>', unsafe_allow_html=True)
