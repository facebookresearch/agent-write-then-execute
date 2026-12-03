<!-- Copyright (c) Meta Platforms, Inc. and affiliates. -->

# Contributing to the A2 recorded-data reader

This is a prepared candidate, not a connected public repository. The development and contribution process must be confirmed before release. The existing LICENSE text remains proposed; this document does not approve a license or accept a contribution.

## Development process

Keep changes within the recorded-data analysis and its portable packaging. Add tests for changed behavior and update affected documentation. Preserve scientific source/input/comparator bytes; a failing pin is not permission to change the expected answer. Do not add credentials, private records, executable experiment fixtures, privileged workflows, or model/service dependencies.

From a clean export, run the README's integrity, replay, and unittest commands. Keep all generated reports outside that tree. In the internal source lane, run the owning native tests, Python type checks, and lint before proposing an update. Python uses four-space indentation and the repository formatter.

## Pull requests and contributor agreements

For a future Meta-managed release, Meta's common contribution template describes forking the repository, adding tests, updating documentation, passing tests/lint, and completing its Contributor License Agreement process at <https://code.facebook.com/cla>. The project's eventual contribution terms and release license remain subject to release review. This candidate does not invent a different agreement or claim that a release agreement has been selected.

## Issues

A future public issue should name the revision, Python version, observed behavior, and a minimal synthetic reproduction. Do not include private logs or data. For sensitive findings, use [SECURITY.md](SECURITY.md) instead of a public issue. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for the prepared community template.
