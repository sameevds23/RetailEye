import builtins
import logging
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from modules import video_processor


class VideoDependencyImportTests(unittest.TestCase):
    def _assert_import_failure_is_logged(self, dependency):
        original_import = builtins.__import__
        failure = ImportError(f"{dependency} failed in isolated import test")

        def import_with_failure(name, globals=None, locals=None, fromlist=(), level=0):
            if name == dependency:
                raise failure
            if name == "cv2":
                return object()
            if name == "ultralytics":
                return SimpleNamespace(YOLO=object())
            return original_import(name, globals, locals, fromlist, level)

        with patch("builtins.__import__", side_effect=import_with_failure):
            with self.assertLogs(video_processor.logger, level=logging.ERROR) as captured:
                with self.assertRaisesRegex(RuntimeError, "Video processing dependencies are not installed") as raised:
                    video_processor._load_cv_dependencies()

        self.assertIs(raised.exception.__cause__, failure)
        self.assertEqual(len(captured.records), 1)
        self.assertIsNotNone(captured.records[0].exc_info)
        self.assertIs(captured.records[0].exc_info[0], ImportError)
        self.assertIn(f"dependency={dependency}", captured.output[0])
        self.assertIn(str(failure), captured.output[0])

    def test_logs_opencv_import_error_and_traceback(self):
        self._assert_import_failure_is_logged("cv2")

    def test_logs_ultralytics_import_error_and_traceback(self):
        self._assert_import_failure_is_logged("ultralytics")


if __name__ == "__main__":
    unittest.main()
