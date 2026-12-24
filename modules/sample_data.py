"""Clearly labelled sample records for the Phase 1 interface demonstration."""
from datetime import datetime, timedelta

def get_incidents():
    now = datetime.now().replace(second=0, microsecond=0)
    rows = [
        ("RE-024", "store_close_sample.mp4", "ENTRY", "Stockroom", "T-014", 18, "Pending"),
        ("RE-023", "aisle_demo_clip.mov", "STAY", "Electronics", "T-008", 53, "Reviewed"),
        ("RE-022", "front_door_sample.avi", "ENTRY", "Staff Only", "T-021", 126, "Pending"),
        ("RE-021", "store_close_sample.mp4", "STAY", "Stockroom", "T-005", 194, "Dismissed"),
        ("RE-020", "aisle_demo_clip.mov", "ENTRY", "Electronics", "T-011", 263, "Reviewed"),
        ("RE-019", "front_door_sample.avi", "STAY", "Staff Only", "T-017", 318, "Pending"),
    ]
    return [dict(id=i, video=v, event_type=t, zone=z, tracking_id=tr, timestamp=(now-timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M"), status=s, sample=True) for i,v,t,z,tr,m,s in rows]
