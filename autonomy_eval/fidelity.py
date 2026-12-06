"""Does a simulated flight behave like the real vehicle it models?

Compares one sim flight with real flights of the same vehicle and mission. It reports every metric
outside the real spread, in either direction (a sim that is too smooth is as wrong as one that is too
rough), and every parameter the real flights agreed on that the sim did not fly with. That parameter
list is where a sim/real split usually traces to: an acceptance radius or a gain the sim does not share.

A report, not a gate: it exits 0 whatever it finds.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

from . import paramdiff
from .compare import Comparison, Finding, compare
from .metrics import FlightSummary

PARAM_LINES = 12

# Log text that differs between runs for reasons unrelated to how the vehicle flies: where the logger
# writes its file, tone-alarm and MAVLink status lines, and the startup script.
NOISE_TEXT = ("[logger]", "[tone_alarm]", "[mavlink]", "[px4] Startup")
# Parameters that describe the test rig (battery and simulator settings), not how the vehicle flies.
NOISE_PARAMS = ("BAT1_", "BAT2_", "BAT_", "BATT_", "SIM_", "CAL_")  # BATT_: ArduPilot battery; CAL_: per-unit sensor calibration and IDs


@dataclass
class Fidelity:
    comparison: Comparison
    params: list[paramdiff.ParamChange] = field(default_factory=list)
    params_read: bool = True      # False when either side has no parameters (telemetry logs)
    params_left_out: int = 0      # test-rig and simulator settings not shown

    @property
    def divergent(self) -> list[Finding]:
        return self.comparison.findings


def _is_noise(text: str) -> bool:
    return any(n in text for n in NOISE_TEXT)


def _quiet(s: FlightSummary) -> FlightSummary:
    """The same flight with run-to-run log text removed."""
    return dataclasses.replace(
        s,
        events={k: v for k, v in s.events.items() if not _is_noise(k)},
        preflight=[t for t in s.preflight if not _is_noise(t)],
        severity={k: v for k, v in s.severity.items() if not _is_noise(k)},
    )


def check(sim: FlightSummary, real: list[FlightSummary]) -> Fidelity:
    """Raises Incomparable (from compare) for a different vehicle or too few real flights."""
    result = compare(_quiet(sim), [_quiet(r) for r in real])
    # The metric furthest from the real spread, in either direction, names the related parameters first.
    # (findings are sorted worse-first, so findings[0] is not necessarily the furthest one.)
    metric = max(result.findings, key=lambda f: abs(f.z)).metric if result.findings else None
    all_params = paramdiff.diff_baseline(sim, real, metric)
    # Only parameters the real flights agreed on (before is set). A parameter only the sim has is not
    # something the real flights can show a difference in; that is how the rig and sim settings appear.
    params = [p for p in all_params if p.before is not None and not p.name.startswith(NOISE_PARAMS)]
    return Fidelity(result, params,
                    params_read=bool(sim.params) and any(r.params for r in real),
                    params_left_out=sum(p.name.startswith(NOISE_PARAMS) for p in all_params))


def _value(v: float | None) -> str:
    return "absent" if v is None else f"{v:g}"


def render(f: Fidelity) -> str:
    c = f.comparison
    out = [f"SIM {c.candidate.label} vs {len(c.baseline)} REAL flight(s)"]
    out += [f"  note: {w}" for w in c.warnings]
    if f.divergent:
        out.append(f"\nMETRICS OUTSIDE THE REAL SPREAD ({len(f.divergent)}):")
        for x in f.divergent:
            direction = "higher" if x.value > x.median else "lower"
            out.append(f"  {x.metric}: sim {x.value:g}, real median {x.median:g} (sim {direction}, z {x.z:+g})")
    else:
        out.append("\nno metric outside the real spread")
    if c.new_messages:
        out.append("\nMESSAGES ONLY THE SIM LOGGED:")
        out += [f"  {m.text}" for m in c.new_messages]
    if c.missing_messages:
        out.append("\nMESSAGES ONLY THE REAL FLIGHTS LOGGED:")
        out += [f"  {m}" for m in c.missing_messages]
    left_out = (f"; {f.params_left_out} battery, SIM_ and CAL_ settings left out"
                if f.params_left_out else "")
    if not f.params_read:
        out.append("\nparameters: not compared (needs .bin or .ulg logs for the sim and the real flights)")
    elif not f.params:
        out.append(f"\nparameters: none that every real flight agreed on differs in the sim{left_out}")
    else:
        related = sum(p.related for p in f.params)
        out.append(f"\nPARAMETERS THE SIM DOES NOT SHARE WITH THE REAL FLIGHTS "
                   f"({len(f.params)}, {related} related to a divergent metric{left_out}):")
        for p in f.params[:PARAM_LINES]:
            mark = "   <- related" if p.related else ""
            out.append(f"  {p.name}: real {_value(p.before)}, sim {_value(p.after)}{mark}")
        if len(f.params) > PARAM_LINES:
            out.append(f"  ... and {len(f.params) - PARAM_LINES} more")
    return "\n".join(out)
