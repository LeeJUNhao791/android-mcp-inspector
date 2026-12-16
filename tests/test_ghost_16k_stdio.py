import asyncio
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

from mcp import Client, StdioServerParameters


ROOT = Path(__file__).resolve().parents[1]
TOOLKIT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")

ELF64_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
ELF64_PHDR = struct.Struct("<II6Q")


def _make_elf64(*, machine: int = 183, alignment: int = 16384, tag: bytes = b"mcp") -> bytes:
    ehsize = ELF64_HEADER.size
    phentsize = ELF64_PHDR.size
    payload = b"\x00" * 64 + tag
    total = ehsize + phentsize + len(payload)
    header = ELF64_HEADER.pack(
        b"\x7fELF\x02\x01\x01" + b"\x00" * 9,
        3,
        machine,
        1,
        0,
        ehsize,
        0,
        0,
        ehsize,
        phentsize,
        1,
        0,
        0,
        0,
    )
    phdr = ELF64_PHDR.pack(1, 5, 0, 0, 0, total, total, alignment)
    return header + phdr + payload


def _make_aar(path: Path, entries: dict[str, bytes]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as zf:
        zf.writestr("AndroidManifest.xml", '<manifest package="com.synthetic.mcp"/>')
        for name, data in entries.items():
            zf.writestr(name, data)
    return path


def _make_aab(path: Path, entries: dict[str, bytes]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as zf:
        zf.writestr("BundleConfig.pb", b"\x08\x01")
        zf.writestr("base/manifest/AndroidManifest.xml", b"<manifest/>")
        for name, data in entries.items():
            zf.writestr(name, data)
    return path


class Ghost16kStdioTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="ghost 16k mcp ")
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
                    "attribute_16kb_ghost_deps",
                    {"artifact_path": str(self.root / "app.aab")},
                )
                self.assertFalse(result.is_error, result.content)
                data = result.structured_content
                self.assertEqual(data["exit_code"], 2)
                self.assertEqual(data["report"]["tool"], "ghost-16k")
                self.assertEqual(data["report"]["status"], "unable")
                self.assertEqual(data["report"]["unaligned_so_count"], 0)
                self.assertEqual(data["report"]["attributions"], [])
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
            res_empty = await client.call_tool("attribute_16kb_ghost_deps", {})
            self.assertFalse(res_empty.is_error, res_empty.content)
            self.assertEqual(res_empty.structured_content["exit_code"], 2)
            self.assertEqual(res_empty.structured_content["report"]["status"], "unable")

            res_both = await client.call_tool(
                "attribute_16kb_ghost_deps",
                {
                    "artifact_path": str(self.root / "a.aab"),
                    "page_size_report_path": str(self.root / "r.json"),
                },
            )
            self.assertFalse(res_both.is_error, res_both.content)
            self.assertEqual(res_both.structured_content["exit_code"], 2)
            self.assertEqual(res_both.structured_content["report"]["status"], "unable")

    async def test_attribute_16kb_ghost_deps_full_parity_and_read_only_contract(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/ghost-16k/scripts/ghost_16k.py"
        if not checker.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.17.0 ghost-16k.")

        so_4k = _make_elf64(alignment=4096, tag=b"mcp-ghost-4k")
        so_16k = _make_elf64(alignment=16384, tag=b"mcp-ghost-16k")

        aab_unaligned = _make_aab(
            self.root / "--release bundle.aab",
            {"base/lib/arm64-v8a/libghostcodec.so": so_4k},
        )
        aab_aligned = _make_aab(
            self.root / "aligned.aab",
            {"base/lib/arm64-v8a/libghostcodec.so": so_16k},
        )

        cache = self.root / "gradle cache"
        f21 = cache / "modules-2" / "files-2.1"
        _make_aar(
            f21 / "com.legacy.codec" / "native-codec" / "1.4.2" / "h1" / "native-codec-1.4.2.aar",
            {"jni/arm64-v8a/libghostcodec.so": so_4k},
        )
        _make_aar(
            f21 / "com.legacy.codec" / "native-codec" / "2.1.0" / "h2" / "native-codec-2.1.0.aar",
            {"jni/arm64-v8a/libghostcodec.so": so_16k},
        )

        deps = self.root / "deps.txt"
        deps.write_text(
            "releaseRuntimeClasspath - Runtime classpath\n"
            "+--- com.acme.media:video-kit:3.2.0\n"
            "|    \\--- com.legacy.codec:native-codec:1.4.2\n",
            encoding="utf-8",
        )

        project = self.root / "owned app"
        (project / "gradle").mkdir(parents=True)
        (project / "app").mkdir(parents=True)
        (project / "gradle" / "libs.versions.toml").write_text(
            '[versions]\nacmeVideo = "3.2.0"\n\n[libraries]\nacme-video-kit = { module = "com.acme.media:video-kit", version.ref = "acmeVideo" }\n',
            encoding="utf-8",
        )
        (project / "app" / "build.gradle.kts").write_text(
            "dependencies {\n    implementation(libs.acme.video.kit)\n}\n",
            encoding="utf-8",
        )

        before_proj = self.snapshot(project)
        before_cache = self.snapshot(cache)

        direct = await asyncio.to_thread(
            subprocess.run,
            [
                sys.executable,
                "-I",
                "-B",
                str(checker),
                "--format=json",
                f"--deps={deps}",
                f"--gradle-cache={cache}",
                f"--project={project}",
                "--",
                str(aab_unaligned),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(direct.returncode, 1, direct.stderr)
        expected = json.loads(direct.stdout)

        async with self.client() as client:
            # 1. Unaligned AAB -> exit 1 with full parity
            res = await client.call_tool(
                "attribute_16kb_ghost_deps",
                {
                    "artifact_path": str(aab_unaligned),
                    "deps_path": str(deps),
                    "gradle_cache_dir": str(cache),
                    "project_root": str(project),
                },
            )
            self.assertFalse(res.is_error, res.content)
            self.assertEqual(res.structured_content, {"exit_code": 1, "report": expected})
            rep = res.structured_content["report"]
            self.assertEqual(rep["unaligned_so_count"], 1)
            self.assertIn("upgrade_verified_in_local_cache", rep["summary_markdown"])
            attr = rep["attributions"][0]
            self.assertEqual(attr["so_path"], "base/lib/arm64-v8a/libghostcodec.so")
            self.assertEqual(attr["owner_coordinate"], "com.legacy.codec:native-codec:1.4.2")
            self.assertEqual(
                attr["dependency_chain"],
                ["com.acme.media:video-kit:3.2.0", "com.legacy.codec:native-codec:1.4.2"],
            )
            self.assertEqual(attr["project_declaration"]["primary"]["file"], "app/build.gradle.kts")
            self.assertEqual(attr["local_cache_upgrade"]["target_version"], "2.1.0")
            self.assertEqual(self.snapshot(project), before_proj)
            self.assertEqual(self.snapshot(cache), before_cache)

            # 2. Aligned AAB -> exit 0
            res_ok = await client.call_tool(
                "attribute_16kb_ghost_deps",
                {"artifact_path": str(aab_aligned)},
            )
            self.assertFalse(res_ok.is_error, res_ok.content)
            self.assertEqual(res_ok.structured_content["exit_code"], 0)
            self.assertEqual(res_ok.structured_content["report"]["status"], "aligned")
            self.assertEqual(res_ok.structured_content["report"]["unaligned_so_count"], 0)

            # 3. Missing path with Windows user home -> exit 2 + redacted
            res_missing = await client.call_tool(
                "attribute_16kb_ghost_deps",
                {"artifact_path": r"C:\Users\HiddenUser\builds\missing.aab"},
            )
            self.assertFalse(res_missing.is_error, res_missing.content)
            self.assertEqual(res_missing.structured_content["exit_code"], 2)
            self.assertEqual(res_missing.structured_content["report"]["status"], "unable")
            self.assertNotIn("HiddenUser", json.dumps(res_missing.structured_content))
            self.assertIn("<USER_HOME>", json.dumps(res_missing.structured_content))


if __name__ == "__main__":
    unittest.main()
