# Copyright (c) Meta Platforms, Inc. and affiliates.
# @lint-ignore-every LICENSELINT -- proposed public artifact header; release approval remains pending.
# @lint-ignore-every AUTODEPS2 -- standalone standard-library artifact, not an fbcode Buck target.
"""Replay the permitted A2 recorded-data analysis into a fresh output directory."""

from __future__ import annotations

import argparse
import hashlib
import json
import resource
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from data_analysis.check_tables import DEFINITIONS, INPUTS, read_inputs


def output_path(root: Path, supplied: str) -> Path:
    path = Path(supplied).absolute()
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError("output path contains a symlink")
    path = path.resolve()
    if path == root or root in path.parents or path in root.parents:
        raise ValueError("output and source directories must be disjoint")
    if path.exists() or not path.parent.is_dir():
        raise ValueError("output must be absent, with an existing parent directory")
    return path


def corpus_counts(flags: bytes) -> dict[str, dict[str, int]]:
    rows = json.loads(flags)
    if not isinstance(rows, list) or not rows:
        raise ValueError("corpus input must contain records")
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"expected", *DEFINITIONS}:
            raise ValueError("invalid corpus record fields")
        if row["expected"] not in {"P", "N"}:
            raise ValueError("invalid corpus label")
        if any(type(row[key]) is not bool for key in DEFINITIONS):
            raise ValueError("corpus definition outcomes must be booleans")
    positive = [row for row in rows if row["expected"] == "P"]
    negative = [row for row in rows if row["expected"] == "N"]
    if not positive or not negative:
        raise ValueError("both populations must be present")
    return {
        key: {
            "detected": sum(row[key] for row in positive),
            "positives": len(positive),
            "false_joins": sum(row[key] for row in negative),
            "negatives": len(negative),
        }
        for key in DEFINITIONS
    }


def generate(inputs: dict[str, bytes], counts: dict[str, dict[str, int]]) -> bytes:
    claims = json.loads(inputs["expected/claims.json"])
    if claims["corpus.exeA"]["value"] != counts:
        raise ValueError("recount differs from the recorded aggregate")
    claims["corpus.exeA"]["value"] = counts
    with TemporaryDirectory(prefix="a2-data-replay-") as temporary:
        scratch = Path(temporary)
        (scratch / "analysis").mkdir()
        (scratch / "expected").mkdir()
        (scratch / "analysis/make_tables.py").write_bytes(inputs[INPUTS[0]])
        (scratch / "expected/claims.json").write_text(json.dumps(claims))
        subprocess.run(
            [sys.executable, "-I", "analysis/make_tables.py"],
            cwd=scratch,
            env={"HOME": str(scratch), "LC_ALL": "C.UTF-8"},
            capture_output=True,
            check=True,
            timeout=10,
        )
        return (scratch / "expected/tables.md").read_bytes()


def replay(root: Path, destination: Path) -> dict[str, object]:
    started = time.monotonic()
    inputs = read_inputs(root / "data_analysis")
    counts = corpus_counts(inputs["data/corpus_flags.json"])
    actual = generate(inputs, counts)
    if actual != inputs["expected/tables.md"]:
        raise ValueError("newly generated tables differ from the frozen comparand")
    report = {
        "profile": "recorded-data-analysis-only",
        "status": "PASS",
        "full_paper_reproduction": False,
        "input_level": "recorded per-case flags and recorded aggregates",
        "outputs": {
            "tables.md": {
                "bytes": len(actual),
                "sha256": hashlib.sha256(actual).hexdigest(),
            },
            "corpus_counts.json": counts,
        },
        "duration_seconds": time.monotonic() - started,
        "peak_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "not_replayed": [
            "raw event labels",
            "full claims builder",
            "original executable or kernel experiments",
        ],
    }
    destination.mkdir()
    (destination / "tables.md").write_bytes(actual)
    (destination / "corpus_counts.json").write_text(json.dumps(counts, indent=2) + "\n")
    (destination / "replay_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("data-analysis",), required=True)
    parser.add_argument(
        "--out", required=True, help="New directory outside the artifact"
    )
    args = parser.parse_args()
    try:
        root = Path(__file__).resolve().parent
        report = replay(root, output_path(root, args.out))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
