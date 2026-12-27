import unittest
from unittest.mock import Mock, patch

from modules import supabase_repository as repo


class VideoRunRepositoryTests(unittest.TestCase):
    def test_new_run_is_created_and_finished_with_zero_counts(self):
        chain = Mock()
        chain.insert.return_value = chain
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = Mock(data=[{"id": "run-1", "video_name": "quiet.mp4"}])
        client = Mock()
        client.table.return_value = chain
        with patch.object(repo, "get_client", return_value=client):
            run = repo.start_video_run("quiet.mp4")
            repo.finish_video_run(run["id"], entry_count=0, stay_count=0)
        client.table.assert_called_with("video_processing_runs")
        self.assertEqual(chain.insert.call_args.args[0]["video_name"], "quiet.mp4")
        self.assertEqual(chain.update.call_args.args[0]["total_incidents"], 0)
        self.assertEqual(chain.update.call_args.args[0]["status"], "completed")

    def test_run_status_and_counts_can_record_partial_failure(self):
        chain = Mock()
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = Mock(data=[])
        client = Mock()
        client.table.return_value = chain
        with patch.object(repo, "get_client", return_value=client):
            repo.finish_video_run("run-1", entry_count=2, stay_count=1, status="failed")
        payload = chain.update.call_args.args[0]
        self.assertEqual(payload["status"], "failed")
        self.assertEqual(payload["total_incidents"], 3)


if __name__ == "__main__":
    unittest.main()
