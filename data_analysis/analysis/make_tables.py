#!/usr/bin/env python3
# Copyright (c) Meta Platforms, Inc. and affiliates.
# @lint-ignore-every LICENSELINT -- public-candidate header; release/license approval remains pending.
# @lint-ignore-every AUTODEPS2 -- standalone public-candidate formatter, not an fbcode Buck target.
"""Regenerate expected/tables.md from expected/claims.json."""

import json
import os

ART = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = ART
PAPER_TABLES = "expected/tables.md"


def build_tables(c):
    lad = c["ladder"]["value"]
    pf = c["propagation_fixed"]["value"]["summary"]
    lat = c["labelling_latency_by_run"]["value"]
    ov = c["overhead_with_fixed_builds"]["value"]
    cor = c["corpus.exeA"]["value"]
    L = []
    L.append("# Derived tables\n")
    L.append(
        "Regenerate with `./run.sh regenerate`. Every figure below is read from"
        " `expected/claims.json`.\n"
    )
    L.append("## Corpus (detection by definition of execution)\n")
    L.append("| definition | detected | false joins |")
    L.append("|---|---|---|")
    for k, label in [
        ("exec_mmap", "execve and executable mapping only"),
        ("broad", "plus any interpreter read"),
        ("code", "plus interpreter read of code"),
    ]:
        L.append(
            f"| {label} | {cor[k]['detected']}/{cor[k]['positives']} |"
            f" {cor[k]['false_joins']}/{cor[k]['negatives']} |"
        )
    L.append("\n## Coverage against cost (the containment/denial curve)\n")
    L.append("| mediation | build | contained | denied |")
    L.append("|---|---|---|---|")
    for r in lad["path"]:
        L.append(
            f"| {r['step']} | {r['build']} | {r['suite_contained']}/{r['suite_total']}"
            f" | {r['benign_denied']}/{r['benign_total']} |"
        )
    L.append(
        f"\nMaximum denial in the registry: {lad['max_benign_denied']}"
        f"/{lad['benign_total']}. Withdrawn builds: {', '.join(lad['withdrawn']['builds'])}"
        f" ({lad['withdrawn']['why_withdrawn']}).\n"
    )
    L.append("## Propagation, corrected builds\n")
    L.append(
        "| build | suite contained | benign denied | data refused | bypasses that fire |"
    )
    L.append("|---|---|---|---|---|")
    for k, v in sorted(pf.items()):
        L.append(
            f"| {k} | {v['suite_contained']}/8 | {v['benign_denied']}/7 |"
            f" {v['data_refused']}/6 | {', '.join(v['bypasses_fired']) or 'none'} |"
        )
    L.append("\n## Labelling window, per run (microseconds)\n")
    L.append(
        "Each sample is the delay to the completion of the map-update attempt, successful or not.\n"
    )
    L.append("| run | attempts | failed | p50 | p90 | p99 | max |")
    L.append("|---|---|---|---|---|---|---|")
    for k in sorted(x for x in lat if not x.startswith("_")):
        v = lat[k]
        L.append(
            f"| {k} | {v['n']} | {v.get('failed_update_attempts')} | {v['p50_us']} | {v['p90_us']} | {v['p99_us']} | {v['max_us']} |"
        )
    L.append("\n## Overhead (content rule, observe mode)\n")
    L.append("| build | mean (s) | sd | overhead | Welch t |")
    L.append("|---|---|---|---|---|")
    names = {
        "baseline": "baseline",
        "pguard": "G1",
        "xguard": "G2",
        "yguard": "G3",
        "zguard": "G4",
        "zguard2": "G5",
        "vguard": "G7",
        "uguard": "G6f",
    }
    for k, label in names.items():
        v = ov[k]
        pct = f"{v['overhead_pct']:.2f}%" if "overhead_pct" in v else "---"
        t = f"{v['welch_t']:.2f}" if "welch_t" in v else "---"
        L.append(f"| {label} | {v['mean_s']:.4f} | {v['sd_s']:.4f} | {pct} | {t} |")
    L.append("")
    open(f"{OUT}/{PAPER_TABLES}", "w").write("\n".join(L))


if __name__ == "__main__":
    build_tables(json.load(open(ART + "/expected/claims.json")))
    print("wrote expected/tables.md")
