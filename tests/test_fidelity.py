import pytest

from autonomy_eval import fidelity
from autonomy_eval.compare import Incomparable
from autonomy_eval.metrics import FlightSummary

RAD = {"NAV_ACC_RAD": 10.0}


def run(label, params=None, **metrics):
    base = {"armed_time_s": 244.0, "xtrack_mean_m": 1.2, "vibe_p95": 0.45}
    return FlightSummary(source=f"{label}.bin", vehicle="ArduCopter", firmware=label, mav_type=2,
                         metrics=base | metrics, params=params or {})


def real(n=5, params=None):
    jitter = [0.0, 0.3, -0.4, 0.1, -0.2, 0.2]
    return [run(f"real{i}", params=params, armed_time_s=244.0 + jitter[i]) for i in range(n)]


def test_sim_like_the_real_flights_is_clean():
    f = fidelity.check(run("sim", params=RAD), real(params=RAD))
    assert f.divergent == [] and f.params == []


def test_too_smooth_is_divergent_too():
    f = fidelity.check(run("sim", params=RAD, xtrack_mean_m=0.4), real(params=RAD))
    assert [x.metric for x in f.divergent] == ["xtrack_mean_m"]
    assert f.divergent[0].value < f.divergent[0].median


def test_parameter_the_real_flights_share_but_the_sim_does_not():
    f = fidelity.check(run("sim", params={"NAV_ACC_RAD": 2.0}, xtrack_mean_m=0.4), real(params=RAD))
    [p] = f.params
    assert (p.name, p.before, p.after, p.related) == ("NAV_ACC_RAD", 10.0, 2.0, True)


def test_parameter_the_real_flights_disagree_on_is_left_out():
    rs = [run(f"r{i}", params={"GAIN": float(i)}) for i in range(5)]
    assert fidelity.check(run("sim", params={"GAIN": 99.0}), rs).params == []


def test_telemetry_logs_without_parameters_say_so():
    f = fidelity.check(run("sim"), real())
    assert not f.params_read
    assert "not compared" in fidelity.render(f)


def test_too_few_real_flights_is_refused():
    with pytest.raises(Incomparable):
        fidelity.check(run("sim"), real(n=2))


def test_render_names_metric_and_parameter():
    text = fidelity.render(fidelity.check(run("sim", params={"NAV_ACC_RAD": 2.0}, xtrack_mean_m=0.4), real(params=RAD)))
    assert "xtrack_mean_m: sim 0.4, real median 1.2 (sim lower" in text
    assert "NAV_ACC_RAD: real 10, sim 2" in text


def test_logger_text_is_not_a_divergence():
    sim = run("sim")
    sim.events = {"[logger] Opened full log file: ./log/NNN/N_N_N.ulg": 1}
    rs = real()
    for r in rs:
        r.events = {"[logger] Opened full log file: /fs/microsd/log/NNN/N_N_N.ulg": 1}
    f = fidelity.check(sim, rs)
    assert f.divergent == []
    assert f.comparison.new_messages == []


def test_parameter_only_the_sim_has_is_not_reported():
    f = fidelity.check(run("sim", params=RAD | {"SYS_ONLY_IN_SIM": 7.0}), real(params=RAD))
    assert f.params == []


def test_related_parameters_follow_the_metric_furthest_from_the_real_spread():
    # xtrack sits far below the real spread (large |z|, verdict "better"); pos_err sits a little above it
    # (small |z|, verdict "worse"). Findings are sorted worse-first, so pos_err is findings[0]; the
    # tag must still follow xtrack, the furthest one. NAVL1_ is xtrack-family only, EK3_ is pos_err-family only.
    rs = [run(f"r{i}", params={"NAVL1_PERIOD": 25.0, "EK3_ALT_M_NSE": 0.5},
              xtrack_mean_m=1.0 + 0.01 * i, pos_err_mean_m=1.0 + 0.01 * i) for i in range(5)]
    sim = run("sim", params={"NAVL1_PERIOD": 20.0, "EK3_ALT_M_NSE": 0.9},
              xtrack_mean_m=0.2, pos_err_mean_m=1.5)
    f = fidelity.check(sim, rs)
    assert {p.name: p.related for p in f.params} == {"NAVL1_PERIOD": True, "EK3_ALT_M_NSE": False}


def test_ardupilot_battery_settings_are_left_out_too():
    f = fidelity.check(run("sim", params={"BATT_CAPACITY": 3300.0, "NAV_ACC_RAD": 2.0}),
                       real(params={"BATT_CAPACITY": 5000.0, "NAV_ACC_RAD": 10.0}))
    assert [p.name for p in f.params] == ["NAV_ACC_RAD"]
    assert f.params_left_out == 1


def test_battery_and_simulator_settings_are_left_out():
    f = fidelity.check(run("sim", params={"BAT1_N_CELLS": 4.0, "SIM_SPEED": 1.0, "NAV_ACC_RAD": 2.0, "CAL_GYRO0_PRIO": -1.0}),
                       real(params={"BAT1_N_CELLS": 6.0, "SIM_SPEED": 0.0, "NAV_ACC_RAD": 10.0, "CAL_GYRO0_PRIO": 50.0}))
    assert [p.name for p in f.params] == ["NAV_ACC_RAD"]
    assert f.params_left_out == 3
