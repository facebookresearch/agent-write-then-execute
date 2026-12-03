<!-- Copyright (c) Meta Platforms, Inc. and affiliates. -->

# Recorded inputs and replay levels

The two scientific JSON inputs total **10,461 bytes**: `data_analysis/data/corpus_flags.json` (5,423 bytes) and `data_analysis/expected/claims.json` (5,038 bytes). They are preserved inputs, not intermediate outputs to discard. Their source identities are pinned in [PROVENANCE.json](PROVENANCE.json) and the recorded-data checker. No download or private prerequisite is needed for this supported analysis.

## Corpus recount

The flag projection contains 40 positive and 20 negative cases. It preserves each recorded label and three Boolean outcomes, in order. The replay independently sums detections over the 40 positives and false joins over the 20 negatives:

- `exec_mmap`: execution or executable mapping.
- `broad`: also counts interpreter reads.
- `code`: also counts interpreter reads of code.

These definitions label recorded outcomes. This package does not rederive those outcomes from raw events. Each fraction in the generated corpus table carries its positive or negative denominator; the report keeps both populations separate.

## Aggregate table regeneration

Despite its historical `expected/` path, `claims.json` is the **recorded aggregate input** read by `analysis/make_tables.py`. It is not a generated golden answer. The corpus aggregate must agree with the fresh recount. The remaining aggregate entries supply the containment/denial curve, propagation summary, labelling-window measurements, and overhead summary. Re-rendering them establishes formatter parity, not fresh measurement reproduction.

The 2,371-byte `data_analysis/expected/tables.md` file is a **comparator**. The producer does not receive it. The replay generates a table first and then compares every byte, including the historical regeneration text. Fractions for containment, denied benign work, and refused data retain the denominators from the frozen aggregates; timing and overhead are rendered recorded summaries.

## Provenance and omitted evidence

The formatter, checker, per-case flags, aggregates, checksum declaration, and table comparator are unchanged from the safe recorded-data reader. [NOTICE.md](NOTICE.md) describes the retained source notices. This export does not contain the original raw records, full claims builder, manuscript, host/kernel harness, model runs, or original executable experiment fixtures. Their necessity for the full original experiments is unassessed here; no claim of full reproducibility or anonymous access follows from this analysis.

Public release and data-use/release review are still pending. The inputs are prepared for review, not represented as approved public data.
