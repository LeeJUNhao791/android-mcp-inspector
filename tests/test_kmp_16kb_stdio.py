import asyncio
import hashlib
import importlib.util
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
ALL_RULES = ("KM101", "KM102", "KM103", "KM201", "KM202", "KM301", "KM302", "KM303")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Kmp16kStdioTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="kmp 16k mcp ")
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

    async def test_missing_or_older_toolkit_returns_graceful_unable_without_breaking_other_tools(self):
        old_toolkit = self.root / "older toolkit"
        old_toolkit.mkdir()
        for toolkit in (None, str(self.root / "missing toolkit"), str(old_toolkit)):
            async with self.client(toolkit) as client:
                result = await client.call_tool(
                    "check_kmp_16kb",
                    {"project_dir": str(self.root / "kmp-proj")},
                )
                self.assertFalse(result.is_error, result.content)
                data = result.structured_content
                self.assertEqual(data["exit_code"], 2)
                self.assertEqual(data["report"]["tool"], "kmp-16k")
                self.assertEqual(data["report"]["status"], "unable")
                self.assertEqual(data["report"]["findings"], [])
                self.assertIn("ANDROID_SDK_TOOLKIT_ROOT", data["report"]["error"])

                apk = await client.call_tool(
                    "inspect_apk_16kb",
                    {"apk_path": str(self.root / "missing.apk")},
                )
                self.assertFalse(apk.is_error)
                self.assertEqual(apk.structured_content["report"]["status"], "invalid")

    async def test_invalid_arguments_return_graceful_unable(self):
        async with self.client() as client:
            res_empty = await client.call_tool("check_kmp_16kb", {})
            self.assertFalse(res_empty.is_error, res_empty.content)
            self.assertEqual(res_empty.structured_content["exit_code"], 2)
            self.assertEqual(res_empty.structured_content["report"]["status"], "unable")

            res_traversal = await client.call_tool(
                "check_kmp_16kb",
                {"project_dir": "../escape"},
            )
            self.assertFalse(res_traversal.is_error, res_traversal.content)
            self.assertEqual(res_traversal.structured_content["exit_code"], 2)
            self.assertEqual(res_traversal.structured_content["report"]["status"], "unable")

            res_bad_fail_on = await client.call_tool(
                "check_kmp_16kb",
                {"project_dir": str(self.root), "fail_on": "critical"},
            )
            self.assertFalse(res_bad_fail_on.is_error, res_bad_fail_on.content)
            self.assertEqual(res_bad_fail_on.structured_content["exit_code"], 2)
            self.assertEqual(res_bad_fail_on.structured_content["report"]["status"], "unable")

    async def test_check_kmp_16kb_full_parity_fail_on_and_read_only_contract(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/kmp-16k/scripts/kmp_16k.py"
        builder_path = Path(TOOLKIT) / "skills/kmp-16k/examples/build_fixtures.py"
        if not checker.is_file() or not builder_path.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.19.0 kmp-16k.")

        fx = _load_module("kmp_16k_fx_stdio", builder_path)
        fixtures_dir = self.root / "kmp-fixtures"
        paths = fx.generate_demo_workspace(fixtures_dir)
        before_snap = self.snapshot(fixtures_dir)

        direct = await asyncio.to_thread(
            subprocess.run,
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

        # Prepare medium-only KM102 project for fail_on threshold verification
        med_proj = self.root / "km102-only"
        med_proj.mkdir()
        (med_proj / "settings.gradle.kts").write_text('rootProject.name = "med"\n', encoding="utf-8")
        (med_proj / "gradle.properties").write_text(
            "android.enableLegacyVariantApi=true\n",
            encoding="utf-8",
        )

        async with self.client() as client:
            # 1. BEFORE: blocked -> exit 1 with full CLI parity
            res = await client.call_tool(
                "check_kmp_16kb",
                {
                    "project_dir": str(paths["before_project"]),
                    "aab_path": str(paths["before_aab"]),
                },
            )
            self.assertFalse(res.is_error, res.content)
            self.assertEqual(res.structured_content, {"exit_code": 1, "report": expected})
            for rule in ALL_RULES:
                self.assertGreaterEqual(
                    res.structured_content["report"]["summary"]["rule_counts"][rule],
                    1,
                    f"Expected {rule}",
                )
            self.assertNotIn("synthetic-demo-secret-value", json.dumps(res.structured_content))
            self.assertEqual(self.snapshot(fixtures_dir), before_snap)

            # 2. AFTER: clean -> exit 0 + PAGE_ALIGNMENT_16K
            res_ok = await client.call_tool(
                "check_kmp_16kb",
                {
                    "project_dir": str(paths["after_project"]),
                    "aab_path": str(paths["after_aab"]),
                },
            )
            self.assertFalse(res_ok.is_error, res_ok.content)
            self.assertEqual(res_ok.structured_content["exit_code"], 0)
            self.assertEqual(res_ok.structured_content["report"]["status"], "clean")
            self.assertEqual(
                res_ok.structured_content["report"]["bundle_config"]["uncompress_native_libraries"]["alignment"],
                "PAGE_ALIGNMENT_16K",
            )
            self.assertEqual(self.snapshot(fixtures_dir), before_snap)

            # 3. fail_on="high" treats medium-only KM102 as advisory (exit 0)
            res_high = await client.call_tool(
                "check_kmp_16kb",
                {"project_dir": str(med_proj), "fail_on": "high"},
            )
            self.assertFalse(res_high.is_error, res_high.content)
            self.assertEqual(res_high.structured_content["exit_code"], 0)
            self.assertEqual(res_high.structured_content["report"]["status"], "clean")
            self.assertEqual(res_high.structured_content["report"]["summary"]["blocking_finding_count"], 0)
            self.assertEqual(res_high.structured_content["report"]["summary"]["finding_count"], 1)

            # 4. Missing path with Windows user home -> exit 2 + redacted
            res_missing = await client.call_tool(
                "check_kmp_16kb",
                {"aab_path": r"C:\Users\HiddenUser\builds\missing.aab"},
            )
            self.assertFalse(res_missing.is_error, res_missing.content)
            self.assertEqual(res_missing.structured_content["exit_code"], 2)
            self.assertEqual(res_missing.structured_content["report"]["status"], "unable")
            serialized_missing = json.dumps(res_missing.structured_content)
            self.assertNotIn("HiddenUser", serialized_missing)
            self.assertIn("<USER_HOME>", serialized_missing)


if __name__ == "__main__":
    unittest.main()
