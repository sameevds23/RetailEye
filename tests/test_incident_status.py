import unittest
from unittest.mock import Mock, patch

from modules import supabase_repository as repo


class IncidentStatusTests(unittest.TestCase):
    def test_allowed_status_values_are_persisted(self):
        chain = Mock()
        chain.update.return_value = chain
        chain.eq.return_value = chain
        chain.execute.return_value = Mock(data=[])
        client = Mock()
        client.table.return_value = chain
        with patch.object(repo, "get_client", return_value=client):
            for status in ("Pending", "Reviewed", "Dismissed"):
                repo.update_incident_status("test-id", status)
                update_payload = chain.update.call_args.args[0]
                self.assertEqual(update_payload["review_status"], status)
                self.assertIn("reviewed_at", update_payload)
                chain.eq.assert_called_with("id", "test-id")
        self.assertEqual(chain.execute.call_count, 3)

    def test_invalid_status_is_rejected_without_database_call(self):
        with patch.object(repo, "get_client") as get_client:
            with self.assertRaises(ValueError): repo.update_incident_status("test-id", "Unknown")
            get_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
