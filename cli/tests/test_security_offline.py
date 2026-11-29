import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

CLI_DIR = Path(__file__).resolve().parent.parent
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.security import run_offline_security_audit
from desktop_spec.security.local_audit import run_local_dependency_audits
from desktop_spec.security.secret_scanner import MAX_FILE_SIZE_BYTES, mask_secret, scan_secrets


class TestSecretScanner(unittest.TestCase):
    def test_detects_high_precision_secrets_and_masks_output(self) -> None:
        gh_token = "ghp_" + "AbCdEf1234567890GhIjKl"
        gh_pat = "github_pat_" + "1234567890_abcdefghijklm"
        aws_key = "AKIA" + "1234567890ABCDEF"
        google_key = "AIza" + "SyD1234567890abcdefghijklmnopqr"
        slack_token = "xoxb-" + "1234567890-abcdefghij"
        sk_key = "sk-live-" + "1234567890abcdefghijkl"
        conn_str = "postgres://dbuser:MySecretPass99@localhost:5432/prod"
        literal_pwd = "MyRealSecretPassword123!"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src" / "config.py"
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_text(
                "\n".join(
                    [
                        "-----BEGIN RSA PRIVATE KEY-----",
                        f'GITHUB_TOKEN = "{gh_token}"',
                        f'GITHUB_PAT = "{gh_pat}"',
                        f'AWS_KEY = "{aws_key}"',
                        f'GOOGLE_KEY = "{google_key}"',
                        f'SLACK_KEY = "{slack_token}"',
                        f'STRIPE_KEY = "{sk_key}"',
                        f'DB_URL = "{conn_str}"',
                        f'password = "{literal_pwd}"',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            errors, warnings, infos = scan_secrets(root)
            self.assertEqual(warnings, [])
            self.assertEqual(infos, [])
            self.assertGreaterEqual(len(errors), 9)

            joined = "\n".join(errors)
            self.assertIn("src/config.py:1", joined)
            self.assertIn("src/config.py:2", joined)
            self.assertIn("src/config.py:9", joined)
            self.assertIn("***", joined)

            # Ningun secreto completo debe aparecer en la salida.
            for secret in (
                gh_token,
                gh_pat,
                aws_key,
                google_key,
                slack_token,
                sk_key,
                literal_pwd,
            ):
                self.assertNotIn(secret, joined)
                self.assertIn(mask_secret(secret), joined)
            self.assertNotIn(conn_str, joined)
            self.assertNotIn("MySecretPass99", joined)
            self.assertIn(mask_secret("postgres://dbuser:MySecretPass99@"), joined)

    def test_ignores_placeholders_and_inline_marker(self) -> None:
        gh_token = "ghp_" + "ZyXwVu9876543210TsRqPo"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "settings.py"
            cfg.write_text(
                "\n".join(
                    [
                        'password = "changeme_please_123"',
                        'api_key = "example_api_key_value"',
                        'secret = "placeholder_secret_val"',
                        'access_token = "your_token_value_here"',
                        'client_secret = "<INSERT_SECRET_HERE>"',
                        'private_key = "${MY_PRIVATE_KEY_ENV}"',
                        'passwd = "xxxxxxxxxxxxxxxxxxxx"',
                        'password = "test-only-password-val"',
                        'secret = "dummy_secret_value_123"',
                        f'token = "{gh_token}"  # desktop-spec: ignore-secret',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            errors, warnings, infos = scan_secrets(root)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])
            self.assertEqual(len(infos), 1)
            self.assertIn("0 secretos detectados", infos[0])

    def test_excludes_dirs_changelog_binary_and_large_files(self) -> None:
        gh_token = "ghp_" + "ExcludedToken1234567890"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in (
                ".git/config",
                "node_modules/pkg/index.js",
                ".spec/cache.txt",
                "docs/backlog/changelog.md",
                "__pycache__/mod.py",
            ):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(f'token = "{gh_token}"\n', encoding="utf-8")

            binary_file = root / "blob.bin"
            binary_file.write_bytes(b"\x00\x01" + gh_token.encode("utf-8"))

            large_file = root / "huge.txt"
            large_file.write_text(
                ("a" * (MAX_FILE_SIZE_BYTES + 10)) + f'\n{gh_token}\n',
                encoding="utf-8",
            )

            clean_file = root / "app.py"
            clean_file.write_text("print('ok')\n", encoding="utf-8")

            errors, warnings, infos = scan_secrets(root)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])
            self.assertEqual(len(infos), 1)

    def test_staged_only_scans_only_git_staged_files(self) -> None:
        staged_secret = "ghp_" + "StagedSecret123456789012"
        unstaged_secret = "ghp_" + "UnstagedSecret1234567890"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "staged.py").write_text(f'TOKEN = "{staged_secret}"\n', encoding="utf-8")
            (root / "unstaged.py").write_text(f'TOKEN = "{unstaged_secret}"\n', encoding="utf-8")

            mock_proc = MagicMock(returncode=0, stdout="staged.py\n", stderr="")
            with patch("desktop_spec.security.secret_scanner.shutil.which", return_value="git"), patch(
                "desktop_spec.security.secret_scanner.subprocess.run",
                return_value=mock_proc,
            ) as run_mock:
                errors, warnings, _ = scan_secrets(root, staged_only=True)

            run_mock.assert_called_once()
            self.assertEqual(warnings, [])
            self.assertEqual(len(errors), 1)
            self.assertIn("staged.py:1", errors[0])
            self.assertNotIn("unstaged.py", errors[0])


class TestLocalAudit(unittest.TestCase):
    def test_missing_binary_emits_non_blocking_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package-lock.json").write_text("{}", encoding="utf-8")

            with patch("desktop_spec.security.local_audit.shutil.which", return_value=None):
                errors, warnings, infos = run_local_dependency_audits(root)

            self.assertEqual(errors, [])
            self.assertEqual(infos, [])
            self.assertEqual(len(warnings), 1)
            self.assertIn("[WARN]", warnings[0])
            self.assertIn("npm", warnings[0])

    def test_timeout_emits_non_blocking_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")

            with patch("desktop_spec.security.local_audit.shutil.which", return_value="pip-audit"), patch(
                "desktop_spec.security.local_audit.subprocess.run",
                side_effect=subprocess.TimeoutExpired(cmd="pip-audit", timeout=30),
            ):
                errors, warnings, infos = run_local_dependency_audits(root)

            self.assertEqual(errors, [])
            self.assertEqual(infos, [])
            self.assertEqual(len(warnings), 1)
            self.assertIn("[WARN]", warnings[0])

    def test_npm_audit_critical_high_error_and_moderate_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package-lock.json").write_text("{}", encoding="utf-8")

            npm_payload = {
                "auditReportVersion": 2,
                "vulnerabilities": {
                    "lodash": {"name": "lodash", "severity": "critical"},
                    "minimist": {"name": "minimist", "severity": "moderate"},
                },
            }
            mock_proc = MagicMock(returncode=1, stdout=json.dumps(npm_payload), stderr="")

            with patch("desktop_spec.security.local_audit.shutil.which", return_value="npm"), patch(
                "desktop_spec.security.local_audit.subprocess.run",
                return_value=mock_proc,
            ):
                errors, warnings, infos = run_local_dependency_audits(root)

            self.assertEqual(len(errors), 1)
            self.assertIn("lodash", errors[0])
            self.assertIn("CRITICAL", errors[0])
            self.assertEqual(len(warnings), 1)
            self.assertIn("minimist", warnings[0])
            self.assertIn("MODERATE", warnings[0])
            self.assertEqual(infos, [])

    def test_dotnet_and_cargo_clean_output_produces_info(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "App.csproj").write_text("<Project />", encoding="utf-8")
            (root / "src-tauri").mkdir()
            (root / "src-tauri" / "Cargo.toml").write_text("[package]\nname='app'\n", encoding="utf-8")

            dotnet_clean = json.dumps({"version": 1, "projects": []})
            cargo_clean = json.dumps({"vulnerabilities": {"found": False, "count": 0, "list": []}})

            def fake_run(cmd, **kwargs):
                exe = cmd[0]
                if "dotnet" in exe:
                    return MagicMock(returncode=0, stdout=dotnet_clean, stderr="")
                return MagicMock(returncode=0, stdout=cargo_clean, stderr="")

            with patch(
                "desktop_spec.security.local_audit.shutil.which",
                side_effect=lambda name: name if name in ("dotnet", "cargo") else None,
            ), patch("desktop_spec.security.local_audit.subprocess.run", side_effect=fake_run):
                errors, warnings, infos = run_local_dependency_audits(root)

            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])
            self.assertEqual(len(infos), 2)
            self.assertTrue(any(".NET" in msg for msg in infos))
            self.assertTrue(any("Rust" in msg for msg in infos))


class TestSecurityEntrypoint(unittest.TestCase):
    def test_run_offline_security_audit_combines_results(self) -> None:
        aws_key = "ASIA" + "1234567890ABCDEF"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text(f'KEY = "{aws_key}"\n', encoding="utf-8")
            (root / "package-lock.json").write_text("{}", encoding="utf-8")

            with patch("desktop_spec.security.local_audit.shutil.which", return_value=None):
                sec_errors, sec_warnings, sec_infos = run_offline_security_audit(
                    root,
                    run_secret_scan=True,
                    run_dep_audits=True,
                    staged_only=False,
                )

            self.assertEqual(len(sec_errors), 1)
            self.assertIn("main.py:1", sec_errors[0])
            self.assertEqual(len(sec_warnings), 1)
            self.assertIn("[WARN]", sec_warnings[0])
            self.assertEqual(sec_infos, [])


if __name__ == "__main__":
    unittest.main()
