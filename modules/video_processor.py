"""CPU video processing with YOLO11n person detection and ByteTrack."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path
from typing import Callable

from modules.zone_rules import Zone, ZoneEventEngine

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".mp4", ".avi", ".mov"}


@dataclass
class ProcessingResult:
    frame_count: int
    fps: float
    duration_seconds: float
    incidents: list[dict]
    unique_tracks: int


def _load_cv_dependencies():
    try:
        import cv2
    except ImportError as exc:
        logger.exception("Video dependency import failed dependency=cv2 error=%s", exc)
        raise RuntimeError("Video processing dependencies are not installed. Install the Phase 2 requirements.") from exc
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        logger.exception("Video dependency import failed dependency=ultralytics error=%s", exc)
        raise RuntimeError("Video processing dependencies are not installed. Install the Phase 2 requirements.") from exc
    return cv2, YOLO


def process_video(path: str | Path, zones: list[dict], linger_seconds: float,
                  save_incident: Callable[[dict, bytes], dict],
                  progress: Callable[[int, int, float], None] | None = None) -> ProcessingResult:
    """Process a recorded video; ``save_incident(event, jpeg_bytes)`` persists each alert."""
    video_path = Path(path)
    if video_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("Choose a recorded MP4, AVI, or MOV file.")
    cv2, YOLO = _load_cv_dependencies()
    model = YOLO("yolo11n.pt")
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise ValueError("OpenCV could not decode this video file.")
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
    if fps <= 0:
        fps = 25.0
    total = max(0, int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0))
    engine = ZoneEventEngine([Zone.from_mapping(z) for z in zones], linger_seconds=float(linger_seconds))
    zone_observations = [0 for _ in engine.zones]
    incidents: list[dict] = []
    frame_index = 0
    tracked_ids: set[int] = set()
    confirmed_entries = 0
    generated_events = 0
    log_every_frames = max(1, int(fps * 5))
    zone_summary = [f"{i}:{zone.name}[{zone.x:g},{zone.y:g},{zone.x + zone.width:g},{zone.y + zone.height:g}]" for i, zone in enumerate(engine.zones)]
    logger.info("Incident pipeline started zones_loaded=%d zones=%s fps=%.3f linger_seconds=%.3f frames=%d",
                len(engine.zones), zone_summary, fps, float(linger_seconds), total)
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            height, width = frame.shape[:2]
            video_time = frame_index / fps
            # COCO class 0 is person. persist maintains ByteTrack state across frames.
            results = model.track(frame, persist=True, tracker="bytetrack.yaml", classes=[0], device="cpu", verbose=False)
            boxes = results[0].boxes if results else None
            if boxes is not None and boxes.id is not None:
                ids = boxes.id.int().cpu().tolist()
                tracked_ids.update(int(track_id) for track_id in ids)
                coords = boxes.xyxy.cpu().tolist()
                for tracking_id, (x1, y1, x2, y2) in zip(ids, coords):
                    center = ((x1 + x2) / 2.0, y2)
                    center_percent = (center[0] * 100.0 / width, center[1] * 100.0 / height)
                    for zone_index, zone in enumerate(engine.zones):
                        if zone.contains_percent(*center_percent):
                            zone_observations[zone_index] += 1
                    events = engine.update(tracking_id, center, (width, height), video_time)
                    for event in events:
                        generated_events += 1
                        if event["event_type"] == "ENTRY":
                            confirmed_entries += 1
                        logger.info("Zone event generated type=%s zone_id=%s zone=%s tracking_id=%s video_timestamp=%.3f",
                                    event["event_type"], event.get("zone_id"), event["zone"], tracking_id, video_time)
                        annotated = frame.copy()
                        cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)), (65, 150, 90), 2)
                        ok_jpg, encoded = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
                        if not ok_jpg:
                            raise RuntimeError("Could not encode an incident evidence frame.")
                        try:
                            saved = save_incident(event, encoded.tobytes())
                        except Exception as exc:
                            logger.error("Incident repository call failed event_type=%s zone_id=%s tracking_id=%s error_type=%s",
                                         event["event_type"], event.get("zone_id"), tracking_id, type(exc).__name__)
                            raise
                        incidents.append(saved)
                        logger.info("Incident persistence callback succeeded event_type=%s zone_id=%s tracking_id=%s",
                                    event["event_type"], event.get("zone_id"), tracking_id)
            frame_index += 1
            if progress and (frame_index % max(1, int(fps)) == 0 or frame_index == total):
                progress(frame_index, total, video_time)
            if frame_index % log_every_frames == 0:
                counts = {f"{i}:{zone.name}": zone_observations[i] for i, zone in enumerate(engine.zones)}
                logger.info("Incident pipeline progress frames=%d/%d tracked_ids=%d inside_detections_by_zone=%s confirmed_entries=%d active_stay_timers=%d generated_events=%d saved_incidents=%d",
                            frame_index, total, len(tracked_ids), counts, confirmed_entries,
                            engine.active_stay_timers, generated_events, len(incidents))
    finally:
        capture.release()
    counts = {f"{i}:{zone.name}": zone_observations[i] for i, zone in enumerate(engine.zones)}
    logger.info("Incident pipeline finished frames=%d tracked_ids=%d inside_detections_by_zone=%s confirmed_entries=%d active_stay_timers=%d generated_events=%d saved_incidents=%d",
                frame_index, len(tracked_ids), counts, confirmed_entries,
                engine.active_stay_timers, generated_events, len(incidents))
    return ProcessingResult(frame_index, fps, frame_index / fps, incidents, len(tracked_ids))

