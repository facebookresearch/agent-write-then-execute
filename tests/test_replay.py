# Copyright (c) Meta Platforms, Inc. and affiliates.
# @lint-ignore-every LICENSELINT -- proposed public artifact header; approval remains pending.
# @lint-ignore-every AUTODEPS2 -- extracted artifact tests use only the standard library.
"""Exercise the reader replay, frozen data and non-destructive output boundary."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class ReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = TemporaryDirectory(prefix="a2-reader-tests-")
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.root = Path(__file__).resolve().parents[1]

    def run_replay(
        self, root: Path, out: Path, expected: int
    ) -> subprocess.CompletedProcess:
        process = subprocess.run(
            [
                sys.executable,
                str(root / "replay.py"),
                "--profile",
                "data-analysis",
                "--out",
                str(out),
            ],
            cwd=self.work,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(process.returncode, expected, process.stdout + process.stderr)
        return process

    def clone(self, name: str) -> Path:
        subprocess.run(
            [sys.executable, "-B", str(self.root / "verify_export.py")],
            check=True,
            capture_output=True,
            timeout=30,
        )
        document = json.loads((self.root / "EXPORT_MANIFEST.json").read_bytes())
        names = [row["path"] for row in document["files"]] + [
            "EXPORT_MANIFEST.json"
        ]
        target = self.work / name
        target.mkdir()
        for member in names:
            path = target / member
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.root / member, path)
        return target

    def test_fresh_replay_from_independent_cwd(self) -> None:
        out = self.work / "result"
        self.run_replay(self.root, out, 0)
        self.assertEqual(
            (out / "tables.md").read_bytes(),
            (self.root / "data_analysis/expected/tables.md").read_bytes(),
        )
        counts = json.loads((out / "corpus_counts.json").read_text())
        self.assertEqual(
            counts["exec_mmap"],
            {"detected": 16, "positives": 40, "false_joins": 0, "negatives": 20},
        )
        report = json.loads((out / "replay_report.json").read_text())
        self.assertFalse(report["full_paper_reproduction"])

    def test_mutated_inputs_cannot_change_their_pins(self) -> None:
        names = (
            "analysis/make_tables.py",
            "expected/claims.json",
            "expected/tables.md",
            "data/corpus_flags.json",
        )
        for index, name in enumerate(names):
            with self.subTest(name=name):
                root = self.clone(f"mutation-{index}")
                path = root / "data_analysis" / name
                before = path.read_bytes()
                changed = before + b"\n"
                path.write_bytes(changed)
                declaration = root / "data_analysis/INPUTS.sha256"
                declaration.write_text(
                    declaration.read_text().replace(
                        hashlib.sha256(before).hexdigest(),
                        hashlib.sha256(changed).hexdigest(),
                    )
                )
                out = self.work / f"bad-output-{index}"
                self.run_replay(root, out, 1)
                self.assertFalse(out.exists())

    def test_existing_output_is_preserved(self) -> None:
        out = self.work / "caller-data"
        out.mkdir()
        (out / "canary").write_bytes(b"owned by caller")
        self.run_replay(self.root, out, 1)
        self.assertEqual((out / "canary").read_bytes(), b"owned by caller")

    def test_source_output_overlap_is_refused(self) -> None:
        root = self.clone("overlap")
        out = root / "output"
        self.run_replay(root, out, 1)
        self.assertFalse(out.exists())

    def test_symlinked_output_parent_is_refused(self) -> None:
        alias = self.work / "alias"
        alias.symlink_to(self.work, target_is_directory=True)
        self.run_replay(self.root, alias / "output", 1)
        self.assertFalse((self.work / "output").exists())

    def test_missing_or_symlinked_input_is_refused(self) -> None:
        root = self.clone("missing")
        (root / "data_analysis/data/corpus_flags.json").unlink()
        self.run_replay(root, self.work / "missing-out", 1)
        root = self.clone("symlink")
        data = root / "data_analysis/data"
        saved = self.work / "saved-data"
        data.rename(saved)
        data.symlink_to(saved, target_is_directory=True)
        self.run_replay(root, self.work / "symlink-out", 1)

    def test_unavailable_full_profile_does_not_pass(self) -> None:
        process = subprocess.run(
            [
                sys.executable,
                str(self.root / "replay.py"),
                "--profile",
                "full",
                "--out",
                str(self.work / "full"),
            ],
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(process.returncode, 2)
