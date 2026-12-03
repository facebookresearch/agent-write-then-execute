# Copyright (c) Meta Platforms, Inc. and affiliates.
# @lint-ignore-every LICENSELINT -- public-candidate header; release/license approval remains pending.
# @lint-ignore-every AUTODEPS2 -- standalone public-candidate analysis, not an fbcode Buck target.
"""Check the tables against a frozen comparand without modifying inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

CHECKSUM_HEADER: tuple[str, ...] = (
    "# Copyright (c) Meta Platforms, Inc. and affiliates.",
    "#",
    "# This source code is licensed under the MIT license found in the",
    "# LICENSE file in the root directory of this source tree.",
    "",
)


INPUTS: tuple[str, ...] = (
    "analysis/make_tables.py",
    "expected/claims.json",
    "expected/tables.md",
    "data/corpus_flags.json",
)
DEFINITIONS: tuple[str, ...] = ("exec_mmap", "broad", "code")
FORMATTER_SHA256: str = (
    "29d0fb109db9824fdd43a33511602139e4451bbb14b9f49c4502c2dedb5fd8e8"
)


FROZEN_INPUT_PINS: dict[str, str] = {
    "analysis/make_tables.py": "29d0fb109db9824fdd43a33511602139e4451bbb14b9f49c4502c2dedb5fd8e8",
    "expected/claims.json": "cd7f040e7d169a810edb4feaba3e2fd52891cdc076969a0799b2b4b62e2083d7",
    "expected/tables.md": "83b9d6d0da07dc3e4d662ffd2beee70be7287f29cfa4674d5094ed934a1faf6c",
    "data/corpus_flags.json": "5b02e036d3c88a7139638e2f340c03331b317124fc88be48c891893c326b63a8",
}


def read_inputs(root: Path) -> dict[str, bytes]:
    declaration = root / "INPUTS.sha256"
    if declaration.is_symlink() or not declaration.is_file():
        raise ValueError("checksum declaration is not a regular input")
    rows = declaration.read_text(encoding="ascii").splitlines()
    if tuple(rows[: len(CHECKSUM_HEADER)]) != CHECKSUM_HEADER:
        raise ValueError("checksum declaration copyright header differs")
    rows = rows[len(CHECKSUM_HEADER) :]
    if len(rows) != len(INPUTS):
        raise ValueError("unexpected checksum count")
    contents = {}
    for name, row in zip(INPUTS, rows, strict=True):
        digest, sep, path = row.partition("  ")
        if not sep or path != name or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("unexpected checksum row")
        if digest != FROZEN_INPUT_PINS[name]:
            raise ValueError(
                f"checksum declaration differs from the frozen source: {name}"
            )
        item = root / name
        current = root
        for part in Path(name).parts:
            current = current / part
            if current.is_symlink():
                raise ValueError(f"symlink in input path: {name}")
        if item.is_symlink() or not item.is_file():
            raise ValueError(f"not a regular input: {name}")
        data = item.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"checksum mismatch: {name}")
        contents[name] = data
    return contents


def recount(
    rows: list[dict[str, str | bool]], expected: dict[str, dict[str, int]]
) -> None:
    if any(
        set(row) != {"expected", *DEFINITIONS}
        or row["expected"] not in {"P", "N"}
        or any(type(row[k]) is not bool for k in DEFINITIONS)
        for row in rows
    ):
        raise ValueError("invalid corpus projection")
    positive = [row for row in rows if row["expected"] == "P"]
    negative = [row for row in rows if row["expected"] == "N"]
    if not positive or not negative:
        raise ValueError("both corpus populations must be present")
    for key in DEFINITIONS:
        counts = {
            "detected": sum(row[key] is True for row in positive),
            "positives": len(positive),
            "false_joins": sum(row[key] is True for row in negative),
            "negatives": len(negative),
        }
        if expected[key] != counts:
            raise ValueError(f"corpus recount does not match: {key}")
    print(
        f"Corpus: {len(positive)} positive and {len(negative)} negative rows; all three definitions match"
    )


def verify(root: Path) -> None:
    inputs = read_inputs(root)
    source, claims, comparand, flags = (inputs[name] for name in INPUTS)
    if hashlib.sha256(source).hexdigest() != FORMATTER_SHA256:
        raise ValueError("formatter differs from the reviewed source")
    with TemporaryDirectory() as work:
        scratch = Path(work)
        for name, data in zip(INPUTS[:2], (source, claims), strict=True):
            path = scratch / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        subprocess.run(
            [sys.executable, "-I", INPUTS[0]],
            cwd=scratch,
            check=True,
            env={"HOME": str(scratch), "LC_ALL": "C.UTF-8"},
            capture_output=True,
            timeout=10,
        )
        actual = (scratch / INPUTS[2]).read_bytes()
        if actual != comparand:
            raise ValueError("regenerated table differs from the frozen comparand")
    print(
        f"Tables: {len(actual)} bytes match; SHA-256 {hashlib.sha256(actual).hexdigest()}"
    )
    recount(json.loads(flags), json.loads(claims)["corpus.exeA"]["value"])


def main() -> int:
    argparse.ArgumentParser(
        description="Verify the offline study table package."
    ).parse_args()
    try:
        verify(Path(__file__).resolve().parent)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
