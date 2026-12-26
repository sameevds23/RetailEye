import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules import local_video


class FakeUpload(io.BytesIO):
    def __init__(self, name, content):
        super().__init__(content)
        self.name = name


class LocalVideoPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.uploads = self.root / "uploads"
        self.config = self.root / "config" / "settings.json"
        self.patches = [
            patch.object(local_video, "ROOT", self.root),
            patch.object(local_video, "UPLOADS_DIR", self.uploads),
            patch.object(local_video, "CONFIG_PATH", self.config),
        ]
        for item in self.patches:
            item.start()
        self.addCleanup(self._stop_patches)

    def _stop_patches(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_retained_video_restores_by_exact_relative_reference(self):
        relative, digest = local_video.persist_uploaded_file(FakeUpload("camera.mp4", b"video-bytes"))
        local_video.save_settings({"keep_uploads": True, "selected_video_path": relative, "selected_video_name": "camera.mp4"})
        state = {}
        local_video.initialize_video_session(state)
        self.assertEqual(state["video_path"], relative)
        self.assertEqual(state["video_meta"]["name"], "camera.mp4")
        self.assertEqual(state["video_hash"], digest)
        self.assertNotIn("video_bytes", state)
        local_video.initialize_video_session(state)
        self.assertTrue(local_video.resolve_video_path(relative).is_file())

    def test_nonretained_video_is_cleaned_on_next_session_and_reference_cleared(self):
        relative, _ = local_video.persist_uploaded_file(FakeUpload("session.avi", b"video-bytes"))
        local_video.save_settings({"keep_uploads": False, "selected_video_path": relative, "selected_video_name": "session.avi"})
        state = {}
        local_video.initialize_video_session(state)
        self.assertFalse(local_video.resolve_video_path(relative).exists())
        self.assertIsNone(state["video_path"])
        self.assertNotIn("selected_video_path", local_video.load_settings())

    def test_replacement_selection_restores_the_new_video_not_an_older_upload(self):
        old_path, _ = local_video.persist_uploaded_file(FakeUpload("camera.mp4", b"older-video"))
        new_path, new_hash = local_video.persist_uploaded_file(FakeUpload("camera.mp4", b"newer-video"))
        self.assertNotEqual(old_path, new_path)
        local_video.save_settings({"keep_uploads": True, "selected_video_path": new_path, "selected_video_name": "camera.mp4"})
        state = {}
        local_video.initialize_video_session(state)
        self.assertEqual(state["video_path"], new_path)
        self.assertEqual(state["video_hash"], new_hash)

    def test_missing_retained_video_clears_stale_reference_and_reports_name(self):
        relative = "uploads/missing.mov"
        local_video.save_settings({"keep_uploads": True, "selected_video_path": relative, "selected_video_name": "missing.mov"})
        state = {}
        local_video.initialize_video_session(state)
        self.assertEqual(state["missing_video_notice"], "missing.mov")
        self.assertNotIn("selected_video_path", local_video.load_settings())
        self.assertIsNone(state["video_path"])

    def test_path_traversal_cannot_escape_uploads_directory(self):
        self.assertIsNone(local_video.resolve_video_path("uploads/../../outside.mp4"))


if __name__ == "__main__":
    unittest.main()
