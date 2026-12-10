# False-alarm bench: redesign pre-registration (draft, not dispatched)

Status: draft. No new batches have been dispatched for this design. Dispatch needs an explicit go.

## Question

How often does the CI gate (`Comparison.failed`, the same rule as `cli.py`) flag a healthy SITL flight, in the default mode (`sim=False`) and in `--sim` mode?

## Estimator

- Per batch: draw 200 random 6-flight baselines from the batch with a fixed seed (written in the run's JSON). Hold out the rest of the batch. Record the flag rate for each draw.
- Report the mean and the 90th percentile of the 200 rates.
- The held-out sets overlap between draws, so the rates are an estimate, not a bound. The frozen first-6 baseline and its Clopper–Pearson bound are reported alongside, as before.

## Target (each mode, reported separately)

- Pass: mean below 5% **and** 90th percentile below 10%.
- `--sim` is claimed as meeting the target only if it passes on its own. The default is the gate for the claim "under 5%".

## Confirmatory batches

- Fresh seeds 4 and 5, 99 runs each, `--vary`, dispatched after this document is committed.
- Batch size and composition are fixed in advance (6 baseline plus 93 held out). No flight is added or removed after a run finishes. No adaptive dispatch.

## Results already in hand (seeds 1–3, computed after the target was proposed)

These seeds informed the target, so they cannot confirm it. They are reported for the record.

| Batch | Default: mean / p90 | `--sim`: mean / p90 |
|---|---|---|
| seed 1 (54 held out) | 0.4% / 1.9% | 3.1% / 5.6% |
| seed 2 (70 held out) | 2.7% / 7.1% | 5.3% / 14.3% |
| seed 3 (93 held out) | 1.5% / 5.4% | 5.0% / 10.8% |

- Default meets the target on all three seeds.
- `--sim` misses the 10% 90th-percentile limit on seeds 2 and 3.
- Earlier Opus numbers for the same batches (seed 2 default 2.1%, `--sim` 3.8%; seed 3 default 1.75%, `--sim` 7.9%) use a different random draw. They are not reproduced here.

## Known limits

- The `--sim` flags on the seed-3 batch come from wind outside the baseline's range: `armed_time_s` tracks wind (r = 0.99 across the batch). A wind-normalized metric is not part of this design.
- The estimator uses the same batch for baseline and held-out flights. Cluster bootstrap over flights is not implemented.
