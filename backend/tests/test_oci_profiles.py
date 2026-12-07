import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloudscope.oci_profiles import file_status, inspect_profiles, prepare_session


class OCIProfileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="cloudscope-oci-profile-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.repo = self.root / "repository"
        self.repo.mkdir()
        self.config = self.root / "private" / "config"
        self.token_dir = self.root / "private" / "sessions"

    def write_config(self, text):
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(text, encoding="utf-8")

    def test_missing_config_is_local_not_found(self):
        result = inspect_profiles(self.config)
        self.assertEqual(result["status"], "not_found")
        self.assertEqual(result["network"], "not_attempted")

    def test_missing_private_key_does_not_claim_authenticated(self):
        self.write_config(f"[DEFAULT]\nuser=fake-user\ntenancy=fake-tenant\nfingerprint=fake-fingerprint\nregion=us-ashburn-1\nkey_file={self.root / 'absent.pem'}\n")
        profile = inspect_profiles(self.config)["profiles"][0]
        self.assertEqual(profile["profile"], "DEFAULT")
        self.assertEqual(profile["key_file"], "missing")
        self.assertEqual(profile["local_status"], "incomplete")
        self.assertEqual(profile["authentication"], "not_verified")
        self.assertEqual(profile["iam_permissions"], "not_verified")

    def test_keys_and_tokens_are_never_opened_or_printed(self):
        key = self.root / "private.pem"
        token = self.root / "token"
        key.write_text("FAKE_PRIVATE_VALUE", encoding="utf-8")
        token.write_text("FAKE_TOKEN_VALUE", encoding="utf-8")
        self.write_config(f"[CLOUDSCOPE_LAB]\ntenancy=FAKE_TENANT_VALUE\nuser=FAKE_USER_VALUE\nfingerprint=FAKE_FINGERPRINT\npass_phrase=FAKE_PASSWORD_VALUE\nregion=us-ashburn-1\nkey_file={key}\nsecurity_token_file={token}\n")
        original_open = Path.open

        def guarded_open(path, *args, **kwargs):
            if path in (key, token):
                raise AssertionError("A inspeção não deve abrir chave/token.")
            return original_open(path, *args, **kwargs)

        with patch.object(Path, "open", new=guarded_open):
            result = inspect_profiles(self.config)
        serialized = json.dumps(result)
        for secret in ("FAKE_PRIVATE_VALUE", "FAKE_TOKEN_VALUE", "FAKE_TENANT_VALUE", "FAKE_USER_VALUE", "FAKE_FINGERPRINT", "FAKE_PASSWORD_VALUE", str(key), str(token)):
            self.assertNotIn(secret, serialized)
        self.assertEqual(result["profiles"][0]["auth_type"], "security_token")
        self.assertEqual(result["profiles"][0]["local_status"], "files_present")
        self.assertEqual(result["profiles"][0]["authentication"], "not_verified")

    def test_profile_inheritance_and_relative_paths_are_explicit(self):
        self.write_config("[DEFAULT]\ntenancy=fake-tenant\nregion=us-ashburn-1\nkey_file=relative.pem\n[CLOUDSCOPE_LAB]\nsecurity_token_file=relative-token\n")
        result = inspect_profiles(self.config)
        self.assertEqual(len(result["profiles"]), 2)
        self.assertEqual(result["profiles"][1]["region"], "us-ashburn-1")
        self.assertEqual(result["profiles"][1]["key_file"], "relative_path")

    def test_malformed_config_does_not_leak_parser_error_text(self):
        self.write_config("[DEFAULT]\nuser=FAKE_SECRET_VALUE\ninvalid FAKE_SECRET_VALUE\n")
        result = inspect_profiles(self.config)
        self.assertEqual(result["status"], "could_not_inspect_safely")
        self.assertNotIn("FAKE_SECRET_VALUE", json.dumps(result))

    def test_invalid_region_is_not_echoed(self):
        self.write_config("[DEFAULT]\nregion=FAKE_SECRET_VALUE\n")
        result = inspect_profiles(self.config)
        self.assertIsNone(result["profiles"][0]["region"])
        self.assertNotIn("FAKE_SECRET_VALUE", json.dumps(result))

    def test_prepare_is_repeatable_and_preserves_existing_content(self):
        first = prepare_session(self.config, self.token_dir, self.repo)
        self.assertFalse(first["existing_config_backed_up"])
        self.config.write_text("[CLOUDSCOPE_LAB]\nregion=us-ashburn-1\n", encoding="utf-8")
        before = self.config.read_bytes()
        second = prepare_session(self.config, self.token_dir, self.repo)
        self.assertTrue(second["existing_config_backed_up"])
        self.assertEqual(self.config.read_bytes(), before)
        backups = list((self.config.parent / "backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), before)
        self.assertEqual(second["authentication"], "not_started")

    def test_credentials_inside_repository_are_refused(self):
        with self.assertRaisesRegex(ValueError, "fora"):
            prepare_session(self.repo / ".oci/config", self.token_dir, self.repo)
        with self.assertRaisesRegex(ValueError, "fora"):
            prepare_session(self.config, self.repo / "tokens", self.repo)
        self.assertFalse(self.config.exists())

    def test_original_default_cannot_be_selected_for_preparation(self):
        fake_home = self.root / "home"
        target = fake_home / ".oci/config"
        with patch.object(Path, "home", return_value=fake_home):
            with self.assertRaisesRegex(ValueError, "DEFAULT"):
                prepare_session(target, fake_home / ".oci/sessions", self.repo)
        self.assertFalse(target.exists())

    def test_blank_and_relative_file_states_are_not_ready(self):
        self.assertEqual(file_status(""), "not_configured")
        self.assertEqual(file_status("relative.pem"), "relative_path")


if __name__ == "__main__":
    unittest.main()
