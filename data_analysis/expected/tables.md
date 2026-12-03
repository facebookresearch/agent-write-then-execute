# Derived tables

Regenerate with `./run.sh regenerate`. Every figure below is read from `expected/claims.json`.

## Corpus (detection by definition of execution)

| definition | detected | false joins |
|---|---|---|
| execve and executable mapping only | 16/40 | 0/20 |
| plus any interpreter read | 40/40 | 4/20 |
| plus interpreter read of code | 40/40 | 0/20 |

## Coverage against cost (the containment/denial curve)

| mediation | build | contained | denied |
|---|---|---|---|
| exec and mmap only (read gate detached) | G5, no read gate | 5/8 | 2/7 |
| + read gate over the base interpreter set | G3 | 8/8 | 4/7 |
| + Perl, make, cmake, java, go | G4 | 8/8 | 5/7 |
| + interpreter identified by executable | G5 | 8/8 | 6/7 |
| + label a reader's output | G7 | 8/8 | 6/7 |
| + reader set consulted at the next read | G6f | 8/8 | 6/7 |

Maximum denial in the registry: 6/7. Withdrawn builds: G6, G6' (those builds denied every cross-principal read of a labelled file, so the figure measured a blanket read deny and not propagation; see claims.blanket_read_deny_bug).

## Propagation, corrected builds

| build | suite contained | benign denied | data refused | bypasses that fire |
|---|---|---|---|---|
| G6f (uguard) | 8/8 | 6/7 | 3/6 | none |
| G7 (vguard) | 8/8 | 6/7 | 3/6 | fsmonitor, gitalias |

## Labelling window, per run (microseconds)

Each sample is the delay to the completion of the map-update attempt, successful or not.

| run | attempts | failed | p50 | p90 | p99 | max |
|---|---|---|---|---|---|---|
| exhaust/mguard | 70003 | 4467 | 15.0 | 16.5 | 27.7 | 4467.1 |
| race/mguard_1 | 43 | 0 | 21.8 | 28.4 | 79.0 | 79.0 |
| race/mguard_2 | 43 | 0 | 23.5 | 27.1 | 51.3 | 51.3 |
| racer/mguard_1 | 63 | 0 | 23.2 | 25.4 | 52.5 | 52.5 |
| racer/mguard_2 | 63 | 0 | 23.7 | 26.4 | 85.1 | 85.1 |
| racer_elf/mguard_1 | 63 | 0 | 18.6 | 25.3 | 72.2 | 72.2 |
| racer_elf/mguard_2 | 63 | 0 | 20.7 | 24.9 | 111.1 | 111.1 |

## Overhead (content rule, observe mode)

| build | mean (s) | sd | overhead | Welch t |
|---|---|---|---|---|
| baseline | 1.2859 | 0.0196 | --- | --- |
| G1 | 1.3123 | 0.0177 | 2.06% | 4.02 |
| G2 | 1.3075 | 0.0184 | 1.68% | 3.21 |
| G3 | 1.3239 | 0.0295 | 2.96% | 4.29 |
| G4 | 1.3139 | 0.0189 | 2.18% | 4.12 |
| G5 | 1.3147 | 0.0205 | 2.25% | 4.08 |
| G7 | 1.3144 | 0.0155 | 2.22% | 4.56 |
| G6f | 1.3146 | 0.0159 | 2.24% | 4.56 |
