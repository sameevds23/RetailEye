import unittest
from unittest.mock import Mock, patch

from modules import supabase_repository as repo
from pages.incidents import _filter_incidents


class IncidentVideoGroupingTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            repo._normalize_incident({"id": "1", "video_name": "front.mp4", "event_type": "ENTRY", "review_status": "Pending"}),
            repo._normalize_incident({"id": "2", "video_name": "front.mp4", "event_type": "STAY", "review_status": "Reviewed"}),
            repo._normalize_incident({"id": "3", "video_name": "aisle.avi", "event_type": "ENTRY", "review_status": "Pending"}),
            repo._normalize_incident({"id": "4", "video_name": None, "event_type": "STAY", "review_status": "Dismissed"}),
        ]

    def test_groups_preserve_overall_total_and_count_per_video(self):
        groups = {group["video_name"]: group for group in repo.group_incidents_by_video(self.rows)}
        self.assertEqual(sum(group["total"] for group in groups.values()), len(self.rows))
        self.assertEqual(groups["front.mp4"], {"video_name": "front.mp4", "total": 2, "entry": 1, "stay": 1, "pending": 1})
        self.assertEqual(groups["aisle.avi"]["entry"], 1)
        self.assertEqual(groups["Unknown video"]["stay"], 1)

    def test_video_filter_isolated_and_all_videos_returns_everything(self):
        selected = _filter_incidents(self.rows, "All incidents", "All statuses", "front.mp4", "")
        self.assertEqual([row["id"] for row in selected], ["1", "2"])
        self.assertEqual(len(_filter_incidents(self.rows, "All incidents", "All statuses", "All Videos", "")), 4)

    def test_repeated_filename_runs_can_be_filtered_independently(self):
        repeated = [
            {**self.rows[0], "processing_run_id": "run-a"},
            {**self.rows[1], "processing_run_id": "run-b", "video_name": "front.mp4", "video": "front.mp4"},
        ]
        self.assertEqual(
            [row["processing_run_id"] for row in _filter_incidents(repeated, "All incidents", "All statuses", "run:run-a", "")],
            ["run-a"],
        )

    def test_new_incident_insert_uses_source_video_and_does_not_delete_previous_rows(self):
        chain = Mock()
        chain.insert.return_value = chain
        chain.execute.return_value = Mock(data=[{
            "id": "new", "video_name": "backroom.mov", "event_type": "ENTRY", "review_status": "Pending"
        }])
        client = Mock()
        client.table.return_value = chain
        storage = Mock()
        client.storage.from_.return_value = storage
        with patch.object(repo, "get_client", return_value=client):
            result = repo.save_incident(
                {"event_type": "ENTRY", "zone_id": "z1", "zone": "Backroom", "tracking_id": 3, "video_timestamp": 4.5},
                video_name="backroom.mov", evidence_jpeg=b"jpeg", processing_run_id="run-new",
            )
        self.assertEqual(chain.insert.call_args.args[0]["video_name"], "backroom.mov")
        self.assertEqual(chain.insert.call_args.args[0]["processing_run_id"], "run-new")
        self.assertEqual(result["video_name"], "backroom.mov")
        self.assertFalse(chain.delete.called)


if __name__ == "__main__":
    unittest.main()
