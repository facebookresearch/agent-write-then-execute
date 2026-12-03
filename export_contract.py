# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

"""Validate the finite recorded-data export without following links."""

from __future__ import annotations

import hashlib
import json
import re
import stat
from pathlib import Path, PurePosixPath
from typing import Any

MANIFEST_NAME: str = "EXPORT_MANIFEST.json"
MAX_MEMBERS: int = 64


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(data: bytes) -> Any:
    return json.loads(data, object_pairs_hook=unique_object)


def canonical_path(name: str) -> str:
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or str(path) != name
        or any(part in {".", ".."} for part in path.parts)
        or "\\" in name
        or len(path.parts) > 8
    ):
        raise ValueError(f"noncanonical member path: {name}")
    if any(part in {".git", "__pycache__"} for part in path.parts) or path.suffix in {
        ".pyc",
        ".pyo",
    }:
        raise ValueError(f"reserved export member path: {name}")
    return name


def directories(names: list[str]) -> list[str]:
    return sorted(
        {
            str(parent)
            for name in names
            for parent in PurePosixPath(name).parents
            if str(parent) != "."
        }
    )


def checked_path(root: Path, name: str) -> Path:
    canonical_path(name)
    for component in (root.absolute(), *root.absolute().parents):
        if component.is_symlink():
            raise ValueError("symlink in source/export root")
    current = root
    for part in PurePosixPath(name).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"symlink in member path: {name}")
    return current


def file_record(path: Path) -> dict[str, object]:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"not a regular member: {path.name}")
    if info.st_nlink != 1:
        raise ValueError(f"multi-linked export member: {path.name}")
    data = path.read_bytes()
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "mode": f"{stat.S_IMODE(info.st_mode):04o}",
        "type": "regular",
    }


def read_manifest(path: Path) -> dict[str, Any]:
    document = read_json(path.read_bytes())
    if not isinstance(document, dict) or set(document) != {
        "schema",
        "profile",
        "files",
        "directories",
    }:
        raise ValueError("invalid export manifest fields")
    if document["schema"] != 1 or document["profile"] != "recorded-data-analysis-only":
        raise ValueError("unsupported export manifest profile")
    rows = document["files"]
    if not isinstance(rows, list) or not 1 <= len(rows) < MAX_MEMBERS:
        raise ValueError("invalid export manifest member count")
    names = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "path",
            "sha256",
            "bytes",
            "mode",
            "type",
        }:
            raise ValueError("invalid export manifest member fields")
        validate_row(row)
        names.append(row["path"])
    if names != sorted(set(names)) or MANIFEST_NAME in names:
        raise ValueError("duplicate or unordered manifest members")
    if document["directories"] != directories(names):
        raise ValueError("manifest directory inventory differs")
    return document


def validate_row(row: dict[str, Any]) -> None:
    if not isinstance(row["path"], str):
        raise ValueError("member path must be a string")
    canonical_path(row["path"])
    if not isinstance(row["sha256"], str) or not re.fullmatch(
        "[0-9a-f]{64}", row["sha256"]
    ):
        raise ValueError("invalid member digest")
    if type(row["bytes"]) is not int or row["bytes"] <= 0:
        raise ValueError("invalid member size")
    if row["mode"] != "0644" or row["type"] != "regular":
        raise ValueError("unsupported member type or mode")


def inventory(root: Path, expected: set[str]) -> tuple[set[str], set[str]]:
    files: set[str] = set()
    dirs: set[str] = set()
    pending = [root]
    allowed_dirs = set(directories(sorted(expected)))
    while pending:
        parent = pending.pop()
        for item in parent.iterdir():
            name = item.relative_to(root).as_posix()
            if item.is_symlink():
                raise ValueError(f"symlink in member path: {name}")
            if parent == root and name == ".git" and item.is_dir():
                continue
            if item.is_dir() and name in allowed_dirs:
                dirs.add(name)
                pending.append(item)
            elif item.is_file() and name in expected:
                files.add(name)
            else:
                raise ValueError(f"undeclared or special export member: {name}")
    return files, dirs


def verify_export(root: Path, manifest_sha256: str | None = None) -> dict[str, object]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("export root must be a regular directory")
    manifest = checked_path(root, MANIFEST_NAME)
    manifest_record = file_record(manifest)
    if manifest_record["mode"] != "0644":
        raise ValueError("export manifest own mode must be 0644")
    if manifest_sha256 is not None and manifest_record["sha256"] != manifest_sha256:
        raise ValueError("export manifest external pin differs")
    document = read_manifest(manifest)
    expected = {MANIFEST_NAME, *(row["path"] for row in document["files"])}
    actual_files, actual_dirs = inventory(root, expected)
    if actual_files != expected or actual_dirs != set(document["directories"]):
        raise ValueError("export member inventory differs")
    for row in document["files"]:
        item = checked_path(root, row["path"])
        if file_record(item) != {
            key: value for key, value in row.items() if key != "path"
        }:
            raise ValueError(f"export member identity differs: {row['path']}")
        if item.suffix == ".json":
            read_json(item.read_bytes())
    return {
        "status": "PASS",
        "files": len(expected),
        "manifest_sha256": manifest_record["sha256"],
    }
