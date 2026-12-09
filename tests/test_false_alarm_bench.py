import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import false_alarm_bench as fab
from autonomy_eval.metrics import FlightSummary

JITTER = [0.0, 0.3, -0.4, 0.1, -0.2, 0.2, 0.0, 0.4, -0.1]


def fs(name, armed=244.0, **extra):
    return FlightSummary(source=f"{name}.BIN", vehicle="ArduCopter", firmware=name, mav_type=2,
                         metrics={"armed_time_s": armed, "vibe_p95": 0.45} | extra,
                         events={"x": 1})


def baseline():
    return [fs(f"b{i}", armed=244.0 + JITTER[i]) for i in range(6)]


def test_counts_per_flight_and_metric():
    cands = [("ok.BIN", fs("ok")),
             ("bad1.BIN", fs("bad1", armed=300.0)),
             ("bad2.BIN", fs("bad2", armed=310.0, vibe_p95=5.0))]
    r = fab.evaluate(baseline(), cands, sim=False)
    assert r["held_out"] == 3 and r["flagged"] == 2
    assert r["findings_per_metric"]["armed_time_s"] == 2
    assert r["findings_per_metric"]["vibe_p95"] == 1
    assert [f["findings"] == [] for f in r["flights"]] == [True, False, False]


def test_flight_with_two_findings_counts_once():
    r = fab.evaluate(baseline(), [("b.BIN", fs("b", armed=310.0, vibe_p95=5.0))], sim=False)
    assert r["flagged"] == 1
    assert sum(r["findings_per_metric"].values()) == 2


def test_bound_zero_flagged_closed_form():
    assert fab.upper_bound(0, 20) == pytest.approx(1 - 0.05 ** (1 / 20))
    assert fab.upper_bound(0, 20) == pytest.approx(0.1391, abs=1e-3)
    assert fab.upper_bound(0, 1) == pytest.approx(0.95)


def test_bound_nonzero_and_edges():
    # exact one-sided bound for 1 of 20 is about 0.2161
    assert fab.upper_bound(1, 20) == pytest.approx(0.2161, abs=2e-3)
    assert fab.upper_bound(1, 20) > fab.upper_bound(0, 20)
    assert fab.upper_bound(5, 5) == 1.0
    assert fab.upper_bound(0, 0) is None
    with pytest.raises(ValueError):
        fab.upper_bound(6, 5)


def test_bad_file_is_skipped_and_listed(tmp_path, monkeypatch):
    for i in range(9):
        (tmp_path / f"run{i:02d}.BIN").write_bytes(b"x")
    def fake(path):
        if Path(path).name == "run07.BIN":
            raise ValueError("corrupt log")
        i = int(Path(path).stem[3:])
        return fs(f"r{i}", armed=244.0 + JITTER[i])
    monkeypatch.setattr(fab, "summarize", fake)
    r = fab.run(tmp_path)
    assert r["skipped"] == [{"file": "run07.BIN", "error": "ValueError: corrupt log"}]
    assert len(r["baseline"]) == 6
    assert r["modes"]["sim=False"]["held_out"] == 2     # run06, run08
    assert "SKIPPED run07.BIN: ValueError: corrupt log" in fab.summary_text(r)


def test_mixed_vehicle_baseline_is_recorded_not_raised():
    # compare() raises Incomparable when the baseline mixes vehicle types. The bench must record it and keep going.
    mixed = [fs("b0")] + [fs(f"b{i}", armed=244.0 + JITTER[i]) for i in range(1, 6)]
    mixed[0] = FlightSummary(source="b0.BIN", vehicle="ArduRover", mav_type=10, firmware="b0",
                             metrics={"armed_time_s": 244.0}, events={"x": 1})
    r = fab.evaluate(mixed, [("c.BIN", fs("c"))], sim=False)
    assert r["held_out"] == 0 and r["flagged"] == 0
    assert r["incomparable"] and r["incomparable"][0]["file"] == "c.BIN"
    assert "mixes vehicles" in r["incomparable"][0]["error"]


def test_main_writes_json_when_baseline_mixes_vehicles(tmp_path, monkeypatch, capsys):
    for i in range(8):
        (tmp_path / f"run{i:02d}.BIN").write_bytes(b"x")
    def fake(p):
        i = int(Path(p).stem[3:])
        veh = "ArduRover" if i == 0 else "ArduCopter"
        return FlightSummary(source=f"run{i:02d}.BIN", vehicle=veh, mav_type=2, firmware=f"r{i}",
                             metrics={"armed_time_s": 244.0 + JITTER[i]}, events={"x": 1})
    monkeypatch.setattr(fab, "summarize", fake)
    out = tmp_path / "o.json"
    assert fab.main([str(tmp_path), "--out", str(out)]) == 0
    assert out.exists()
    assert "INCOMPARABLE" in capsys.readouterr().out


def test_main_writes_json(tmp_path, monkeypatch, capsys):
    for i in range(8):
        (tmp_path / f"run{i:02d}.BIN").write_bytes(b"x")
    monkeypatch.setattr(fab, "summarize", lambda p: fs("r", armed=244.0 + JITTER[int(Path(p).stem[3:])]))
    out = tmp_path / "o.json"
    assert fab.main([str(tmp_path), "--out", str(out)]) == 0
    assert out.exists() and "held-out=2" in capsys.readouterr().out
