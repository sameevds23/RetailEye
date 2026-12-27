import unittest
import secrets
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from modules import auth
from pages.incidents import _normalize_gallery_page


class IncidentPaginationTests(unittest.TestCase):
    def test_integer_state_is_preserved_when_in_range(self):
        self.assertEqual(_normalize_gallery_page(3, 5), 3)

    def test_numeric_string_state_is_normalized(self):
        self.assertEqual(_normalize_gallery_page("3", 5), 3)

    def test_formatted_string_state_is_normalized_and_clamped(self):
        self.assertEqual(_normalize_gallery_page("Page 7 of 10", 4), 4)

    def test_missing_or_invalid_state_falls_back_to_first_page(self):
        for value in (None, "not a page", "", -2, 0, 2.5, True, [], {}):
            with self.subTest(value=value):
                self.assertEqual(_normalize_gallery_page(value, 4), 1)

    def test_out_of_range_integer_is_clamped(self):
        self.assertEqual(_normalize_gallery_page(8, 4), 4)

    def test_empty_results_always_use_first_page(self):
        self.assertEqual(_normalize_gallery_page("Page 4 of 9", 0), 1)

    def test_filters_clamp_persisted_page_before_widget_and_empty_results_reset_it(self):
        password = secrets.token_urlsafe(24)
        config = {
            "session_signing_key": secrets.token_urlsafe(48),
            "users": {"viewer": {"role": "Viewer", **auth.make_password_record(password, 100_000)}},
        }
        records = [
            {
                "id": str(index),
                "event_type": "ENTRY",
                "zone": "Door",
                "video": "cam-a.mp4" if index < 10 else "cam-b.mp4",
                "video_name": "cam-a.mp4" if index < 10 else "cam-b.mp4",
                "status": "Pending",
                "review_status": "Pending",
                "tracking_id": str(index),
                "timestamp": "test",
                "video_timestamp": index,
                "evidence_path": None,
            }
            for index in range(12)
        ]
        with (
            patch.object(auth, "_auth_config", return_value=config),
            patch("pages.incidents.list_incidents", return_value=records),
            patch("pages.incidents.list_video_runs", return_value=[]),
        ):
            app_path = Path(__file__).resolve().parents[1] / "app.py"
            at = AppTest.from_file(str(app_path), default_timeout=30)
            self.assertTrue(auth.authenticate("viewer", password, at.session_state))
            at.session_state["main_navigation"] = "Incidents"
            at.session_state["gallery_page"] = "2"
            at.run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["gallery_page"], 2)
            self.assertEqual(at.selectbox(key="gallery_page_select").value, 2)
            at.selectbox(key="gallery_page_select").set_value(1).run()
            self.assertEqual(at.session_state["gallery_page"], 1)
            at.selectbox(key="gallery_page_select").set_value(2).run()
            self.assertEqual(at.session_state["gallery_page"], 2)

            at.selectbox(key="gallery_video_filter").set_value("name:cam-b.mp4").run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["gallery_page"], 1)

            at.selectbox(key="gallery_event_filter").set_value("STAY").run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["gallery_page"], 1)
            self.assertFalse(any(widget.key == "gallery_page_select" for widget in at.selectbox))


if __name__ == "__main__":
    unittest.main()
