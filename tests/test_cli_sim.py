"""--sim must reach the comparison in check, scan and triage. check once dropped it silently."""
import pytest

from autonomy_eval import cli
from autonomy_eval.metrics import FlightSummary


class Stop(Exception):
    """Raised by the fake comparison so the test can read the sim flag without running a real comparison."""


def _flight(name):
    return FlightSummary(source=name, vehicle="ArduCopter", mav_type=2, firmware=name,
                         metrics={"armed_time_s": 244.0}, events={})


@pytest.fixture
def seen(monkeypatch):
    """Patch log loading and the comparison; the dict records the sim= value the command passed."""
    record = {}
    monkeypatch.setattr(cli, "_load_all", lambda paths: [_flight(p) for p in paths])

    def fake(*args, **kwargs):
        record["sim"] = kwargs.get("sim")
        raise Stop
    monkeypatch.setattr(cli, "compare", fake)
    monkeypatch.setattr(cli, "scan", fake)
    return record


def test_check_passes_sim_true(seen):
    cli.main(["check", "c.bin", "--baseline", "b1.bin", "b2.bin", "b3.bin", "--sim"])
    assert seen["sim"] is True


def test_check_defaults_to_sim_false(seen):
    cli.main(["check", "c.bin", "--baseline", "b1.bin", "b2.bin", "b3.bin"])
    assert seen["sim"] is False


def test_scan_passes_sim_true(seen):
    cli.main(["scan", "r1.bin", "r2.bin", "r3.bin", "r4.bin", "--sim"])
    assert seen["sim"] is True


def test_triage_passes_sim_true(seen):
    cli.main(["triage", "c.bin", "--baseline", "b1.bin", "b2.bin", "b3.bin", "--sim"])
    assert seen["sim"] is True
