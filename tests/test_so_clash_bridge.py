import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "check_so_clash.py"
TOOLKIT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SoClashBridgeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="so clash bridge ")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.helper = _load_module("check_so_clash_helper", HELPER)

    def snapshot(self, folder: Path) -> dict[str, str]:
        return {
            p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*"))
            if p.is_file()
        }

    def test_missing_or_older_toolkit_returns_graceful_unable(self):
        old_toolkit = self.root / "older-toolkit"
        old_toolkit.mkdir()
        for toolkit in ("", str(self.root / "missing-toolkit"), str(old_toolkit)):
            with self.subTest(toolkit=toolkit):
                code, report = self.helper.check_so_clash_report(
                    inputs=[str(self.root / "a.aar")],
                    toolkit_root=toolkit,
                )
                self.assertEqual(code, 2)
                self.assertEqual(report["schema_version"], 1)
                self.assertEqual(report["tool"], "so-clash")
                self.assertEqual(report["status"], "unable")
                self.assertEqual(report["exit_code"], 2)
                self.assertEqual(report["findings"], [])
                self.assertEqual(report["safe_pick_firsts"], [])
                self.assertIn("ANDROID_SDK_TOOLKIT_ROOT", report["error"])

    def test_invalid_arguments_and_traversal_return_graceful_unable(self):
        for kwargs in (
            {"inputs": []},
            {"inputs": None},
            {"inputs": ["../secret.aar"]},
            {"inputs": [str(self.root / "a.aar")], "abis": ["mips64"]},
            {"inputs": [str(self.root / "a.aar")], "allow_needed": ["../libbad.so"]},
        ):
            with self.subTest(kwargs=kwargs):
                code, rep = self.helper.check_so_clash_report(
                    toolkit_root=TOOLKIT or "",
                    **kwargs,
                )
                self.assertEqual(code, 2)
                self.assertEqual(rep["status"], "unable")

    def test_host_path_redaction_on_missing_input(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/so-clash/scripts/so_clash.py"
        if not checker.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.18.0 so-clash.")

        code, rep = self.helper.check_so_clash_report(
            inputs=[r"C:\Users\HiddenDev\builds\missing.aar"],
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code, 2)
        self.assertEqual(rep["status"], "unable")
        serialized = json.dumps(rep)
        self.assertNotIn("HiddenDev", serialized)
        self.assertIn("<USER_HOME>", serialized)

    def test_bridge_and_cli_parity_with_v018_toolkit(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/so-clash/scripts/so_clash.py"
        builder_path = Path(TOOLKIT) / "skills/so-clash/examples/build_fixtures.py"
        if not checker.is_file() or not builder_path.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.18.0 so-clash.")

        fx = _load_module("so_clash_fx_bridge", builder_path)
        fixtures_dir = self.root / "aars"
        paths = fx.generate_demo_aars(fixtures_dir)
        before = self.snapshot(fixtures_dir)

        direct = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(checker),
                "--format=json",
                "--",
                str(paths["clash_a"]),
                str(paths["clash_b"]),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(direct.returncode, 1, direct.stderr)
        expected = json.loads(direct.stdout)

        code, report = self.helper.check_so_clash_report(
            inputs=[str(paths["clash_a"]), str(paths["clash_b"])],
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code, 1)
        self.assertEqual(report, expected)
        self.assertEqual(report["summary"]["rule_counts"]["SC101"], 1)
        self.assertEqual(report["summary"]["rule_counts"]["SC202"], 1)
        self.assertEqual(self.snapshot(fixtures_dir), before)

        # CLI helper invocation on fixed pair -> exit 0 + SC102 safe pickFirsts
        cli = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(HELPER),
                str(paths["fixed_a"]),
                str(paths["fixed_b"]),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "ANDROID_SDK_TOOLKIT_ROOT": TOOLKIT},
            timeout=60,
        )
        self.assertEqual(cli.returncode, 0, cli.stderr)
        cli_rep = json.loads(cli.stdout)
        self.assertEqual(cli_rep["status"], "clean")
        self.assertEqual(cli_rep["summary"]["rule_counts"]["SC102"], 1)
        self.assertEqual(len(cli_rep["safe_pick_firsts"]), 1)

        # allow_needed suppresses SC202 for libhelper.so while SC101 still flags mismatch
        code_allow, rep_allow = self.helper.check_so_clash_report(
            inputs=[str(paths["clash_a"]), str(paths["clash_b"])],
            allow_needed=["libhelper.so"],
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code_allow, 1)
        self.assertEqual(rep_allow["summary"]["rule_counts"]["SC202"], 0)
        self.assertEqual(rep_allow["summary"]["rule_counts"]["SC101"], 1)


if __name__ == "__main__":
    unittest.main()
