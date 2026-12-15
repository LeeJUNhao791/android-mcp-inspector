import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mcp import Client, StdioServerParameters


ROOT = Path(__file__).resolve().parents[1]
TOOLKIT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")


class GradleLensStdioTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="gradle lens mcp ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def client(self, toolkit=TOOLKIT):
        return Client(
            StdioServerParameters(
                command=sys.executable,
                args=[str(ROOT / "server.py")],
                cwd=self.root,
                env={**os.environ, "ANDROID_SDK_TOOLKIT_ROOT": toolkit or ""},
            )
        )

    def snapshot(self, folder: Path) -> dict[str, str]:
        return {
            p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*"))
            if p.is_file()
        }

    async def test_missing_or_older_toolkit_returns_graceful_unable_without_breaking_apk_tool(self):
        old_toolkit = self.root / "older toolkit"
        old_toolkit.mkdir()
        for toolkit in (None, str(self.root / "missing toolkit"), str(old_toolkit)):
            async with self.client(toolkit) as client:
                result = await client.call_tool(
                    "distill_gradle_failure",
                    {"log_text": "BUILD FAILED in 3s\n"},
                )
                self.assertFalse(result.is_error, result.content)
                data = result.structured_content
                self.assertEqual(data["exit_code"], 2)
                self.assertEqual(data["report"]["tool"], "gradle-lens")
                self.assertEqual(data["report"]["status"], "unable")
                self.assertIn("ANDROID_SDK_TOOLKIT_ROOT", data["report"]["error"])

                # Existing APK tool continues working unchanged
                apk = await client.call_tool(
                    "inspect_apk_16kb",
                    {"apk_path": str(self.root / "missing.apk")},
                )
                self.assertFalse(apk.is_error)
                self.assertEqual(apk.structured_content["report"]["status"], "invalid")

    async def test_invalid_argument_combinations_return_graceful_unable(self):
        async with self.client() as client:
            res_empty = await client.call_tool("distill_gradle_failure", {})
            self.assertFalse(res_empty.is_error, res_empty.content)
            self.assertEqual(res_empty.structured_content["exit_code"], 2)
            self.assertEqual(res_empty.structured_content["report"]["status"], "unable")

            res_both = await client.call_tool(
                "distill_gradle_failure",
                {"log_path": str(self.root / "a.log"), "log_text": "BUILD FAILED\n"},
            )
            self.assertFalse(res_both.is_error, res_both.content)
            self.assertEqual(res_both.structured_content["exit_code"], 2)
            self.assertEqual(res_both.structured_content["report"]["status"], "unable")

    async def test_distill_gradle_failure_parity_project_correlation_and_loop_breaker(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/gradle-lens/scripts/gradle_lens.py"
        if not checker.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.16.0 gradle-lens.")

        project = self.root / "owned app"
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
        log = self.root / "--gradle build.log"
        log.write_text(
            "> Task :app:buildCMakeDebug[arm64-v8a] FAILED\n"
            "C/C++: C:\\Users\\HiddenDev\\app\\libdemo.so PT_LOAD p_align=4096 not 16 KB aligned\n",
            encoding="utf-8",
        )
        before = self.snapshot(project)

        direct = await asyncio.to_thread(
            subprocess.run,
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
        expected = json.loads(direct.stdout)

        async with self.client() as client:
            # 1. File path + read-only project correlation parity
            res_fail = await client.call_tool(
                "distill_gradle_failure",
                {"log_path": str(log), "project_root": str(project)},
            )
            self.assertFalse(res_fail.is_error, res_fail.content)
            self.assertEqual(
                res_fail.structured_content,
                {"exit_code": 1, "report": expected},
            )
            self.assertEqual(self.snapshot(project), before)
            self.assertNotIn("HiddenDev", json.dumps(res_fail.structured_content))

            # 2. Stdin log_text + loop-breaker previous_fingerprint
            res_loop = await client.call_tool(
                "distill_gradle_failure",
                {
                    "log_text": log.read_text(encoding="utf-8"),
                    "project_root": str(project),
                    "previous_fingerprint": expected["error_fingerprint"],
                },
            )
            self.assertFalse(res_loop.is_error, res_loop.content)
            self.assertEqual(res_loop.structured_content["exit_code"], 1)
            self.assertTrue(res_loop.structured_content["report"]["loop_detected"])
            self.assertEqual(res_loop.structured_content["report"]["loop_repeat_count"], 2)

            # 3. Clean log -> exit 0
            res_clean = await client.call_tool(
                "distill_gradle_failure",
                {"log_text": "BUILD SUCCESSFUL in 1s\n"},
            )
            self.assertFalse(res_clean.is_error, res_clean.content)
            self.assertEqual(res_clean.structured_content["exit_code"], 0)
            self.assertEqual(res_clean.structured_content["report"]["status"], "clean")

            # 4. Missing log path -> exit 2 unable
            res_missing = await client.call_tool(
                "distill_gradle_failure",
                {"log_path": str(self.root / "nonexistent.log")},
            )
            self.assertFalse(res_missing.is_error, res_missing.content)
            self.assertEqual(res_missing.structured_content["exit_code"], 2)
            self.assertEqual(res_missing.structured_content["report"]["status"], "unable")


if __name__ == "__main__":
    unittest.main()
