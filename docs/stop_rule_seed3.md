# Stop rule for the seed-3 false-alarm batch

## Pre-registered target (written before dispatch)

- Batch: `sitl-g4-repeat.yml`, branch `known-gaps-sim`, seed 3, `--vary` on, 99 runs.
- Composition: 6 baseline (run01–run06) and 93 held-out (run07–run99).
- Analysis: `scripts/false_alarm_bench.py`, both `sim=False` and `sim=True`, bound reported for each.
- Success criterion: 95% one-sided Clopper–Pearson upper bound below 5% on the 93 held-out flights.
  - 0 flags: bound 0.0317 (passes).
  - 1 flag: bound 0.04999 (passes, barely).
  - 2 flags: bound 0.0662 (fails).
  - So this batch alone passes only with 0 or 1 flag.
- Rules:
  - No flights added or removed after the run finishes.
  - Report every flagged flight with its metric, value and baseline range.
  - Report this batch alone. Do not pool with seed 2 (70 held-out, 1 flag) or seed 1 (54 held-out).

## What the original target did not say

The pre-registered target did not say which mode the criterion applies to, `sim=False` or `sim=True`.

**Decision, made after seed 3 had run:** the criterion applies to both modes, and each is reported separately.
- `sim=False` (the default) is the gate. Its bound must be below 5% for the default to be claimed under 5%.
- `sim=True` (`--sim`) is reported with its own bound. It is claimed under 5% only if its bound also passes.

This choice was made after the result was known. Treat it as a post-hoc reading, not as part of the original pre-registration.

## Result on seed 3 (re-run with the current scoring)

| Mode | Held-out | Flagged | 95% upper bound | Under 5%? |
|---|---|---|---|---|
| `sim=False` | 93 | 1 | 0.0499940 | yes, barely |
| `sim=True` | 93 | 2 | 0.0661500 | no |

The scoring changed after the run: the bench now flags only the CI gate's failures (see `scripts/false_alarm_bench.py`). The counts on all three batches are unchanged after the change:

| Batch | Mode | Held-out | Flagged | Bound |
|---|---|---|---|---|
| seed 1 | `sim=False` | 54 | 0 | 0.0540 |
| seed 1 | `sim=True` | 54 | 1 | 0.0849 |
| seed 2 | `sim=False` | 70 | 1 | 0.0660 |
| seed 2 | `sim=True` | 70 | 1 | 0.0660 |
| seed 3 | `sim=False` | 93 | 1 | 0.0499940 |
| seed 3 | `sim=True` | 93 | 2 | 0.0661500 |

The seed-3 default pass rests on a single flag. It is fragile: one more flag would fail it.

## Limits

- These bounds hold for one fixed 6-flight baseline. Averaged over random 6-flight baselines, the `--sim` rate on this batch was higher (an Opus review estimate, not re-run here; unverified).
- The default's bound of 0.0499940 is just under 5%, so a single flag decides the pass.
