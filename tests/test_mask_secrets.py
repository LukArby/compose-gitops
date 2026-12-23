"""Tests for the mask_secrets Ansible filter. Fake values only."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "mask_secrets", ROOT / "ansible" / "playbooks" / "filter_plugins" / "mask_secrets.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mask = mod.mask_secrets


class MaskSecrets(unittest.TestCase):
    def test_env_style_values_are_masked(self):
        out = mask("-      - APP_SECRET=fake-secret-0123456789abcdef")
        self.assertNotIn("fake-secret", out)
        self.assertIn("APP_SECRET=***", out)

    def test_yaml_style_values_are_masked(self):
        out = mask("-      POSTGRES_PASSWORD: fakepassword")
        self.assertEqual(out, "-      POSTGRES_PASSWORD: ***")

    def test_password_inside_uri_is_masked(self):
        out = mask("-      DB_URI: postgresql://user:fakepassword@db:5432/x")
        self.assertNotIn("fakepassword", out)
        self.assertIn("postgresql://user:***@db:5432/x", out)

    def test_variable_references_paths_and_booleans_are_kept(self):
        for line in ("+      - APP_SECRET=${APP_SECRET}",
                     '       DISABLE_PASSWORD_AUTH: "true"',
                     "       API_KEY_FILE: /run/secrets/api"):
            self.assertEqual(mask(line), line)

    def test_ordinary_diff_lines_are_untouched(self):
        lines = ["-    image: redis:8.2", "+    image: redis:8.10"]
        self.assertEqual(mask(lines), lines)

    def test_private_key_block_is_masked_across_lines(self):
        lines = ["+-----BEGIN OPENSSH PRIVATE KEY-----",
                 "+fakekey0123456789",
                 "+morefakekey",
                 "+-----END OPENSSH PRIVATE KEY-----",
                 "+    image: redis:8.10"]
        out = mask(lines)
        self.assertEqual(out[1], "+***")
        self.assertEqual(out[2], "+***")
        self.assertEqual(out[4], lines[4])
        self.assertNotIn("fakekey", "\n".join(out))

    def test_string_with_newlines_keeps_its_shape(self):
        text = "a: 1\nTOKEN=faketoken123\nb: 2"
        self.assertEqual(mask(text), "a: 1\nTOKEN=***\nb: 2")

    def test_none_passes_through(self):
        self.assertIsNone(mask(None))


if __name__ == "__main__":
    unittest.main()
