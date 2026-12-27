import unittest
import logging
import os
import secrets
from unittest.mock import Mock, patch

from modules import supabase_repository as repo
from postgrest.exceptions import APIError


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
        chain.insert.assert_called_once_with({"video_name": "quiet.mp4", "status": "processing"})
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

    def test_run_insert_logs_safe_api_error_fields_and_reraises(self):
        chain = Mock()
        chain.insert.return_value = chain
        error = APIError({
            "code": "42501",
            "message": "permission denied; access_token=DO_NOT_LOG_TOKEN; see https://private.example/path?token=DO_NOT_LOG_URL",
            "details": "secret_key=DO_NOT_LOG_DETAILS",
            "hint": "check table permissions",
        })
        error.status_code = 403
        chain.execute.side_effect = error
        client = Mock()
        client.table.return_value = chain
        with patch.object(repo, "get_client", return_value=client):
            with self.assertLogs(repo.logger, level=logging.ERROR) as captured:
                with self.assertRaises(APIError):
                    repo.start_video_run("quiet.mp4")
        log_text = "\n".join(captured.output)
        self.assertIn("code=42501", log_text)
        self.assertIn("http_status=403", log_text)
        self.assertIn("Supabase start_video_run entered", log_text)
        self.assertIn(f"module={repo.__name__}", log_text)
        self.assertIn(f"source={repo.__file__}", log_text)
        self.assertIn("Supabase video-run insert is about to execute", log_text)
        self.assertIn("permission denied", log_text)
        self.assertIn("details=secret_key=[REDACTED]", log_text)
        self.assertNotIn("DO_NOT_LOG", log_text)
        self.assertNotIn("private.example", log_text)

    def test_client_uses_streamlit_server_secret_and_logs_only_its_source(self):
        fake_server_secret = secrets.token_urlsafe(40)
        fake_url = "https://supabase-project.invalid"
        with (
            patch.object(repo, "load_dotenv"),
            patch.object(repo, "_read_streamlit_supabase_config", return_value={"url": fake_url, "secret_key": fake_server_secret}),
            patch.dict(os.environ, {}, clear=True),
            patch.object(repo, "create_client", return_value=object()) as create_client,
            self.assertLogs(repo.logger, level=logging.INFO) as captured,
        ):
            result = repo.get_client()
        self.assertIsNotNone(result)
        self.assertEqual(create_client.call_args.args[:2], (fake_url, fake_server_secret))
        self.assertIn("Streamlit [supabase].secret_key", "\n".join(captured.output))
        self.assertNotIn(fake_server_secret, "\n".join(captured.output))

    def test_supabase_secret_environment_variable_takes_precedence_without_logging_value(self):
        env_secret = secrets.token_urlsafe(40)
        streamlit_secret = secrets.token_urlsafe(40)
        with (
            patch.object(repo, "load_dotenv"),
            patch.object(repo, "_read_streamlit_supabase_config", return_value={
                "url": "https://supabase-project.invalid", "secret_key": streamlit_secret,
            }),
            patch.dict(os.environ, {"SUPABASE_SECRET_KEY": env_secret}, clear=True),
            patch.object(repo, "create_client", return_value=object()) as create_client,
            self.assertLogs(repo.logger, level=logging.INFO) as captured,
        ):
            repo.get_client()
        self.assertEqual(create_client.call_args.args[1], env_secret)
        self.assertIn("SUPABASE_SECRET_KEY environment variable", "\n".join(captured.output))
        self.assertNotIn(env_secret, "\n".join(captured.output))
        self.assertNotIn(streamlit_secret, "\n".join(captured.output))


if __name__ == "__main__":
    unittest.main()
