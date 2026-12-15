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
HELPER = ROOT / "scripts" / "distill_gradle_failure.py"
TOOLKIT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")


def _load_helper():
    spec = importlib.util.spec_from_file_location("distill_gradle_failure_helper", HELPER)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class GradleLensBridgeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="gradle lens bridge ")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.helper = _load_helper()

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
                code, report = self.helper.distill_gradle_failure_report(
                    log_text="BUILD FAILED\n",
                    toolkit_root=toolkit,
                )
                self.assertEqual(code, 2)
                self.assertEqual(report["schema_version"], 1)
                self.assertEqual(report["tool"], "gradle-lens")
                self.assertEqual(report["status"], "unable")
                self.assertIn("ANDROID_SDK_TOOLKIT_ROOT", report["error"])

    def test_invalid_argument_combinations_return_graceful_unable(self):
        code_none, rep_none = self.helper.distill_gradle_failure_report(toolkit_root=TOOLKIT or "")
        self.assertEqual(code_none, 2)
        self.assertEqual(rep_none["status"], "unable")

        code_both, rep_both = self.helper.distill_gradle_failure_report(
            log_path=str(self.root / "a.log"),
            log_text="BUILD FAILED\n",
            toolkit_root=TOOLKIT or "",
        )
        self.assertEqual(code_both, 2)
        self.assertEqual(rep_both["status"], "unable")

    def test_bridge_and_cli_parity_with_v016_toolkit(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/gradle-lens/scripts/gradle_lens.py"
        if not checker.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.16.0 gradle-lens.")

        project = self.root / "sample_project"
        (project / "app" / "src" / "main" / "cpp").mkdir(parents=True)
        (project / "app" / "build.gradle.kts").write_text(
            'android {\n    ndkVersion = "26.3.11579264"\n}\n',
            encoding="utf-8",
        )
        (project / "app" / "src" / "main" / "cpp" / "CMakeLists.txt").write_text(
            'cmake_minimum_required(VERSION 3.22.1)\n'
            'project(demo CXX)\n'
            'add_library(demo SHARED native.cpp)\n'
            'target_link_options(demo PRIVATE "-Wl,-z,max-page-size=4096")\n',
            encoding="utf-8",
        )
        log = self.root / "--build fail.log"
        log.write_text(
            "> Task :app:buildCMakeDebug[arm64-v8a] FAILED\n"
            "C/C++: C:\\Users\\ExampleUser\\proj\\libdemo.so PT_LOAD p_align=4096 not 16 KB aligned\n",
            encoding="utf-8",
        )

        before = self.snapshot(project)
        direct = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(checker),
                "--format=json",
                "--max-brief-lines=25",
                f"--project={project}",
                "--",
                str(log),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(direct.returncode, 1, direct.stderr)
        expected_report = json.loads(direct.stdout)

        code, report = self.helper.distill_gradle_failure_report(
            log_path=str(log),
            project_root=str(project),
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code, 1)
        self.assertEqual(report, expected_report)
        self.assertEqual(self.snapshot(project), before)
        self.assertNotIn("ExampleUser", json.dumps(report))

        # Loop detection via log_text + previous_fingerprint
        fp = report["error_fingerprint"]
        code_loop, loop_report = self.helper.distill_gradle_failure_report(
            log_text=log.read_text(encoding="utf-8"),
            project_root=str(project),
            previous_fingerprint=fp,
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code_loop, 1)
        self.assertTrue(loop_report["loop_detected"])
        self.assertEqual(loop_report["loop_repeat_count"], 2)

        # CLI helper invocation with stdin
        cli = subprocess.run(
            [sys.executable, "-I", "-B", str(HELPER), "-"],
            input="BUILD SUCCESSFUL in 2s\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "ANDROID_SDK_TOOLKIT_ROOT": TOOLKIT},
            timeout=60,
        )
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)["status"], "clean")


if __name__ == "__main__":
    unittest.main()
