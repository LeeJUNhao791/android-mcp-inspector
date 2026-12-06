import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from mcp import Client, StdioServerParameters
from test_stdio import elf


ROOT = Path(__file__).resolve().parents[1]
TOOLKIT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")


class PageGuardStdioTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="pageguard mcp ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.apk = self.root / "--sample.apk"
        self.assertTrue(TOOLKIT, "Set ANDROID_SDK_TOOLKIT_ROOT to the compatible Toolkit checkout")

    def client(self, toolkit=TOOLKIT):
        return Client(StdioServerParameters(
            command=sys.executable, args=[str(ROOT / "server.py")], cwd=self.root,
            env={**os.environ, "ANDROID_SDK_TOOLKIT_ROOT": toolkit or ""},
        ))

    def archive(self, path, alignment=None, prefix="lib"):
        with ZipFile(path, "x", compression=ZIP_DEFLATED) as bundle:
            bundle.writestr("AndroidManifest.xml", "synthetic inspection fixture")
            if alignment is not None:
                bundle.writestr(prefix + "/arm64-v8a/libdevice.so", elf(alignment=alignment))

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob("*") if p.is_file()}

    async def call(self, client, code, status, **extra):
        before = self.snapshot()
        result = await client.call_tool("plan_android_16kb_remediation", {
            "artifact_path": str(self.apk), **extra,
        })
        self.assertFalse(result.is_error, result.content)
        data = result.structured_content
        self.assertEqual((data["exit_code"], data["report"]["status"]), (code, status))
        self.assertEqual(data["report"]["tool"], "pageguard")
        self.assertEqual(self.snapshot(), before)
        return data

    async def test_statuses_and_original_tools_remain_available(self):
        self.archive(self.apk)
        async with self.client() as client:
            tools = (await client.list_tools()).tools
            new = next(t for t in tools if t.name == "plan_android_16kb_remediation")
            self.assertEqual(new.input_schema["required"], ["artifact_path"])
            self.assertTrue(new.annotations.read_only_hint)
            self.assertFalse(new.annotations.open_world_hint)
            await self.call(client, 3, "not_applicable")
            self.apk.unlink()
            self.archive(self.apk, 4096)
            await self.call(client, 1, "fail")
            self.apk.unlink()
            self.archive(self.apk, 16384)
            await self.call(client, 0, "pass")
            self.apk.write_bytes(b"not a ZIP")
            await self.call(client, 2, "invalid")

    async def test_dependency_evidence_and_patch_text_are_returned_without_input_writes(self):
        self.archive(self.apk, 4096)
        aar = self.root / "--candidate.aar"
        self.archive(aar, 4096, "jni")
        manifest = self.root / "resolved.json"
        manifest.write_text(json.dumps({"consumer_configuration": "debugRuntimeClasspath",
                                       "artifacts": [{"coordinate": "example:device:1.0", "path": aar.name}]}),
                            encoding="utf-8")
        async with self.client() as client:
            data = await self.call(client, 1, "fail", aars=[str(aar)], aar_manifest=str(manifest))
            library = data["report"]["libraries"][0]
            self.assertEqual(library["origin"]["status"], "single_candidate")
            self.assertEqual(library["remediation"]["category"], "supplier_upgrade")
            self.assertEqual(data["patch_previews"], [])

        project = self.root / "owned project"
        project.mkdir()
        cmake = project / "CMakeLists.txt"
        cmake.write_text('cmake_minimum_required(VERSION 3.22)\nproject(device C)\n'
                         'add_library(device SHARED device.c)\n'
                         'target_link_options(device PRIVATE "-Wl,-z,max-page-size=4096")\n',
                         encoding="utf-8", newline="\n")
        (project / "device.c").write_text("int example(void) { return 1; }\n", encoding="utf-8")
        (project / "libdevice.so").write_bytes(elf(alignment=4096))
        source_map = self.root / "source-map.json"
        source_map.write_text(json.dumps({"project_root": str(project), "libraries": [{
            "entry": "lib/arm64-v8a/libdevice.so", "cmake_file": "CMakeLists.txt", "target": "device",
            "cmake_sha256": hashlib.sha256(cmake.read_bytes()).hexdigest(), "built_library": "libdevice.so",
        }]}), encoding="utf-8")
        async with self.client() as client:
            data = await self.call(client, 1, "fail", source_map=str(source_map))
            self.assertEqual(data["report"]["libraries"][0]["remediation"]["category"], "rebuild_owned_source")
            self.assertEqual(len(data["patch_previews"]), 1)
            self.assertIn("max-page-size=16384", data["patch_previews"][0]["diff"])

    async def test_missing_or_old_toolkit_returns_tool_error(self):
        self.archive(self.apk)
        for toolkit in (None, str(self.root / "old toolkit")):
            async with self.client(toolkit) as client:
                result = await client.call_tool("plan_android_16kb_remediation", {"artifact_path": str(self.apk)})
                self.assertTrue(result.is_error)


if __name__ == "__main__":
    unittest.main()
