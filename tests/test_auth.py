import unittest
import secrets
from unittest.mock import patch

from modules import auth


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.key = secrets.token_urlsafe(48)
        self.viewer_password = secrets.token_urlsafe(24)
        self.developer_password = secrets.token_urlsafe(24)
        self.config = {
            "session_signing_key": self.key,
            "users": {
                "viewer": {"role": "Viewer", **auth.make_password_record(self.viewer_password, 100_000)},
                "developer": {"role": "Developer", **auth.make_password_record(self.developer_password, 100_000)},
            },
        }
        self.patch = patch.object(auth, "_auth_config", return_value=self.config)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_viewer_and_developer_credentials_create_signed_roles(self):
        viewer, developer = {}, {}
        self.assertTrue(auth.authenticate("viewer", self.viewer_password, viewer))
        self.assertEqual(auth.current_role(viewer), "Viewer")
        self.assertTrue(auth.authenticate("developer", self.developer_password, developer))
        self.assertEqual(auth.current_role(developer), "Developer")

    def test_incorrect_credentials_are_rejected(self):
        session = {}
        self.assertFalse(auth.authenticate("viewer", secrets.token_urlsafe(24), session))
        self.assertFalse(auth.authenticate("missing-user", self.viewer_password, session))
        self.assertEqual(session, {})

    def test_session_role_tampering_invalidates_signed_claim(self):
        session = {}
        auth.authenticate("viewer", self.viewer_password, session)
        session["auth_role"] = "Developer"
        self.assertIsNone(auth.current_role(session))

    def test_logout_clears_authentication_claims(self):
        session = {}
        auth.authenticate("developer", self.developer_password, session)
        auth.logout(session)
        self.assertIsNone(auth.current_role(session))


if __name__ == "__main__":
    unittest.main()
