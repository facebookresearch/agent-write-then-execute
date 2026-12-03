# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

"""Verify the complete export before and after invoking the preserved replay engine."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from .export_contract import verify_export
else:
    from export_contract import verify_export


def checked_replay(root: Path, destination: str) -> subprocess.CompletedProcess[str]:
    verify_export(root)
    process = subprocess.run(
        [
            sys.executable,
            "-B",
            str(root / "replay.py"),
            "--profile",
            "data-analysis",
            "--out",
            str(Path(destination).absolute()),
        ],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        timeout=30,
    )
    verify_export(root)
    return process


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("data-analysis",), required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        process = checked_replay(Path(__file__).absolute().parent, args.out)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(process.stdout)
    sys.stderr.write(process.stderr)
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
