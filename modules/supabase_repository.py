"""Server-side Supabase access for incidents, zones, and private evidence."""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
import streamlit as st
from supabase import ClientOptions, create_client

logger = logging.getLogger(__name__)

_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
_AUTH_RE = re.compile(r"\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
_SUPABASE_KEY_RE = re.compile(r"\bsb_(?:secret|publishable)_[A-Za-z0-9_-]+\b", re.IGNORECASE)
_NAMED_SECRET_RE = re.compile(
    r"(?i)(\b(?:authorization|api[_-]?key|(?:supabase[_-]?)?secret[_-]?key|client[_-]?secret|access[_-]?token|refresh[_-]?token|token|secret|password|signature)\b\s*[\"']?\s*[:=]\s*[\"']?)([^\s,;\"'}]+)"
)


def _read_streamlit_supabase_config() -> dict[str, Any]:
    try:
        value = st.secrets.get("supabase", {})
        return dict(value) if value else {}
    except Exception:
        return {}


def _safe_error_text(value: Any, limit: int = 500) -> str | None:
    if value is None:
        return None
    if isinstance(value, (dict, list, tuple)):
        value = json.dumps(value, default=str, ensure_ascii=True)
    text = str(value)
    text = _URL_RE.sub("[URL REDACTED]", text)
    text = _AUTH_RE.sub("[AUTH REDACTED]", text)
    text = _JWT_RE.sub("[TOKEN REDACTED]", text)
    text = _SUPABASE_KEY_RE.sub("[KEY REDACTED]", text)
    text = _NAMED_SECRET_RE.sub(r"\1[REDACTED]", text)
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _supabase_api_error_fields(exc: Exception) -> dict[str, Any]:
    """Extract safe PostgREST diagnostics without serializing the request/client."""
    response = getattr(exc, "response", None)
    raw_status = getattr(exc, "status_code", None) or getattr(response, "status_code", None)
    if raw_status is None:
        raw = getattr(exc, "_raw_error", None)
        if isinstance(raw, dict):
            raw_status = raw.get("status") or raw.get("status_code")
    try:
        http_status = int(raw_status) if raw_status is not None else None
        if http_status is not None and not 100 <= http_status <= 599:
            http_status = None
    except (TypeError, ValueError):
        http_status = None
    return {
        "code": _safe_error_text(getattr(exc, "code", None), 100),
        "http_status": http_status,
        "message": _safe_error_text(getattr(exc, "message", None) or str(exc)),
        "details": _safe_error_text(getattr(exc, "details", None)),
        "hint": _safe_error_text(getattr(exc, "hint", None)),
    }


def get_client():
    load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")
    secrets_config = _read_streamlit_supabase_config()
    env_url = os.getenv("SUPABASE_URL")
    url = env_url or secrets_config.get("url")
    # The service role secret stays exclusively in this Python server module.
    env_secret_key = os.getenv("SUPABASE_SECRET_KEY")
    streamlit_secret_key = secrets_config.get("secret_key")
    legacy_key = os.getenv("SUPABASE_KEY")
    if env_secret_key:
        key, key_source = env_secret_key, "SUPABASE_SECRET_KEY environment variable"
    elif streamlit_secret_key:
        key, key_source = streamlit_secret_key, "Streamlit [supabase].secret_key"
    else:
        key, key_source = legacy_key, "SUPABASE_KEY environment variable fallback"
    if not url or not key:
        raise RuntimeError("Supabase configuration is missing SUPABASE_URL or a server-side key.")
    logger.info(
        "Supabase client configured url_source=%s key_source=%s",
        "SUPABASE_URL environment variable" if env_url else "Streamlit [supabase].url",
        key_source,
    )
    return create_client(url, key, options=ClientOptions(
        postgrest_client_timeout=5,
        postgrest_client_retry=False,
        storage_client_timeout=10,
    ))


def list_incidents() -> list[dict[str, Any]]:
    rows = get_client().table("incidents").select("*").order("created_at", desc=True).execute().data or []
    return [_normalize_incident(row) for row in rows]


def _normalize_incident(row: dict[str, Any]) -> dict[str, Any]:
    review_status = row.get("review_status", row.get("status", "Pending"))
    video_name = row.get("video_name") or row.get("video_filename") or row.get("video") or "Unknown video"
    return {
        **row,
        "id": str(row.get("id", "")),
        "event_type": row.get("event_type", "ENTRY"),
        "zone": row.get("zone_name", row.get("zone", "Restricted zone")),
        "tracking_id": row.get("tracking_id", "—"),
        "timestamp": row.get("created_at", row.get("timestamp", "")),
        "video_timestamp": row.get("video_timestamp", 0),
        "video": video_name,
        "video_name": video_name,
        "review_status": review_status,
        "status": review_status,
        "evidence_path": row.get("evidence_path"),
    }


def group_incidents_by_video(incidents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Summarize normalized incident rows without changing their source records."""
    grouped: dict[str, dict[str, Any]] = {}
    for incident in incidents:
        video_name = incident.get("video_name") or incident.get("video") or "Unknown video"
        summary = grouped.setdefault(video_name, {
            "video_name": video_name,
            "total": 0,
            "entry": 0,
            "stay": 0,
            "pending": 0,
        })
        summary["total"] += 1
        event_type = str(incident.get("event_type", "")).upper()
        if event_type == "ENTRY":
            summary["entry"] += 1
        elif event_type == "STAY":
            summary["stay"] += 1
        if incident.get("review_status", incident.get("status")) == "Pending":
            summary["pending"] += 1
    return sorted(grouped.values(), key=lambda item: item["video_name"].casefold())


def start_video_run(video_name: str) -> dict[str, Any]:
    logger.error("Supabase start_video_run entered module=%s source=%s", __name__, __file__)
    if not video_name.strip():
        raise ValueError("A source video filename is required.")
    payload = {
        "video_name": video_name,
        "status": "processing",
    }
    try:
        logger.error("Supabase video-run insert is about to execute")
        result = get_client().table("video_processing_runs").insert(payload).execute()
    except Exception as exc:
        fields = _supabase_api_error_fields(exc)
        logger.error(
            "Supabase video-run insert failed code=%s http_status=%s message=%s details=%s hint=%s",
            fields["code"] or "unavailable",
            fields["http_status"] if fields["http_status"] is not None else "unavailable",
            fields["message"] or "unavailable",
            fields["details"] or "unavailable",
            fields["hint"] or "unavailable",
        )
        raise
    if not result.data:
        raise RuntimeError("Supabase did not return the new video processing run.")
    return result.data[0]


def finish_video_run(run_id: str, *, entry_count: int, stay_count: int,
                     status: str = "completed") -> None:
    if status not in {"completed", "failed"}:
        raise ValueError("Unsupported video run status.")
    get_client().table("video_processing_runs").update({
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "total_incidents": entry_count + stay_count,
        "entry_count": entry_count,
        "stay_count": stay_count,
    }).eq("id", run_id).execute()


def list_video_runs() -> list[dict[str, Any]]:
    return get_client().table("video_processing_runs").select(
        "id,video_name,started_at,completed_at,status,total_incidents,entry_count,stay_count"
    ).order("started_at", desc=True).execute().data or []


def _normalize_zone(row: dict[str, Any]) -> dict[str, Any]:
    x_min, y_min = float(row.get("x_min", row.get("x", 0))), float(row.get("y_min", row.get("y", 0)))
    x_max = float(row.get("x_max", x_min + float(row.get("width", 1))))
    y_max = float(row.get("y_max", y_min + float(row.get("height", 1))))
    return {**row, "name": row.get("zone_name", row.get("name", "Restricted zone")),
            "x": x_min, "y": y_min, "width": x_max - x_min, "height": y_max - y_min,
            "x_min": x_min, "y_min": y_min, "x_max": x_max, "y_max": y_max}


def list_zones(video_name: str | None = None) -> list[dict[str, Any]]:
    query = get_client().table("zones").select("*").order("zone_name")
    if video_name is not None:
        query = query.eq("video_name", video_name)
    rows = query.execute().data or []
    zones = [_normalize_zone(row) for row in rows]
    logger.info("Supabase zones loaded count=%d video_filter=%s", len(zones), "all" if video_name is None else "current video")
    return zones


def save_zone(zone: dict[str, Any], *, video_name: str | None = None) -> dict[str, Any]:
    video_name = video_name or zone.get("video_name")
    if not video_name:
        raise ValueError("A video_name is required when saving a zone.")
    x_min = float(zone.get("x_min", zone.get("x", 0)))
    y_min = float(zone.get("y_min", zone.get("y", 0)))
    x_max = float(zone.get("x_max", x_min + float(zone.get("width", 1))))
    y_max = float(zone.get("y_max", y_min + float(zone.get("height", 1))))
    payload = {"video_name": video_name, "zone_name": zone.get("zone_name", zone.get("name", "Restricted zone")),
               "x_min": x_min, "y_min": y_min, "x_max": x_max, "y_max": y_max}
    result = get_client().table("zones").insert(payload).execute()
    return _normalize_zone(result.data[0]) if result.data else _normalize_zone(payload)


def delete_zone(zone_id: str) -> None:
    get_client().table("zones").delete().eq("id", zone_id).execute()


def update_incident_status(incident_id: str, status: str) -> None:
    if status not in {"Pending", "Reviewed", "Dismissed"}:
        raise ValueError("Unsupported incident status")
    reviewed_at = datetime.now(timezone.utc).isoformat() if status != "Pending" else None
    get_client().table("incidents").update({"review_status": status, "reviewed_at": reviewed_at}).eq("id", incident_id).execute()


def save_incident(event: dict[str, Any], *, video_name: str, evidence_jpeg: bytes,
                  processing_run_id: str | None = None) -> dict[str, Any]:
    client = get_client()
    evidence_path = f"incidents/{uuid4().hex}.jpg"
    uploaded = False
    payload = {
        "event_type": event["event_type"],
        "zone_id": str(event["zone_id"]),
        "zone_name": event["zone"],
        "tracking_id": str(event["tracking_id"]),
        "video_timestamp": float(event["video_timestamp"]),
        "video_name": video_name,
        "evidence_path": evidence_path,
        "review_status": "Pending",
        "reviewed_at": None,
    }
    if processing_run_id is not None:
        payload["processing_run_id"] = processing_run_id
    try:
        client.storage.from_("evidence").upload(evidence_path, evidence_jpeg, {"content-type": "image/jpeg", "upsert": "false"})
        uploaded = True
        result = client.table("incidents").insert(payload).execute()
    except Exception as exc:
        logger.error("Supabase incident persistence failed event_type=%s zone_id=%s error_type=%s",
                     event.get("event_type"), event.get("zone_id"), type(exc).__name__)
        # Avoid leaving an unreferenced evidence object when the DB insert fails.
        if uploaded:
            try:
                client.storage.from_("evidence").remove([evidence_path])
            except Exception as cleanup_exc:
                logger.error("Supabase evidence rollback failed error_type=%s", type(cleanup_exc).__name__)
        raise
    incident = _normalize_incident(result.data[0]) if result.data else _normalize_incident(payload)
    logger.info("Supabase incident saved event_type=%s zone_id=%s", event.get("event_type"), event.get("zone_id"))
    return incident


def download_evidence(path: str) -> bytes:
    return get_client().storage.from_("evidence").download(path)

