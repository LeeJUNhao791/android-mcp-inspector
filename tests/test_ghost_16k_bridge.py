import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "attribute_16kb_ghost_deps.py"
TOOLKIT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")

ELF64_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
ELF64_PHDR = struct.Struct("<II6Q")


def _load_helper():
    spec = importlib.util.spec_from_file_location("attribute_16kb_ghost_deps_helper", HELPER)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_elf64(*, machine: int = 183, alignment: int = 16384, tag: bytes = b"test") -> bytes:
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
        zf.writestr("AndroidManifest.xml", '<manifest package="com.synthetic.test"/>')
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


class Ghost16kBridgeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="ghost 16k bridge ")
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
                code, report = self.helper.attribute_16kb_ghost_deps_report(
                    artifact_path=str(self.root / "app.aab"),
                    toolkit_root=toolkit,
                )
                self.assertEqual(code, 2)
                self.assertEqual(report["schema_version"], 1)
                self.assertEqual(report["tool"], "ghost-16k")
                self.assertEqual(report["status"], "unable")
                self.assertEqual(report["unaligned_so_count"], 0)
                self.assertEqual(report["attributions"], [])
                self.assertIn("ANDROID_SDK_TOOLKIT_ROOT", report["error"])

    def test_invalid_arguments_and_traversal_return_graceful_unable(self):
        code_none, rep_none = self.helper.attribute_16kb_ghost_deps_report(toolkit_root=TOOLKIT or "")
        self.assertEqual(code_none, 2)
        self.assertEqual(rep_none["status"], "unable")

        code_both, rep_both = self.helper.attribute_16kb_ghost_deps_report(
            artifact_path=str(self.root / "a.aab"),
            page_size_report_path=str(self.root / "r.json"),
            toolkit_root=TOOLKIT or "",
        )
        self.assertEqual(code_both, 2)
        self.assertEqual(rep_both["status"], "unable")

        code_trav, rep_trav = self.helper.attribute_16kb_ghost_deps_report(
            artifact_path="../secret.aab",
            toolkit_root=TOOLKIT or "",
        )
        self.assertEqual(code_trav, 2)
        self.assertEqual(rep_trav["status"], "unable")

    def test_bridge_and_cli_parity_with_v017_toolkit(self):
        if not TOOLKIT:
            self.skipTest("ANDROID_SDK_TOOLKIT_ROOT is not configured.")
        checker = Path(TOOLKIT) / "skills/ghost-16k/scripts/ghost_16k.py"
        if not checker.is_file():
            self.skipTest("Configured ANDROID_SDK_TOOLKIT_ROOT predates v0.17.0 ghost-16k.")

        so_4k = _make_elf64(alignment=4096, tag=b"bridge-4k")
        so_16k = _make_elf64(alignment=16384, tag=b"bridge-16k")

        aab = _make_aab(
            self.root / "--app release.aab",
            {"base/lib/arm64-v8a/libghost.so": so_4k},
        )
        cache = self.root / "gradle_cache"
        f21 = cache / "modules-2" / "files-2.1"
        _make_aar(
            f21 / "com.legacy" / "ghost-lib" / "1.0.0" / "h1" / "ghost-lib-1.0.0.aar",
            {"jni/arm64-v8a/libghost.so": so_4k},
        )
        _make_aar(
            f21 / "com.legacy" / "ghost-lib" / "1.2.0" / "h2" / "ghost-lib-1.2.0.aar",
            {"jni/arm64-v8a/libghost.so": so_16k},
        )

        deps = self.root / "deps.txt"
        deps.write_text(
            "releaseRuntimeClasspath - Runtime classpath\n"
            "+--- com.acme:top-sdk:2.0.0\n"
            "|    \\--- com.legacy:ghost-lib:1.0.0\n",
            encoding="utf-8",
        )
        project = self.root / "app_project"
        (project / "app").mkdir(parents=True)
        (project / "app" / "build.gradle.kts").write_text(
            'dependencies {\n    implementation("com.acme:top-sdk:2.0.0")\n}\n',
            encoding="utf-8",
        )

        before_proj = self.snapshot(project)
        before_cache = self.snapshot(cache)

        direct = subprocess.run(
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
                str(aab),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(direct.returncode, 1, direct.stderr)
        expected = json.loads(direct.stdout)

        code, report = self.helper.attribute_16kb_ghost_deps_report(
            artifact_path=str(aab),
            deps_path=str(deps),
            gradle_cache_dir=str(cache),
            project_root=str(project),
            toolkit_root=TOOLKIT,
        )
        self.assertEqual(code, 1)
        self.assertEqual(report, expected)
        self.assertEqual(report["unaligned_so_count"], 1)
        attr = report["attributions"][0]
        self.assertEqual(attr["owner_coordinate"], "com.legacy:ghost-lib:1.0.0")
        self.assertEqual(attr["dependency_chain"], ["com.acme:top-sdk:2.0.0", "com.legacy:ghost-lib:1.0.0"])
        self.assertEqual(attr["project_declaration"]["primary"]["file"], "app/build.gradle.kts")
        self.assertEqual(attr["project_declaration"]["primary"]["line"], 2)
        self.assertEqual(attr["local_cache_upgrade"]["recommendation"], "upgrade_verified_in_local_cache")
        self.assertEqual(attr["local_cache_upgrade"]["target_version"], "1.2.0")
        self.assertEqual(self.snapshot(project), before_proj)
        self.assertEqual(self.snapshot(cache), before_cache)

        # CLI helper invocation on aligned AAB -> exit 0
        aligned_aab = _make_aab(
            self.root / "clean.aab",
            {"base/lib/arm64-v8a/libghost.so": so_16k},
        )
        cli = subprocess.run(
            [sys.executable, "-I", "-B", str(HELPER), str(aligned_aab)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "ANDROID_SDK_TOOLKIT_ROOT": TOOLKIT},
            timeout=60,
        )
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(json.loads(cli.stdout)["status"], "aligned")


if __name__ == "__main__":
    unittest.main()
