"""Check a SystemID margin batch: how far each fault level moves the margins from the baseline.

Usage: python -m autonomy_eval.sysid_check runs/sysid

Each subfolder of the batch root is one group: `base` is the unmodified Copter, every other folder is a fault level.
A log whose margins cannot be read is margin_unmeasurable, the same rule as cli._margin_flight: it fails the check
rather than passing silently. Used by .github/workflows/sitl-sysid-margins.yml.
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from .compare import MIN_EFFECT
from .margins import sysid_margins

BASELINE = "base"
MIN_BASELINE = 3          # same as compare.MIN_BASELINE's spirit: fewer baseline flights cannot set a floor


def measure(path: str) -> dict:
    """Margins of one log. An error or missing margin makes the flight margin_unmeasurable = 1."""
    try:
        m = dict(sysid_margins(path))
        error = None
    except Exception as e:      # reported, not raised: one bad log must not hide the rest of the batch
        m, error = {}, f"{type(e).__name__}: {e}"
    m["margin_unmeasurable"] = 0.0 if ("margin_pm_deg" in m and "margin_gm_db" in m) else 1.0
    if error:
        m["error"] = error
    return m


def duplicate_names(names: list[str]) -> list[str]:
    """Names that appear more than once, sorted. Two logs with one name would overwrite each other on disk."""
    seen: set[str] = set()
    dupes: set[str] = set()
    for n in names:
        (dupes if n in seen else seen).add(n)
    return sorted(dupes)


def load(root: str | Path) -> dict[str, list[dict]]:
    """Group name -> one metrics dict per .bin file (any letter case), for every subfolder of root."""
    root = Path(root)
    groups: dict[str, list[dict]] = {}
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        # glob's "*.BIN" is case-sensitive on Linux, so lowercase logs were skipped on the CI runner.
        logs = sorted(str(p) for p in folder.rglob("*") if p.is_file() and p.suffix.lower() == ".bin")
        groups[folder.name] = [measure(p) for p in logs]
    return groups


def summarize(groups: dict[str, list[dict]]) -> tuple[dict, list[str]]:
    """Return (report, problems). The check passes when problems is empty.

    For each fault level: the median drop of each margin from the baseline median, and the separation: the smallest
    baseline value minus the largest fault value (positive means every fault flight sits on one side of every
    baseline flight). A margin counts as moved when its drop, or its separation, reaches the compare.py floor.
    """
    problems: list[str] = []
    base_rows = groups.get(BASELINE, [])
    base = [m for m in base_rows if m.get("margin_unmeasurable") == 0.0]
    if len(base) < MIN_BASELINE:
        problems.append(f"{BASELINE}: {len(base)} of {len(base_rows)} logs measured; need {MIN_BASELINE}")
    if len(base) < len(base_rows):
        problems.append(f"{BASELINE}: {len(base_rows) - len(base)} log(s) unmeasurable")
    base_pm = [m["margin_pm_deg"] for m in base]
    base_gm = [m["margin_gm_db"] for m in base]
    report = {"baseline": {"n": len(base), "pm_deg": _median(base_pm), "gm_db": _median(base_gm)}, "levels": {}}

    for name, rows in groups.items():
        if name == BASELINE:
            continue
        good = [m for m in rows if m.get("margin_unmeasurable") == 0.0]
        bad = [m for m in rows if m.get("margin_unmeasurable") != 0.0]
        entry: dict = {"n": len(good), "unmeasurable": len(bad)}
        if not rows:
            problems.append(f"{name}: no logs")
        if bad:
            problems.append(f"{name}: {len(bad)} log(s) unmeasurable")
        if good and base:
            pm = [m["margin_pm_deg"] for m in good]
            gm = [m["margin_gm_db"] for m in good]
            entry.update(
                pm_deg=_median(pm), gm_db=_median(gm),
                pm_drop_deg=round(report["baseline"]["pm_deg"] - _median(pm), 2),
                gm_drop_db=round(report["baseline"]["gm_db"] - _median(gm), 2),
                pm_separation_deg=round(min(base_pm) - max(pm), 2),
                gm_separation_db=round(min(base_gm) - max(gm), 2),
            )
            entry["pm_moved"] = (entry["pm_drop_deg"] >= MIN_EFFECT["margin_pm_deg"]
                                 or entry["pm_separation_deg"] >= MIN_EFFECT["margin_pm_deg"])
            entry["gm_moved"] = (entry["gm_drop_db"] >= MIN_EFFECT["margin_gm_db"]
                                 or entry["gm_separation_db"] >= MIN_EFFECT["margin_gm_db"])
        report["levels"][name] = entry
    return report, problems


def _median(xs: list[float]) -> float | None:
    return round(statistics.median(xs), 2) if xs else None


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -m autonomy_eval.sysid_check <batch root>", file=sys.stderr)
        return 2
    root = Path(argv[0])
    groups = load(root)
    report, problems = summarize(groups)
    (root / "margins.json").write_text(json.dumps({"report": report, "problems": problems, "logs": groups}, indent=2))
    b = report["baseline"]
    print(f"baseline: n={b['n']} pm={b['pm_deg']} deg gm={b['gm_db']} dB (floors: "
          f"{MIN_EFFECT['margin_pm_deg']} deg, {MIN_EFFECT['margin_gm_db']} dB)")
    for name, e in report["levels"].items():
        if "pm_deg" not in e:
            print(f"{name}: n={e['n']} unmeasurable={e['unmeasurable']} (no comparison)")
            continue
        print(f"{name}: n={e['n']} pm={e['pm_deg']} deg (drop {e['pm_drop_deg']}, separation "
              f"{e['pm_separation_deg']}) moved={e['pm_moved']} | gm={e['gm_db']} dB (drop {e['gm_drop_db']}, "
              f"separation {e['gm_separation_db']}) moved={e['gm_moved']}")
    for p in problems:
        print(f"PROBLEM: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
