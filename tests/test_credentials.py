import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = "local-fixture-value"


class CredentialTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="hw3-auth-test-")))
        self.env = {name: value for name, value in os.environ.items() if name.upper() != "DEEPSEEK_API_KEY"}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home))

    def python(self, *args, env=None):
        return subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT,
                              env=self.env if env is None else env,
                              capture_output=True, text=True, encoding="utf-8", timeout=10)

    def set_fixture(self):
        result = self.python("-c", "\n".join([
            "import sys",
            "from unittest.mock import patch",
            "import bench",
            "sys.argv = ['bench.py', 'auth', 'set']",
            f"with patch('benchmark.credentials.prompt_key', return_value={FIXTURE!r}):",
            "    raise SystemExit(bench.main())",
        ]))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(FIXTURE, result.stdout + result.stderr)
        return self.home / ".agent-benchmark" / "deepseek.key"

    def test_saved_across_processes_and_environment_override(self):
        path = self.set_fixture()
        if os.name == "nt":
            self.assertNotIn(FIXTURE.encode(), path.read_bytes())
        else:
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        code = ("from benchmark.credentials import read_api_key\n"
                "import sys\n"
                "raise SystemExit(0 if read_api_key() == sys.argv[1] else 1)")
        direct = self.python("-c", code, FIXTURE)
        self.assertEqual(direct.returncode, 0, direct.stderr)
        override = self.python("-c", code, "different-fixture", env={**self.env, "DEEPSEEK_API_KEY": "different-fixture"})
        self.assertEqual(override.returncode, 0, override.stderr)

    def test_status_and_clear_never_print_the_key(self):
        path = self.set_fixture()
        status = self.python("bench.py", "auth", "status")
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn("已保存", status.stdout)
        self.assertNotIn(FIXTURE, status.stdout + status.stderr)
        for _ in range(2):
            cleared = self.python("bench.py", "auth", "clear")
            self.assertEqual(cleared.returncode, 0, cleared.stderr)
            self.assertNotIn(FIXTURE, cleared.stdout + cleared.stderr)
        self.assertFalse(path.exists())
        self.assertIn("尚未配置", self.python("bench.py", "auth", "status").stdout)

    def test_empty_key_does_not_replace_a_saved_credential(self):
        path = self.set_fixture()
        original = path.read_bytes()
        rejected = self.python("-c", "from benchmark.credentials import save_key; save_key('')")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertEqual(path.read_bytes(), original)

    @unittest.skipIf(os.name == "nt", "DPAPI protects Windows credentials")
    def test_refuses_a_posix_file_readable_by_other_users(self):
        path = self.set_fixture()
        path.chmod(0o644)
        status = self.python("bench.py", "auth", "status")
        self.assertEqual(status.returncode, 2)
        self.assertIn("仅允许当前用户访问", status.stderr)
        self.assertNotIn(FIXTURE, status.stdout + status.stderr)
