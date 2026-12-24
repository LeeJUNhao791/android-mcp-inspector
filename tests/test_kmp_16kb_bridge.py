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
HELPER = ROOT / "scripts" / "check_kmp_16kb.py"
TOOLKIT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")
ALL_RULES = ("KM101", "KM102", "KM103", "KM201", "KM202", "KM301", "KM302", "KM303")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Kmp16kBridgeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="kmp 16k bridge ")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.helper = _load_module("check_kmp_16kb_helper", HELPER)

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
                code, report = self.helper.check_kmp_16kb_report(
                    project_dir=str(self.root / "kmp-proj"),
                    toolkit_root=toolkit,
                )
                self.assertEqual(code, 2)
                self.assertEqual(report["schema_version"], 1)
                self.assertEqual(report["tool"], "kmp-16k")
                self.assertEqual(report["status"], "unable")
                self.assertEqual(report["exit_code"], 2)
                self.assertEqual(report["findings"], [])
                self.assertEqual(report["summary"]["rule_counts"], {r: 0 for r in ALL_RULES})
                self.assertIn("ANDROID_SDK_TOOLKIT_ROOT", report["error"])
                self.assertTrue(report["boundaries"]["static_analysis_only"])
                self.assertFalse(report["boundaries"]["inputs_modified"])

    def test_invalid_arguments_and_traversal_return_graceful_unable(self):
        for kwargs in (
            {},
            {"project_dir": ""},
            {"project_dir": "../escape"},
            {"aab_path": "../escape.aab"},
            {"aar_paths": ["../escape.aar"]},
            {"so_dirs": ["../escape-so"]},
            {"aar_paths": "not-a-list"},
            {"so_dirs": "not-a-list"},
            {"project_dir": str(self.root), "fail_on": "critical"},
            {"project_dir": str(self.root), "fail_on": ""},
            {"aar_paths": [str(self.root / f"lib{i}.aar") for i in range(101)]},
        ):
            with self.subTest(kwargs=kwargs):
                code, rep = self.helper.check_kmp_16kb_report(
                    toolkit_root=TOOLKIT or "",
                    **kwargs,
                )
                self.assertEqual(code, 2)
                self.assertEqual(rep["status"], "unable")
                self.assertEqual(rep["exit_code"], 2)

    def test_bridge_redacts_host_paths_and_secrets_in_errors(self):
        raw = (
            r"Failed reading C:\Users\HiddenDev\proj and /Users/HiddenMac/repo and "
            r"/home/hiddenlin/src with ghp_1234567890abcdefghij123456 "
            r"signingPassword=super-secret-value https://ci:topsecret@maven.example.invalid/repo"
        )
        rep = self.helper.unable_report(raw)
        serialized = json.dumps(rep)
        for leaked in (
            "HiddenDev",
            "HiddenMac",
            "hiddenlin",
            "ghp_1234567890abcdefghij123456",
            "super-secret-value",
            "ci:topsecret",
        ):
            self.assertNotIn(leaked, serialized)
        self.assertIn("<USER_HOME>", serialized)
        self.assertIn("<REDACTED_SECRET>", serialized)

    def test_host_path_redaction_on_missing_input(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/kmp-16k/scripts/kmp_16k.py"
        if not checker.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.19.0 kmp-16k.")

        code, rep = self.helper.check_kmp_16kb_report(
            aab_path=r"C:\Users\HiddenDev\builds\missing.aab",
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code, 2)
        self.assertEqual(rep["status"], "unable")
        serialized = json.dumps(rep)
        self.assertNotIn("HiddenDev", serialized)
        self.assertIn("<USER_HOME>", serialized)

    def test_bridge_cli_parity_fail_on_and_extra_inputs_with_v019_toolkit(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/kmp-16k/scripts/kmp_16k.py"
        builder_path = Path(TOOLKIT) / "skills/kmp-16k/examples/build_fixtures.py"
        if not checker.is_file() or not builder_path.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.19.0 kmp-16k.")

        fx = _load_module("kmp_16k_fx_bridge", builder_path)
        fixtures_dir = self.root / "kmp-fixtures"
        paths = fx.generate_demo_workspace(fixtures_dir)
        before_snap = self.snapshot(fixtures_dir)

        # 1. Direct CLI vs bridge exact JSON parity on BEFORE (blocked -> exit 1)
        direct = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(checker),
                "--format=json",
                f"--aab={paths['before_aab']}",
                "--",
                str(paths["before_project"]),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(direct.returncode, 1, direct.stderr)
        expected = json.loads(direct.stdout)

        code, report = self.helper.check_kmp_16kb_report(
            project_dir=str(paths["before_project"]),
            aab_path=str(paths["before_aab"]),
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code, 1)
        self.assertEqual(report, expected)
        for rule in ALL_RULES:
            self.assertGreaterEqual(report["summary"]["rule_counts"][rule], 1, f"Expected {rule}")
        self.assertEqual(
            report["bundle_config"]["uncompress_native_libraries"]["alignment"],
            "PAGE_ALIGNMENT_4K",
        )
        self.assertFalse(report["bundle_config"]["uncompress_native_libraries"]["enabled"])
        self.assertNotIn("synthetic-demo-secret-value", json.dumps(report))
        self.assertEqual(self.snapshot(fixtures_dir), before_snap)

        # 2. CLI helper on AFTER (clean -> exit 0)
        cli = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(HELPER),
                f"--aab={paths['after_aab']}",
                str(paths["after_project"]),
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
        self.assertEqual(cli_rep["exit_code"], 0)
        self.assertEqual(cli_rep["summary"]["blocking_finding_count"], 0)
        self.assertEqual(
            cli_rep["bundle_config"]["uncompress_native_libraries"]["alignment"],
            "PAGE_ALIGNMENT_16K",
        )
        self.assertTrue(cli_rep["bundle_config"]["uncompress_native_libraries"]["enabled"])

        # 3. Extra aar_paths and so_dirs inputs (KM202)
        so_4k = fx.build_elf64_so(abi="arm64-v8a", p_align=4096, payload_tag=b"bridge-4k")
        so_16k = fx.build_elf64_so(abi="arm64-v8a", p_align=16384, payload_tag=b"bridge-16k")
        bad_aar = fx.write_aar(
            self.root / "extra" / "bad-4k.aar",
            {"jni/arm64-v8a/libbad.so": so_4k},
        )
        good_so_dir = self.root / "extra" / "good-so"
        (good_so_dir / "arm64-v8a").mkdir(parents=True)
        (good_so_dir / "arm64-v8a" / "libgood.so").write_bytes(so_16k)

        code_extra, rep_extra = self.helper.check_kmp_16kb_report(
            aar_paths=[str(bad_aar)],
            so_dirs=[str(good_so_dir)],
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code_extra, 1)
        self.assertEqual(rep_extra["summary"]["elf64_checked_count"], 2)
        self.assertEqual(rep_extra["summary"]["rule_counts"]["KM202"], 1)

        # 4. fail_on severity threshold on a medium-only (KM102) project
        med_proj = self.root / "km102-only"
        med_proj.mkdir()
        (med_proj / "settings.gradle.kts").write_text('rootProject.name = "med"\n', encoding="utf-8")
        (med_proj / "gradle.properties").write_text(
            "android.enableLegacyVariantApi=true\n",
            encoding="utf-8",
        )

        code_med, rep_med = self.helper.check_kmp_16kb_report(
            project_dir=str(med_proj),
            fail_on="medium",
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code_med, 1)
        self.assertEqual(rep_med["status"], "blocked")
        self.assertEqual(rep_med["summary"]["fail_on"], "medium")
        self.assertEqual(rep_med["summary"]["blocking_finding_count"], 1)

        code_high, rep_high = self.helper.check_kmp_16kb_report(
            project_dir=str(med_proj),
            fail_on="high",
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code_high, 0)
        self.assertEqual(rep_high["status"], "clean")
        self.assertEqual(rep_high["exit_code"], 0)
        self.assertEqual(rep_high["summary"]["fail_on"], "high")
        self.assertEqual(rep_high["summary"]["finding_count"], 1)
        self.assertEqual(rep_high["summary"]["blocking_finding_count"], 0)
        self.assertEqual(rep_high["findings"][0]["rule"], "KM102")
        self.assertFalse(rep_high["findings"][0]["blocking"])

        # CLI --fail-on=high matches bridge behavior
        cli_high = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(HELPER),
                "--fail-on=high",
                str(med_proj),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "ANDROID_SDK_TOOLKIT_ROOT": TOOLKIT},
            timeout=60,
        )
        self.assertEqual(cli_high.returncode, 0, cli_high.stderr)
        self.assertEqual(json.loads(cli_high.stdout), rep_high)

        self.assertEqual(self.snapshot(fixtures_dir), before_snap)


if __name__ == "__main__":
    unittest.main()
