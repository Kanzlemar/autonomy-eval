"""False-alarm rate of the detector on flights that should look normal.

Input: a directory of runNN .BIN files (e.g. runs/g4). Sorted by name, the first 6 are a frozen
baseline; the rest are held-out candidates. Each candidate is compared to the baseline with
sim=False and sim=True. A flight is a false alarm if the comparison has any finding.

  python scripts/false_alarm_bench.py runs/g4 --out false_alarms.json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from autonomy_eval.compare import Incomparable, compare
from autonomy_eval.metrics import summarize

BASELINE_N = 6
ALPHA = 0.05


def upper_bound(flagged: int, n: int, alpha: float = ALPHA) -> float | None:
    """One-sided (1-alpha) upper bound on the false-alarm rate.

    flagged == 0 gives the closed form 1 - alpha**(1/n). For flagged > 0 it is the exact
    (Clopper-Pearson) bound: the p at which P(X <= flagged) = alpha under Binomial(n, p).
    """
    if n <= 0:
        return None
    if flagged < 0 or flagged > n:
        raise ValueError("flagged must be between 0 and n")
    if flagged == 0:
        return 1 - alpha ** (1 / n)
    if flagged == n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(100):
        p = (lo + hi) / 2
        cdf = sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(flagged + 1))
        lo, hi = (p, hi) if cdf > alpha else (lo, p)
    return (lo + hi) / 2


def evaluate(baseline, candidates, sim: bool) -> dict:
    """candidates: list of (name, FlightSummary). Returns counts for one mode."""
    flights, per_metric, flagged, incomparable = [], Counter(), 0, []
    for name, cand in candidates:
        try:
            metrics = [f.metric for f in compare(cand, baseline, sim=sim).findings]
        except Incomparable as e:
            # e.g. the baseline mixes vehicle types. Record it and keep the rest of the run.
            incomparable.append({"file": name, "error": str(e)})
            continue
        if metrics:
            flagged += 1
        per_metric.update(metrics)
        flights.append({"file": name, "findings": metrics})
    n = len(flights)
    return {"sim": sim, "held_out": n, "flagged": flagged, "upper_bound_95": upper_bound(flagged, n),
            "findings_per_metric": dict(sorted(per_metric.items())), "flights": flights,
            "incomparable": incomparable}


def _natural_key(p: Path) -> list:
    """run2 sorts before run10: digit runs compare as numbers, not as text."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def run(directory: Path) -> dict:
    files = sorted((p for p in directory.iterdir() if p.is_file() and p.suffix.lower() == ".bin"),
                   key=_natural_key)
    summaries, skipped = [], []
    for p in files:
        try:
            summaries.append((p.name, summarize(p)))
        except Exception as e:
            skipped.append({"file": p.name, "error": f"{type(e).__name__}: {e}"})
    baseline = [s for _, s in summaries[:BASELINE_N]]
    candidates = summaries[BASELINE_N:]
    result = {"directory": str(directory), "baseline": [n for n, _ in summaries[:BASELINE_N]],
              "skipped": skipped, "modes": {}}
    if len(baseline) < BASELINE_N:
        result["error"] = f"only {len(baseline)} usable baseline files, need {BASELINE_N}"
        return result
    for label, sim in (("sim=False", False), ("sim=True", True)):
        result["modes"][label] = evaluate(baseline, candidates, sim)
    return result


def summary_text(result: dict) -> str:
    lines = []
    if "error" in result:
        lines.append(f"ERROR: {result['error']}")
    for label, m in result["modes"].items():
        b = m["upper_bound_95"]
        bound = "n/a" if b is None else f"{b:.3f}"
        lines.append(f"{label}: held-out={m['held_out']} flagged={m['flagged']} "
                     f"95% one-sided upper bound on false-alarm rate={bound}")
        if m["findings_per_metric"]:
            lines.append("  findings per metric: " + ", ".join(f"{k}={v}" for k, v in m["findings_per_metric"].items()))
        for s in m.get("incomparable", []):
            lines.append(f"INCOMPARABLE {s['file']} ({label}): {s['error']}")
    if result.get("skipped"):
        lines.append(f"NOTE: {len(result['skipped'])} file(s) could not be read and are not counted in held-out")
    for s in result["skipped"]:
        lines.append(f"SKIPPED {s['file']}: {s['error']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("directory", type=Path)
    ap.add_argument("--out", type=Path, default=Path("false_alarms.json"))
    args = ap.parse_args(argv)
    result = run(args.directory)
    args.out.write_text(json.dumps(result, indent=1))
    print(summary_text(result))
    print(f"wrote {args.out}")
    return 1 if "error" in result else 0


if __name__ == "__main__":
    sys.exit(main())
