<!-- Copyright (c) Meta Platforms, Inc. and affiliates. -->

# A2: recorded-data replay for GitHub

This package recomputes the recorded corpus counts and regenerates the study's aggregate tables. It does not run the original system experiments or reproduce the whole paper. This is a prepared release candidate; code/data release, the proposed license, and hosting have not been approved.

## Run from a clean tree

Use **Linux and CPython 3.12**. The runtime dependency list is [requirements.txt](requirements.txt): standard library only. There is no package installation, model download, service, credential, compiler, GPU, or root requirement. The analysis and tests make no network calls. The GitHub workflow's checkout/Python setup needs GitHub connectivity; its test step does not. The workflow verifies the complete inventory, replays recorded data into a fresh runner-temporary directory, runs the portable tests, and verifies the inventory again.

From this export's root, check its inventory, then replay into a new directory **outside** the tree:

```sh
python3 -B verify_export.py
python3 -B safe_replay.py --profile data-analysis --out /tmp/a2-replay-new
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -p 'test_*.py' -v
python3 -B verify_export.py
```

Use a different absent output directory for each replay. Its parent must exist. Existing files, source/output overlap, and symlinked output paths fail without overwriting caller data. `PYTHONDONTWRITEBYTECODE=1` also reaches child processes launched by the preserved reader tests; `-B` alone would not. Both keep bytecode caches out of the strict export inventory. The tests include a successful baseline before malformed-input controls; they also replay the real pipeline, not a copied checker.

A custodian can supply the manifest's SHA-256 separately. To check that trusted pin as well as local member identities:

```sh
python3 -B verify_export.py --manifest-sha256 <trusted-sha256>
```

The manifest does not authenticate itself. Without an external pin, verification checks consistency with the manifest you received, not who supplied it. The recorded-data verifier independently enforces the scientific input pins. `data_analysis/INPUTS.sha256` starts with the fixed Meta copyright notice and one blank line, followed by exactly four ordered checksum rows. Missing or changed notice text, extra comments, missing/extra rows, reordered paths, and changed digests are rejected.

## What is computed

`safe_replay.py` is the public entry point: it verifies the complete export, including the input-root directory and single-link regular-file/mode constraints, both before and after delegating to the unchanged `replay.py` engine. Do not invoke that lower-level preserved engine as a standalone integrity boundary; its historical input reader does not check the input-root directory itself. Explicitly re-pinned `.git`, `__pycache__`, `.pyc`, and `.pyo` members are reserved and rejected. The manifest itself must be a single-link regular file with mode 0644.

1. Read the pinned per-case projection in `data_analysis/data/corpus_flags.json`: **40 positive and 20 negative cases**, each with outcomes under three execution definitions.
2. Recount detections over the 40 positives and false joins over the 20 negatives for each definition. Require equality with the recorded corpus aggregate.
3. Run `data_analysis/analysis/make_tables.py` in fresh scratch containing only formatter source and the aggregate input. The golden table is not supplied to that producer.
4. Compare the newly generated table, in full, with `data_analysis/expected/tables.md`. Only then create the output directory.

Successful replay exits 0 and writes `tables.md`, `corpus_counts.json`, and `replay_report.json`. The report identifies the recorded-data scope and reports measured duration and child RSS. `full_paper_reproduction` remains false. See [DATA.md](DATA.md) for inputs, denominators, provenance, and limitations. Missing/changed inputs or comparisons return 1; an unsupported `--profile full` returns 2 and creates no output. These are failures, not skipped experiments.

## What ships

[EXPORT_MANIFEST.json](EXPORT_MANIFEST.json) enumerates every regular file by path, byte count, mode, and SHA-256, plus the directory inventory. It includes replay source, both small scientific JSON inputs, checksums, the small table comparator, portable tests, this documentation, and community/CI metadata. [PROVENANCE.json](PROVENANCE.json) identifies the safe input/source pins. [NOTICE.md](NOTICE.md) describes preserved notices and the proposed license.

Generated outputs, caches, virtual environments, intermediate result collections, internal build/review/accounting material, manuscripts, and full-system launchers are not shipped. A real **root `.git` directory** is accepted only as checkout metadata and is not traversed or counted as an export member; a `.git` file or symlink is rejected. This does not relax any nested source/input symlink check. `.gitignore` keeps ordinary generated files out of a future repository; it is not a blanket JSON exclusion. Keep reports outside the strict release tree.

## Limits and contributions

Only the corpus counts are recomputed from per-case flags. Other tables render recorded aggregates; they do not repeat the measurements behind those aggregates. Raw event-label extraction, full claims generation, model/service runs, original host/kernel workflows, and executable experiments are unsupported. There is no acquisition command for those omitted records. Their usefulness to the full original experiments has not been assessed here.

The historical golden table mentions `./run.sh regenerate`; that command is **not** part of this export. Use the replay command above. The comparator is preserved byte-for-byte, including that historical line.

For changes, read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). For sensitive findings, use [SECURITY.md](SECURITY.md); for ordinary help, read [SUPPORT.md](SUPPORT.md). [CHANGELOG.md](CHANGELOG.md) records candidate changes. [LICENSE](LICENSE) preserves the existing proposed text, not a newly selected or approved license. No public repository or anonymous reviewer-access link has been created.
