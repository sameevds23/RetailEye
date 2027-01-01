from pathlib import Path
import hashlib
import logging
import streamlit as st
from modules.auth import is_developer
from modules.local_video import (
    clear_selected_video,
    delete_video_file,
    hash_uploaded_file,
    load_settings,
    make_video_metadata,
    persist_uploaded_file,
    resolve_video_path,
    save_settings,
    video_information,
)
from modules.supabase_repository import (
    delete_zone,
    finish_video_run,
    list_zones,
    save_incident,
    save_zone,
    start_video_run,
)
from modules.ui import render_workspace_header
from modules.video_processor import process_video

logger = logging.getLogger(__name__)


def _size(n):
    return f"{n / 1024 / 1024:.1f} MB" if n else "0 MB"


def _duration(seconds):
    if seconds is None:
        return "Unavailable"
    total = max(0, int(seconds))
    return f"{total // 60:02d}:{total % 60:02d}"


def _extract_zone_frame(video_path, max_width=560, max_height=360):
    """Return a proportional RGB PIL preview of the first decodable video frame."""
    import cv2
    from PIL import Image

    capture = cv2.VideoCapture(str(video_path))
    try:
        if not capture.isOpened():
            return None
        ok, frame = capture.read()
        if not ok or frame is None or frame.size == 0:
            return None
        source_height, source_width = frame.shape[:2]
        scale = min(1.0, max_width / source_width, max_height / source_height)
        display_width = max(1, round(source_width * scale))
        display_height = max(1, round(source_height * scale))
        if (display_width, display_height) != (source_width, source_height):
            interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
            frame = cv2.resize(frame, (display_width, display_height), interpolation=interpolation)
        return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        capture.release()


def _rectangle_to_zone_percent(rectangle, canvas_width, canvas_height, background_fit=None):
    """Convert a Fabric rectangle into clamped video-frame percentage bounds."""
    if not isinstance(rectangle, dict) or canvas_width <= 0 or canvas_height <= 0:
        return None
    try:
        width = float(rectangle["width"]) * abs(float(rectangle.get("scaleX", 1)))
        height = float(rectangle["height"]) * abs(float(rectangle.get("scaleY", 1)))
        left = float(rectangle["left"])
        top = float(rectangle["top"])
        origin_offsets = {"left": 0.0, "top": 0.0, "center": 0.5, "right": 1.0, "bottom": 1.0}
        left -= origin_offsets.get(str(rectangle.get("originX", "left")).lower(), 0.0) * width
        top -= origin_offsets.get(str(rectangle.get("originY", "top")).lower(), 0.0) * height
        x1, x2 = sorted((left, left + width))
        y1, y2 = sorted((top, top + height))
        if background_fit:
            scale_x = float(background_fit.get("scale_x", 1))
            scale_y = float(background_fit.get("scale_y", 1))
            if scale_x <= 0 or scale_y <= 0:
                return None
            x1, x2 = ((x1 - float(background_fit.get("offset_x", 0))) / scale_x,
                      (x2 - float(background_fit.get("offset_x", 0))) / scale_x)
            y1, y2 = ((y1 - float(background_fit.get("offset_y", 0))) / scale_y,
                      (y2 - float(background_fit.get("offset_y", 0))) / scale_y)
            image_width = float(background_fit.get("natural_width", canvas_width))
            image_height = float(background_fit.get("natural_height", canvas_height))
        else:
            image_width, image_height = float(canvas_width), float(canvas_height)
        if image_width <= 0 or image_height <= 0:
            return None
        x1, x2 = max(0.0, min(image_width, x1)), max(0.0, min(image_width, x2))
        y1, y2 = max(0.0, min(image_height, y1)), max(0.0, min(image_height, y2))
        if x2 <= x1 or y2 <= y1:
            return None
        return {
            "x": x1 / image_width * 100,
            "y": y1 / image_height * 100,
            "width": (x2 - x1) / image_width * 100,
            "height": (y2 - y1) / image_height * 100,
        }
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def _remove_selected_video():
    relative_path = st.session_state.get("video_path")
    delete_video_file(relative_path)
    settings = load_settings()
    clear_selected_video(settings, relative_path)
    save_settings(settings)
    st.session_state["video_path"] = None
    st.session_state["video_meta"] = None
    st.session_state["video_hash"] = None
    st.session_state["monitor_upload_version"] = st.session_state.get("monitor_upload_version", 0) + 1


def render_monitor():
    if not is_developer():
        st.error("Developer access is required to open Monitor.")
        return
    render_workspace_header("Monitor")
    st.title("Monitor")
    st.markdown('<p class="muted">Process local footage and configure restricted areas.</p>', unsafe_allow_html=True)
    st.session_state.setdefault("video_meta", None)
    st.session_state.setdefault("monitor_upload_version", 0)
    col, info = st.columns([1.7, 1], gap="large")
    with col:
        st.markdown('<div class="panel-title">CCTV footage</div>', unsafe_allow_html=True)
        upload_key = f"monitor_video_upload_{st.session_state['monitor_upload_version']}"
        up = st.file_uploader("Upload a recording", type=["mp4", "avi", "mov"], help="MP4, AVI or MOV · processed locally", key=upload_key)
        if up is not None:
            try:
                uploaded_hash = hash_uploaded_file(up)
                current_relative_path = st.session_state.get("video_path")
                current_file = resolve_video_path(current_relative_path)
                current_hash = st.session_state.get("video_hash")
                if current_file is not None and current_file.is_file() and current_hash == uploaded_hash:
                    pass
                else:
                    old_relative_path = current_relative_path
                    relative_path, uploaded_hash = persist_uploaded_file(up)
                    settings = load_settings()
                    if old_relative_path and old_relative_path != relative_path and not settings.get("keep_uploads", False):
                        delete_video_file(old_relative_path)
                    st.session_state["video_path"] = relative_path
                    st.session_state["video_hash"] = uploaded_hash
                    st.session_state["video_meta"] = make_video_metadata(relative_path, up.name)
                    settings["selected_video_path"] = relative_path
                    settings["selected_video_name"] = up.name
                    save_settings(settings)
            except Exception as exc:
                st.error(f"Could not save the selected recording locally ({type(exc).__name__}).")

        meta = st.session_state.get("video_meta")
        relative_path = st.session_state.get("video_path")
        video_path = resolve_video_path(relative_path)
        if meta and (video_path is None or not video_path.is_file()):
            missing_name = meta.get("name", "The selected recording")
            settings = load_settings()
            clear_selected_video(settings, relative_path)
            save_settings(settings)
            st.session_state["video_path"] = None
            st.session_state["video_meta"] = None
            st.session_state["video_hash"] = None
            meta = None
            st.warning(f"The previously selected video '{missing_name}' is no longer available. Upload a recording to continue.")
        notice = st.session_state.pop("missing_video_notice", None)
        if notice:
            st.warning(f"The previously selected video '{notice}' could not be restored because its local file is missing.")

        if meta and video_path:
            video_info = video_information(video_path)
            st.video(str(video_path), format=meta["type"] or None, alt="Selected recorded CCTV footage")
            st.markdown(f'<div class="muted"><b style="color:#26332F">{meta["name"]}</b> &nbsp; · &nbsp; {_size(meta["size"])}</div>', unsafe_allow_html=True)
            if st.button("Remove current upload", key="remove_upload", on_click=_remove_selected_video):
                pass
        else:
            st.markdown('<div class="alert-note">Choose an MP4, AVI or MOV file to preview it here.</div>', unsafe_allow_html=True)
    with info:
        st.markdown('<div class="panel-title">Session status</div>', unsafe_allow_html=True)
        st.markdown('<div class="note">● &nbsp;CPU processing<br><span style="color:#78827C">YOLO11n person detection with ByteTrack.</span></div>', unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<div class="panel-title">Video information</div>', unsafe_allow_html=True)
        if meta:
            resolution = "Unavailable"
            if video_info and video_info.get("width") and video_info.get("height"):
                resolution = f'{video_info["width"]} × {video_info["height"]}'
            fps_text = f'{video_info["fps"]:.2f} FPS' if video_info and video_info.get("fps") else "Unavailable"
            st.markdown(f'<div class="muted">Filename<br><b style="color:#26332F">{meta["name"]}</b><br><br>File size<br><b style="color:#26332F">{_size(meta["size"])}</b><br><br>Duration<br><b style="color:#26332F">{_duration(video_info.get("duration") if video_info else None)}</b><br><br>Resolution<br><b style="color:#26332F">{resolution}</b><br><br>Frame rate<br><b style="color:#26332F">{fps_text}</b></div>', unsafe_allow_html=True)
        else: st.markdown('<div class="muted">No recording selected.</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown('<div class="panel-title">Processing controls</div>', unsafe_allow_html=True)
        linger = st.selectbox("Lingering threshold · time before a STAY alert", [5, 10, 15, 20, 30], index=2, format_func=lambda x: f"{x} seconds", key="monitor_linger")
        if st.button("Start processing", disabled=not bool(meta and video_path and video_path.is_file()), width="stretch"):
            run = None
            saved_event_counts = {"ENTRY": 0, "STAY": 0}
            failure_stage = ["load restricted zones"]
            try:
                zones = list_zones(video_name=meta["name"])
                if not zones:
                    st.warning("Add and save at least one restricted zone before processing.")
                else:
                    failure_stage[0] = "create processing run"
                    run = start_video_run(meta["name"])
                    progress_bar = st.progress(0, text="Starting CPU video processing…")
                    status = st.empty()
                    def save_event(event, jpeg):
                        failure_stage[0] = "save incident evidence and record"
                        saved = save_incident(
                            event,
                            video_name=meta["name"],
                            evidence_jpeg=jpeg,
                            processing_run_id=str(run["id"]),
                        )
                        event_type = str(saved.get("event_type", event.get("event_type", ""))).upper()
                        if event_type in saved_event_counts:
                            saved_event_counts[event_type] += 1
                        failure_stage[0] = "OpenCV decode and YOLO11n/ByteTrack processing"
                        return saved
                    def on_progress(done, total, seconds):
                        if total: progress_bar.progress(min(1.0, done / total), text=f"Processed {done:,} of {total:,} frames · video time {seconds:.1f}s")
                        status.info("Person detection and tracking are running on the video timeline.")
                    failure_stage[0] = "OpenCV decode and YOLO11n/ByteTrack processing"
                    result = process_video(video_path, zones, linger, save_event, on_progress)
                    failure_stage[0] = "save processing-run summary"
                    finish_video_run(
                        str(run["id"]),
                        entry_count=saved_event_counts["ENTRY"],
                        stay_count=saved_event_counts["STAY"],
                    )
                    progress_bar.progress(1.0, text=f"Finished · {result.frame_count:,} frames · {result.duration_seconds:.1f}s of video")
                    st.success(f"Processing complete. {len(result.incidents)} incident(s) saved with evidence.")
                    st.session_state["last_processing"] = {"frames": result.frame_count, "duration": result.duration_seconds, "incidents": len(result.incidents), "tracks": result.unique_tracks}
            except Exception as exc:
                if run is not None:
                    try:
                        finish_video_run(
                            str(run["id"]),
                            entry_count=saved_event_counts["ENTRY"],
                            stay_count=saved_event_counts["STAY"],
                            status="failed",
                        )
                    except Exception as run_exc:
                        logger.error("Could not mark processing run failed exception_type=%s", type(run_exc).__name__)
                cause = exc.__cause__
                logger.error(
                    "CCTV processing failed stage=%s exception_type=%s cause_type=%s",
                    failure_stage[0], type(exc).__name__, type(cause).__name__ if cause else "none",
                )
                if isinstance(exc, RuntimeError) and isinstance(cause, ImportError):
                    detail = f"A required video dependency could not load ({getattr(cause, 'name', None) or type(cause).__name__})."
                elif isinstance(exc, FileNotFoundError):
                    detail = "A local video or model-weight file could not be found."
                elif isinstance(exc, ValueError):
                    detail = str(exc)
                else:
                    detail = "Check the Streamlit server logs for the failure stage and exception details."
                st.error(f"Processing failed during {failure_stage[0]} ({type(exc).__name__}). {detail}")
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
        if meta and video_path:
            video_token = hashlib.sha256(
                f"{meta['name']}:{st.session_state.get('video_hash') or video_path}".encode("utf-8")
            ).hexdigest()[:12]
            frame_cache_key = (str(video_path), video_path.stat().st_mtime_ns, video_path.stat().st_size)
            if st.session_state.get("monitor_zone_frame_key") != frame_cache_key:
                try:
                    st.session_state["monitor_zone_frame"] = _extract_zone_frame(video_path)
                    st.session_state["monitor_zone_frame_key"] = frame_cache_key
                except Exception as exc:
                    st.session_state["monitor_zone_frame"] = None
                    st.session_state["monitor_zone_frame_key"] = frame_cache_key
                    logger.warning("Could not extract zone-selection frame exception_type=%s", type(exc).__name__)
            frame = st.session_state.get("monitor_zone_frame")
            if frame is None:
                st.warning("A frame could not be decoded for zone selection. Use the manual coordinate fallback below.")
            else:
                st.caption("Drag once over the video frame to mark a restricted area. Save one rectangle at a time.")
                try:
                    from streamlit_drawable_canvas import st_canvas
                except ImportError:
                    st.warning("The drawing component is unavailable. Use the manual coordinate fallback below.")
                else:
                    revision_key = f"monitor_zone_canvas_revision_{video_token}"
                    st.session_state.setdefault(revision_key, 0)
                    canvas_result = st_canvas(
                        fill_color="rgba(214, 111, 71, 0.20)",
                        stroke_width=2,
                        stroke_color="#D66F47",
                        background_image=frame,
                        background_image_fit="contain",
                        update_streamlit=True,
                        height=frame.height,
                        width=frame.width,
                        drawing_mode="rect",
                        key=f"monitor_zone_canvas_{video_token}_{st.session_state[revision_key]}",
                    )
                    json_data = getattr(canvas_result, "json_data", None)
                    objects = json_data.get("objects", []) if isinstance(json_data, dict) else []
                    if not isinstance(objects, list):
                        objects = []
                    rectangles = [
                        obj for obj in objects
                        if isinstance(obj, dict)
                        and str(obj.get("type", "")).lower() in {"rect", "labeledrect"}
                    ]
                    last_saved_key = f"monitor_zone_last_saved_{video_token}"
                    if not rectangles:
                        st.session_state.pop(last_saved_key, None)
                    zone_name = st.text_input(
                        "Zone name", placeholder="e.g. Stockroom", key=f"monitor_zone_name_{video_token}"
                    )
                    if st.button("＋ Save Zone", key=f"monitor_save_zone_{video_token}", width="stretch"):
                        if not zone_name.strip():
                            st.warning("Enter a zone name first.")
                        elif not meta:
                            st.warning("Select a recording first so this zone is saved for that video.")
                        elif len(rectangles) != 1:
                            st.warning("Draw exactly one valid rectangle before saving the zone.")
                        else:
                            zone_bounds = _rectangle_to_zone_percent(
                                rectangles[0], frame.width, frame.height,
                                getattr(canvas_result, "background_fit", None),
                            )
                            if zone_bounds is None:
                                st.warning("The rectangle must have a visible area inside the video frame.")
                            else:
                                fingerprint = (
                                    zone_name.strip(), *(round(zone_bounds[key], 6) for key in ("x", "y", "width", "height"))
                                )
                                if st.session_state.get(last_saved_key) == fingerprint:
                                    st.warning("That zone was already saved. Draw a new rectangle to save another zone.")
                                else:
                                    try:
                                        save_zone({"name": zone_name.strip(), **zone_bounds}, video_name=meta["name"])
                                        st.session_state[last_saved_key] = fingerprint
                                        st.session_state[revision_key] += 1
                                        st.rerun()
                                    except Exception as exc:
                                        st.error(f"Could not save zone ({type(exc).__name__}).")
        else:
            st.info("Select a recording to draw a zone over its video frame.")

        with st.expander("Manual coordinate entry (fallback)"):
            with st.form("zone_form", clear_on_submit=True):
                manual_name = st.text_input("Zone name", placeholder="e.g. Stockroom", key="manual_zone_name")
                c1, c2 = st.columns(2)
                with c1: x = st.number_input("Left (x)", 0, 99, 10); y = st.number_input("Top (y)", 0, 99, 10)
                with c2: width = st.number_input("Width", 1, 100, 30); height = st.number_input("Height", 1, 100, 25)
                add = st.form_submit_button("＋ Add zone", width="stretch")
            if add:
                if not manual_name.strip(): st.warning("Enter a zone name first.")
                elif x + width > 100 or y + height > 100: st.warning("The rectangle must fit within the 0–100 frame coordinates.")
                elif not meta: st.warning("Select a recording first so this zone is saved for that video.")
                else:
                    try: save_zone({"name": manual_name.strip(), "x": x, "y": y, "width": width, "height": height}, video_name=meta["name"]); st.rerun()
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
