"""Local video persistence and restoration for the Streamlit Monitor."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import re
from pathlib import Path
from typing import Any, MutableMapping
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
UPLOADS_DIR = ROOT / "uploads"
CONFIG_PATH = ROOT / "config" / "settings.json"
SUPPORTED_EXTENSIONS = {".mp4", ".avi", ".mov"}


def load_settings() -> dict[str, Any]:
    try:
        value = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(settings: dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def resolve_video_path(relative_path: str | None) -> Path | None:
    if not relative_path:
        return None
    candidate = Path(relative_path)
    if candidate.is_absolute():
        return None
    root = ROOT.resolve()
    resolved = (root / candidate).resolve()
    uploads_root = UPLOADS_DIR.resolve()
    if resolved == uploads_root or uploads_root not in resolved.parents:
        return None
    if resolved.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return None
    return resolved


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_uploaded_file(upload: Any) -> str:
    digest = hashlib.sha256()
    upload.seek(0)
    for chunk in iter(lambda: upload.read(1024 * 1024), b""):
        digest.update(chunk)
    upload.seek(0)
    return digest.hexdigest()


def persist_uploaded_file(upload: Any) -> tuple[str, str]:
    original_name = Path(str(upload.name).replace("\\", "/")).name
    safe_name = re.sub(r"[^A-Za-z0-9._ -]", "_", original_name).strip(" .") or "recording.mp4"
    suffix = Path(safe_name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError("Choose an MP4, AVI, or MOV recording.")
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    destination = UPLOADS_DIR / f"{uuid4().hex[:12]}_{safe_name}"
    digest = hashlib.sha256()
    upload.seek(0)
    try:
        with destination.open("xb") as target:
            for chunk in iter(lambda: upload.read(1024 * 1024), b""):
                target.write(chunk)
                digest.update(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        upload.seek(0)
    return destination.relative_to(ROOT).as_posix(), digest.hexdigest()


def delete_video_file(relative_path: str | None) -> bool:
    path = resolve_video_path(relative_path)
    if path is None or not path.is_file():
        return False
    path.unlink()
    return True


def make_video_metadata(relative_path: str, filename: str | None = None) -> dict[str, Any] | None:
    path = resolve_video_path(relative_path)
    if path is None or not path.is_file():
        return None
    name = filename or path.name.split("_", 1)[-1]
    return {
        "name": name,
        "size": path.stat().st_size,
        "type": mimetypes.guess_type(name)[0] or "video/mp4",
        "path": relative_path,
    }


def video_information(path: Path) -> dict[str, Any] | None:
    try:
        import cv2
    except ImportError:
        return None
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            return None
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
        frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration = frames / fps if fps > 0 else None
        return {"width": width, "height": height, "fps": fps, "duration": duration}
    finally:
        capture.release()


def clear_selected_video(settings: dict[str, Any], expected_path: str | None = None) -> None:
    current = settings.get("selected_video_path")
    if expected_path is None or current == expected_path:
        settings.pop("selected_video_path", None)
        settings.pop("selected_video_name", None)


def initialize_video_session(session_state: MutableMapping[str, Any]) -> None:
    """Restore retained footage once per Streamlit browser session.

    A non-retained path is only a cleanup marker: remove it at the next new
    session, never restore it. The per-session guard prevents normal reruns
    from deleting the active upload.
    """
    if session_state.get("_video_session_initialized"):
        return
    settings = load_settings()
    relative_path = settings.get("selected_video_path")
    if relative_path:
        path = resolve_video_path(str(relative_path))
        retained = bool(settings.get("keep_uploads", False))
        if retained and path is not None and path.is_file():
            name = settings.get("selected_video_name")
            session_state["video_path"] = str(relative_path)
            session_state["video_meta"] = make_video_metadata(str(relative_path), name)
            session_state["video_hash"] = _sha256_file(path)
        else:
            name = settings.get("selected_video_name") or Path(str(relative_path)).name
            if not retained:
                delete_video_file(str(relative_path))
            else:
                session_state["missing_video_notice"] = name
            clear_selected_video(settings, str(relative_path))
            save_settings(settings)
    session_state.setdefault("video_path", None)
    session_state.setdefault("video_meta", None)
    session_state.setdefault("video_hash", None)
    session_state["_video_session_initialized"] = True
