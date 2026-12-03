# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

"""Test export integrity and the recorded-data boundary on an actual clean tree."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from ..export_contract import read_json, verify_export
else:
    from export_contract import read_json, verify_export


class ExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        root = Path(__file__).absolute().parents[1]
        verify_export(root)
        with TemporaryDirectory(prefix="a2-export-baseline-") as temporary:
            out = Path(temporary) / "out"
            process = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(root / "safe_replay.py"),
                    "--profile",
                    "data-analysis",
                    "--out",
                    str(out),
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if (
                process.returncode != 0
                or read_json((out / "replay_report.json").read_bytes())["status"]
                != "PASS"
            ):
                raise AssertionError(
                    "positive replay baseline failed: " + process.stderr
                )

    def setUp(self) -> None:
        temporary = TemporaryDirectory(prefix="a2-export-control-")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.root = self.work / "tree"
        source = Path(__file__).absolute().parents[1]
        verify_export(source)
        document = read_json((source / "EXPORT_MANIFEST.json").read_bytes())
        self.root.mkdir()
        names = [row["path"] for row in document["files"]] + [
            "EXPORT_MANIFEST.json"
        ]
        for name in names:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, target)

    def write_manifest(self, document: dict[str, object]) -> None:
        (self.root / "EXPORT_MANIFEST.json").write_text(
            json.dumps(document, indent=2) + "\n"
        )

    def run_checksum_check(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(self.root / "data_analysis/check_tables.py"),
            ],
            cwd=self.work,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_checksum_notice_preserves_strict_rows(self) -> None:
        declaration = self.root / "data_analysis/INPUTS.sha256"
        original = declaration.read_text(encoding="ascii")
        notice, rows = original.split("\n\n", 1)
        records = rows.splitlines(keepends=True)
        prefix = notice + "\n\n"
        baseline = self.run_checksum_check()
        self.assertEqual(baseline.returncode, 0, baseline.stdout + baseline.stderr)
        header_error = "checksum declaration copyright header differs"
        count_error = "unexpected checksum count"
        row_error = "unexpected checksum row"
        cases = (
            ("missing notice", rows, header_error),
            ("changed notice", original.replace("Copyright", "Other", 1), header_error),
            ("late notice", "\n" * 16 + original, header_error),
            ("missing separator", original.replace("\n\n", "\n", 1), header_error),
            ("repeated notice", prefix + original, count_error),
            ("extra comment", prefix + "# extra\n" + rows, count_error),
            ("missing row", prefix + "".join(records[:-1]), count_error),
            ("extra row", original + records[-1], count_error),
            ("reordered rows", prefix + "".join(reversed(records)), row_error),
        )
        for name, changed, expected in cases:
            with self.subTest(case=name):
                declaration.write_text(changed, encoding="ascii")
                process = self.run_checksum_check()
                self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
                self.assertIn(expected, process.stderr)
        declaration.write_text(original, encoding="ascii")

    def test_clean_export_and_external_pin(self) -> None:
        pin = hashlib.sha256(
            (self.root / "EXPORT_MANIFEST.json").read_bytes()
        ).hexdigest()
        self.assertEqual(verify_export(self.root, pin)["status"], "PASS")
        with self.assertRaisesRegex(ValueError, "external pin differs"):
            verify_export(self.root, "0" * 64)

    def test_duplicate_manifest_member_is_refused(self) -> None:
        document = json.loads((self.root / "EXPORT_MANIFEST.json").read_text())
        document["files"].insert(0, document["files"][0])
        self.write_manifest(document)
        with self.assertRaisesRegex(
            ValueError, "duplicate or unordered manifest members"
        ):
            verify_export(self.root)

    def test_duplicate_json_manifest_key_is_refused(self) -> None:
        path = self.root / "EXPORT_MANIFEST.json"
        path.write_text(
            path.read_text().replace('"schema": 1', '"schema": 1, "schema": 1')
        )
        with self.assertRaisesRegex(ValueError, "duplicate JSON key: schema"):
            verify_export(self.root)

    def test_extra_member_and_directory_are_refused(self) -> None:
        (self.root / ".git").mkdir()
        (self.root / ".git" / "checkout-metadata").write_bytes(b"metadata only")
        self.assertEqual(verify_export(self.root)["status"], "PASS")
        (self.root / "replay_report.json").write_text("{}")
        with self.assertRaisesRegex(
            ValueError, "undeclared or special export member: replay_report.json"
        ):
            verify_export(self.root)
        (self.root / "replay_report.json").unlink()
        (self.root / "unlisted").mkdir()
        with self.assertRaisesRegex(
            ValueError, "undeclared or special export member: unlisted"
        ):
            verify_export(self.root)

    def test_symlink_member_is_refused(self) -> None:
        metadata = self.root / ".git"
        metadata.symlink_to(self.work, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink in member path: .git"):
            verify_export(self.root)
        metadata.unlink()
        item = self.root / "README.md"
        item.unlink()
        item.symlink_to(self.work / "unread-target")
        with self.assertRaisesRegex(ValueError, "symlink in member path: README.md"):
            verify_export(self.root)

    def test_changed_scientific_data_is_refused(self) -> None:
        item = self.root / "data_analysis/data/corpus_flags.json"
        item.write_bytes(item.read_bytes() + b"\n")
        with self.assertRaisesRegex(
            ValueError,
            "export member identity differs: data_analysis/data/corpus_flags.json",
        ):
            verify_export(self.root)
        process = subprocess.run(
            [
                sys.executable,
                "-B",
                str(self.root / "replay.py"),
                "--profile",
                "data-analysis",
                "--out",
                str(self.work / "bad"),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(process.returncode, 1)
        self.assertIn("checksum mismatch: data/corpus_flags.json", process.stderr)
        self.assertFalse((self.work / "bad").exists())

    def test_coherently_repinned_duplicate_input_key_is_refused(self) -> None:
        name = "data_analysis/data/corpus_flags.json"
        item = self.root / name
        original = item.read_text()
        item.write_text(
            original.replace('"expected": "P"', '"expected": "P", "expected": "P"', 1)
        )
        self.assertNotEqual(item.read_text(), original)
        document = json.loads((self.root / "EXPORT_MANIFEST.json").read_text())
        for row in document["files"]:
            if row["path"] == name:
                row["bytes"] = item.stat().st_size
                row["sha256"] = hashlib.sha256(item.read_bytes()).hexdigest()
        self.write_manifest(document)
        with self.assertRaisesRegex(ValueError, "duplicate JSON key: expected"):
            verify_export(self.root)

    def test_changed_mode_is_refused(self) -> None:
        (self.root / "README.md").chmod(0o755)
        with self.assertRaisesRegex(
            ValueError, "export member identity differs: README.md"
        ):
            verify_export(self.root)

    def test_missing_member_and_traversal_are_refused(self) -> None:
        (self.root / "README.md").unlink()
        with self.assertRaisesRegex(ValueError, "export member inventory differs"):
            verify_export(self.root)
        document = json.loads((self.root / "EXPORT_MANIFEST.json").read_text())
        document["files"][0]["path"] = "../escape"
        self.write_manifest(document)
        with self.assertRaisesRegex(ValueError, "noncanonical member path: ../escape"):
            verify_export(self.root)

    def test_multilink_member_and_manifest_are_refused(self) -> None:
        pin = hashlib.sha256(
            (self.root / "EXPORT_MANIFEST.json").read_bytes()
        ).hexdigest()
        alias = self.work / "linked-reader"
        os.link(self.root / "README.md", alias)
        with self.assertRaisesRegex(
            ValueError, "multi-linked export member: README.md"
        ):
            verify_export(self.root, pin)
        alias.unlink()
        os.link(self.root / "EXPORT_MANIFEST.json", alias)
        with self.assertRaisesRegex(
            ValueError, "multi-linked export member: EXPORT_MANIFEST.json"
        ):
            verify_export(self.root, pin)

    def test_manifest_own_mode_is_pinned(self) -> None:
        path = self.root / "EXPORT_MANIFEST.json"
        pin = hashlib.sha256(path.read_bytes()).hexdigest()
        path.chmod(0o600)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), pin)
        with self.assertRaisesRegex(
            ValueError, "export manifest own mode must be 0644"
        ):
            verify_export(self.root, pin)

    def test_reserved_members_cannot_be_explicitly_repinned(self) -> None:
        baseline = json.loads((self.root / "EXPORT_MANIFEST.json").read_text())
        for name in (
            ".git/record.json",
            "nested/__pycache__/record.json",
            "cached.pyc",
            "nested/cached.pyo",
        ):
            with self.subTest(name=name):
                document = json.loads(json.dumps(baseline))
                document["files"][0]["path"] = name
                document["files"].sort(key=lambda row: row["path"])
                self.write_manifest(document)
                with self.assertRaisesRegex(ValueError, "reserved export member path"):
                    verify_export(self.root)

    def test_verified_replay_rejects_symlinked_input_root(self) -> None:
        data = self.root / "data_analysis"
        saved = self.work / "saved-input-root"
        data.rename(saved)
        data.symlink_to(saved, target_is_directory=True)
        out = self.work / "bad-root-output"
        process = subprocess.run(
            [
                sys.executable,
                "-B",
                str(self.root / "safe_replay.py"),
                "--profile",
                "data-analysis",
                "--out",
                str(out),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(process.returncode, 1, process.stderr)
        self.assertIn("symlink in member path: data_analysis", process.stderr)
        self.assertFalse(out.exists())
