import unittest
from pathlib import Path
from modules.video_processor import process_video

class VideoValidationTests(unittest.TestCase):
    def test_rejects_unsupported_media_before_loading_cv(self):
        with self.assertRaisesRegex(ValueError, 'MP4, AVI, or MOV'):
            process_video(Path('clip.mkv'), [], 5, lambda event, jpeg: {})

if __name__ == '__main__': unittest.main()
