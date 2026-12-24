"""Video-time restricted-zone transition rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Zone:
    name: str
    x: float
    y: float
    width: float
    height: float
    zone_id: str | None = None

    def contains_percent(self, x: float, y: float) -> bool:
        return self.x <= x <= min(100.0, self.x + self.width) and self.y <= y <= min(100.0, self.y + self.height)

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "Zone":
        return cls(str(value.get("name") or value.get("zone_name") or "Restricted zone"),
                   float(value.get("x", 0)), float(value.get("y", 0)),
                   float(value.get("width", value.get("w", 1))), float(value.get("height", value.get("h", 1))),
                   str(value["id"]) if value.get("id") is not None else None)


@dataclass
class _TrackZoneState:
    inside: bool = False
    inside_frames: int = 0
    outside_frames: int = 0
    entry_time: float | None = None
    stay_alerted: bool = False
    initialized: bool = False
    armed_outside: bool = False


@dataclass
class ZoneEventEngine:
    zones: list[Zone]
    linger_seconds: float = 15
    confirmation_frames: int = 2
    _states: dict[tuple[int, int], _TrackZoneState] = field(default_factory=dict)

    @property
    def active_stay_timers(self) -> int:
        return sum(1 for state in self._states.values()
                   if state.inside and state.entry_time is not None and not state.stay_alerted)

    def update(self, tracking_id: int, bottom_center_px: tuple[float, float], frame_size: tuple[int, int], video_time: float) -> list[dict[str, Any]]:
        """Return newly triggered events for one observed track/frame.

        Frame dimensions are (width, height); ``video_time`` is derived from
        the source video's frame index/FPS, never wall-clock processing time.
        """
        width, height = frame_size
        if width <= 0 or height <= 0:
            return []
        px, py = bottom_center_px
        point = (px * 100.0 / width, py * 100.0 / height)
        events: list[dict[str, Any]] = []
        for zone_index, zone in enumerate(self.zones):
            state = self._states.setdefault((zone_index, int(tracking_id)), _TrackZoneState())
            now_inside = zone.contains_percent(*point)
            if not state.initialized:
                state.initialized = True
                if now_inside:
                    # Entry was not observed, so do not invent ENTRY. Start a
                    # dwell timer so an already-present person can still STAY.
                    state.inside = True
                    state.entry_time = float(video_time)
                else:
                    state.outside_frames = 1
            elif now_inside:
                state.inside_frames += 1
                state.outside_frames = 0
                if not state.inside and state.armed_outside and state.inside_frames >= self.confirmation_frames:
                    state.inside = True
                    state.armed_outside = False
                    state.entry_time = float(video_time)
                    state.stay_alerted = False
                    events.append({"event_type": "ENTRY", "zone": zone.name, "zone_id": zone.zone_id, "tracking_id": int(tracking_id), "video_timestamp": float(video_time)})
            else:
                state.outside_frames += 1
                state.inside_frames = 0
                if state.inside and state.outside_frames >= self.confirmation_frames:
                    state.inside = False
                    state.armed_outside = True
                    state.entry_time = None
                    state.stay_alerted = False
                elif not state.inside and state.outside_frames >= self.confirmation_frames:
                    state.armed_outside = True

            if state.inside and not state.stay_alerted and state.entry_time is not None and video_time - state.entry_time >= self.linger_seconds:
                state.stay_alerted = True
                events.append({"event_type": "STAY", "zone": zone.name, "zone_id": zone.zone_id, "tracking_id": int(tracking_id), "video_timestamp": float(video_time)})
        return events

