"""Risk-focused tests using synthetic inputs only (Python 3.10+)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SKILLS = Path(os.environ.get("COM2GPT_SKILLS_ROOT", ROOT / "skills"))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


INIT_PATH = SKILLS / "com2gpt-project" / "scripts" / "init_project.py"
PACK_PATH = SKILLS / "com2gpt-execute" / "scripts" / "package_return.py"
VERIFY_PATH = PACK_PATH.with_name("verify_return.py")
init = load_module("com2gpt_init", INIT_PATH)
pack = load_module("com2gpt_package", PACK_PATH)


class HelpersTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="com2gpt-test-")
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "示例项目 with spaces"
        self.output = self.base / "returns" / "result.zip"

    def tearDown(self):
        self.temporary.cleanup()

    def make_inputs(self):
        (self.root / "runs" / "demo").mkdir(parents=True)
        (self.root / "runs" / "demo" / "数据.csv").write_text(
            "x,y\n1,2\n2,4\n", encoding="utf-8"
        )
        (self.root / "runs" / "demo" / "run.log").write_text(
            "synthetic example: no scientific claim\n", encoding="utf-8"
        )
        (self.root / "params.json").write_text('{"example": true}\n', encoding="utf-8")

    def symlink(self, target: Path, link: Path):
        try:
            link.symlink_to(target, target_is_directory=target.is_dir())
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation unavailable: {exc}")

    def test_initializer_preview_and_idempotent_preservation(self):
        preview = init.initialize(self.root, "合成示例")
        self.assertEqual(preview["action"], "preview")
        self.assertFalse(self.root.exists())
        self.assertTrue(preview["requires_create_root"])
        with self.assertRaises(ValueError):
            init.initialize(self.root, "合成示例", True)
        self.assertFalse(self.root.exists())
        first = init.initialize(self.root, "合成示例", True, create_root=True)
        self.assertEqual(set(first["created"]), set(init.FILES))
        self.assertIn("合成示例", (self.root / "PROJECT.md").read_text(encoding="utf-8"))
        (self.root / "PROJECT.md").write_bytes(b"existing user content\n")
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        again = init.initialize(self.root, "different name", True)
        self.assertEqual(again["created"], [])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_initializer_conflicting_directory_has_no_partial_write(self):
        (self.root / "STATUS.md").mkdir(parents=True)
        with self.assertRaises(ValueError):
            init.initialize(self.root, "Example", True)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / "PROJECT.md").exists())

    def test_initializer_rejects_symlink_root_parent_and_entry(self):
        self.root.mkdir()
        alias = self.base / "alias"
        self.symlink(self.root, alias)
        for candidate in (alias, alias / "nested"):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                init.initialize(candidate, "Example", True)
        outside = self.base / "outside.txt"
        outside.write_bytes(b"untouched")
        self.symlink(outside, self.root / "PROJECT.md")
        with self.assertRaises(ValueError):
            init.initialize(self.root, "Example", True)
        self.assertEqual(outside.read_bytes(), b"untouched")

    def test_pack_preview_and_manifest_round_trip(self):
        self.make_inputs()
        before = {p.relative_to(self.root).as_posix(): p.read_bytes()
                  for p in self.root.rglob("*") if p.is_file()}
        includes = ["runs/demo", "params.json", "runs/demo/run.log"]
        preview = pack.package(self.root, includes, self.output)
        self.assertEqual(preview["file_count"], 3)
        self.assertFalse(self.output.parent.exists())
        result = pack.package(self.root, includes, self.output, True)
        self.assertEqual(result["action"], "applied")
        with zipfile.ZipFile(self.output) as archive:
            self.assertIsNone(archive.testzip())
            manifest = json.loads(archive.read(pack.MANIFEST))
            self.assertEqual(manifest["format"], "com2gpt-return-v1")
            self.assertEqual(set(archive.namelist()), set(before) | {pack.MANIFEST})
            self.assertNotIn(str(self.root), json.dumps(manifest))
            for entry in manifest["files"]:
                payload = archive.read(entry["path"])
                self.assertEqual(entry["size_bytes"], len(payload))
                self.assertEqual(entry["sha256"], hashlib.sha256(payload).hexdigest())
                self.assertEqual(payload, before[entry["path"]])
        self.assertEqual(before, {p.relative_to(self.root).as_posix(): p.read_bytes()
                                  for p in self.root.rglob("*") if p.is_file()})

    def test_pack_rejects_traversal_absolute_and_whole_root_selection(self):
        self.make_inputs()
        for include in ("../outside.txt", str(self.base / "outside.txt"),
                        "C:\\private\\file.txt", ".", ""):
            with self.subTest(include=include), self.assertRaises(ValueError):
                pack.package(self.root, [include], self.output, True)
        self.assertFalse(self.output.exists())

    def test_pack_rejects_hidden_or_credential_files_without_silent_omission(self):
        self.make_inputs()
        for name in (".env", "credentials.json", "private.key", "client_secret_demo.json"):
            candidate = self.root / "runs" / "demo" / name
            candidate.write_bytes(b"synthetic placeholder, not a credential")
            with self.subTest(name=name), self.assertRaises(ValueError):
                pack.package(self.root, ["runs/demo"], self.output, True)
            candidate.unlink()
        self.assertFalse(self.output.exists())

    def test_pack_rejects_symlink_files_directories_and_root(self):
        self.make_inputs()
        outside = self.base / "outside.txt"
        outside.write_bytes(b"not selected")
        self.symlink(outside, self.root / "runs" / "demo" / "alias.txt")
        with self.assertRaises(ValueError):
            pack.package(self.root, ["runs/demo"], self.output, True)
        (self.root / "runs" / "demo" / "alias.txt").unlink()
        self.symlink(self.root / "runs", self.root / "alias-dir")
        with self.assertRaises(ValueError):
            pack.package(self.root, ["alias-dir/demo"], self.output, True)
        self.symlink(self.root, self.base / "alias-root")
        with self.assertRaises(ValueError):
            pack.package(self.base / "alias-root", ["runs/demo"], self.output, True)
        self.assertFalse(self.output.exists())

    def test_pack_rejects_internal_output_and_preserves_existing_output(self):
        self.make_inputs()
        with self.assertRaises(ValueError):
            pack.package(self.root, ["runs/demo"], self.root / "return.zip", True)
        self.output.parent.mkdir()
        self.output.write_bytes(b"existing archive placeholder")
        with self.assertRaises(FileExistsError):
            pack.package(self.root, ["runs/demo"], self.output, True)
        self.assertEqual(self.output.read_bytes(), b"existing archive placeholder")

    def test_pack_protects_manifest_name_and_case_portability(self):
        self.make_inputs()
        reserved = self.root / "RETURN_MANIFEST.JSON"
        reserved.write_bytes(b"reserved name")
        with self.assertRaises(ValueError):
            pack.package(self.root, [reserved.name], self.output, True)
        upper = self.root / "runs" / "demo" / "RUN.LOG"
        if upper.exists():
            return  # The filesystem itself disallows distinct case-only names.
        upper.write_bytes(b"case collision")
        with self.assertRaises(ValueError):
            pack.package(self.root, ["runs/demo"], self.output, True)

    def test_pack_detects_modified_input_and_removes_working_archive(self):
        self.make_inputs()
        original = pack.stream_file
        changed = False

        def change_after_read(path, expected, target=None):
            nonlocal changed
            result = original(path, expected, target)
            if target is not None and not changed:
                changed = True
                with path.open("ab") as stream:
                    stream.write(b"changed during packaging\n")
            return result

        with patch.object(pack, "stream_file", side_effect=change_after_read):
            with self.assertRaises(ValueError):
                pack.package(self.root, ["runs/demo"], self.output, True)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.iterdir()), [])

    def test_pack_detects_added_file_in_selected_directory(self):
        self.make_inputs()
        original = pack.stream_file
        changed = False

        def add_after_read(path, expected, target=None):
            nonlocal changed
            result = original(path, expected, target)
            if target is not None and not changed:
                changed = True
                (self.root / "runs" / "demo" / "new.csv").write_bytes(b"new\n")
            return result

        with patch.object(pack, "stream_file", side_effect=add_after_read):
            with self.assertRaises(ValueError):
                pack.package(self.root, ["runs/demo"], self.output, True)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.iterdir()), [])

    def test_pack_publish_failure_cleans_its_partial_output(self):
        self.make_inputs()

        operation = "rename" if os.name == "nt" else "link"
        with patch.object(pack.os, operation, side_effect=OSError("synthetic publish failure")):
            with self.assertRaises(OSError):
                pack.package(self.root, ["runs/demo"], self.output, True)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.iterdir()), [])

    def test_pack_output_created_mid_run_is_not_overwritten(self):
        self.make_inputs()
        original = pack.publish

        def another_writer(temp, output):
            output.write_bytes(b"another writer")
            original(temp, output)

        with patch.object(pack, "publish", side_effect=another_writer):
            with self.assertRaises(FileExistsError):
                pack.package(self.root, ["runs/demo"], self.output, True)
        self.assertEqual(self.output.read_bytes(), b"another writer")
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])

    def test_portable_names_and_directory_collision(self):
        for name in ("a\\b.txt", "CON.txt", "x/aux", "x/LPT¹.log", "trailing.", "a:b", "a "):
            with self.subTest(name=name), self.assertRaises(ValueError):
                pack.portable_parts(name)
        for names in (["A/a", "a/b"], ["a", "a/b"], ["é/a", "e\u0301/b"]):
            with self.subTest(names=names), self.assertRaises(ValueError):
                pack.check_portable_names(names)

    def test_compression_levels_are_effective(self):
        self.root.mkdir()
        (self.root / "large.txt").write_bytes(b"repeatable data " * 10000)
        zero = self.base / "zero.zip"
        nine = self.base / "nine.zip"
        pack.package(self.root, ["large.txt"], zero, True, 0)
        pack.package(self.root, ["large.txt"], nine, True, 9)
        self.assertGreater(zero.stat().st_size, nine.stat().st_size)
        with self.assertRaises(ValueError):
            pack.package(self.root, ["large.txt"], self.output, False, 10)

    def test_receiver_verifies_and_rejects_changed_or_extra_files(self):
        self.make_inputs()
        pack.package(self.root, ["runs/demo"], self.output, True)
        def run(path):
            return subprocess.run([sys.executable, str(VERIFY_PATH), str(path)],
                                  capture_output=True, text=True, encoding="utf-8")
        good = run(self.output)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(json.loads(good.stdout)["file_count"], 2)
        with zipfile.ZipFile(self.output) as source:
            entries = {name: source.read(name) for name in source.namelist()}
        for scenario in ("changed", "extra", "missing", "duplicate", "unsafe"):
            bad = self.base / (scenario + ".zip")
            content = dict(entries)
            target = "runs/demo/run.log"
            if scenario == "changed":
                content[target] = b"x" * len(content[target])
            elif scenario == "extra":
                content["extra.txt"] = b"extra"
            elif scenario == "missing":
                del content[target]
            elif scenario == "unsafe":
                content["../escape.txt"] = b"unsafe"
            with zipfile.ZipFile(bad, "w") as archive:
                for name, payload in content.items():
                    archive.writestr(name, payload)
                if scenario == "duplicate":
                    import warnings
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", UserWarning)
                        archive.writestr(target, content[target])
            with self.subTest(scenario=scenario):
                self.assertEqual(run(bad).returncode, 2)

    def test_cli_works_with_unicode_and_spaces(self):
        environment = os.environ.copy()
        environment["PYTHONIOENCODING"] = "ascii"
        initialized = subprocess.run(
            [sys.executable, str(INIT_PATH), "--root", str(self.root), "--name", "合成示例", "--apply", "--create-root"],
            capture_output=True, text=True, encoding="utf-8", check=True, env=environment,
        )
        self.assertEqual(json.loads(initialized.stdout)["action"], "applied")
        packaged = subprocess.run(
            [sys.executable, str(PACK_PATH), "--root", str(self.root),
             "--include", "PROJECT.md", "STATUS.md", "--output", str(self.output), "--apply"],
            capture_output=True, text=True, encoding="utf-8", check=True, env=environment,
        )
        self.assertEqual(json.loads(packaged.stdout)["file_count"], 2)
        rejected = subprocess.run(
            [sys.executable, str(PACK_PATH), "--root", str(self.root),
             "--include", "PROJECT.md", "--output", str(self.output), "--apply"],
            capture_output=True, text=True, encoding="utf-8", env=environment,
        )
        self.assertEqual(rejected.returncode, 2)
        self.assertIn("不会覆盖", rejected.stderr)


if __name__ == "__main__":
    unittest.main()
