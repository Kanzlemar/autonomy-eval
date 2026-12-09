"""Gap fixes: DataFlash text severity (G2) and the opt-in simulation floor (G4)."""
from autonomy_eval import compare as cmp_mod
from autonomy_eval.dataflash import CRITICAL, ERROR, WARNING, text_severity
from autonomy_eval.metrics import FlightSummary


def _run(label: str, vibe: float) -> FlightSummary:
    return FlightSummary(source=f"{label}.bin", vehicle="ArduRover", mav_type=10, firmware=label,
                         metrics={"vibe_p95": vibe, "armed_time_s": 100.0})


# G2: severity from wording
def test_failsafe_and_ekf_failures_are_warnings():
    assert text_severity("Failsafe: GPS lost") == WARNING
    assert text_severity("EKF3 IMU0 is unhealthy") == WARNING


def test_crash_is_critical_and_error_wording_is_error():
    assert text_severity("Crash detected") == CRITICAL
    assert text_severity("Error in sensor init") == ERROR


def test_failed_timeout_and_lost_target_are_warnings():
    assert text_severity("Flight mode change failed") == WARNING
    assert text_severity("Fence upload timeout") == WARNING
    assert text_severity("target not received last 5 secs, stopping") == WARNING


def test_routine_wheel_message_gets_no_severity():
    assert text_severity("WheelEncoder: wheel offset not set!") is None


def test_plain_text_gets_no_severity():
    assert text_severity("Hello from the rover") is None


# G4: sim floor
def test_default_floor_hides_a_mild_change_on_a_quiet_baseline():
    baseline = [_run("b1", 0.05), _run("b2", 0.06), _run("b3", 0.04), _run("b4", 0.05)]
    candidate = _run("c", 0.30)
    result = cmp_mod.compare(candidate, baseline)
    assert not any(f.metric == "vibe_p95" for f in result.findings)


def test_sim_floor_flags_the_same_change():
    baseline = [_run("b1", 0.05), _run("b2", 0.06), _run("b3", 0.04), _run("b4", 0.05)]
    candidate = _run("c", 0.30)
    result = cmp_mod.compare(candidate, baseline, sim=True)
    assert any(f.metric == "vibe_p95" for f in result.findings)


def _var_run(label: str, var: float) -> FlightSummary:
    return FlightSummary(source=f"{label}.bin", vehicle="ArduRover", mav_type=10, firmware=label,
                         metrics={"ekf_vel_var_p95": var, "armed_time_s": 100.0})


def test_sim_floor_keeps_physical_floor_when_baseline_is_identical():
    # MAD is 0 when every baseline value is equal. Before the fix, the sim floor fell to 0 and a change
    # of 0.01 on a metric that never moved was flagged; it must stay blocked by MIN_EFFECT (0.05 here).
    baseline = [_var_run(f"b{i}", 0.02) for i in range(4)]
    candidate = _var_run("c", 0.03)
    assert not any(f.metric == "ekf_vel_var_p95" for f in cmp_mod.compare(candidate, baseline, sim=True).findings)


def test_sim_floor_still_flags_a_large_change_when_baseline_is_identical():
    baseline = [_var_run(f"b{i}", 0.02) for i in range(4)]
    candidate = _var_run("c", 0.30)
    assert any(f.metric == "ekf_vel_var_p95" for f in cmp_mod.compare(candidate, baseline, sim=True).findings)


def test_sim_floor_keeps_physical_floor_when_baseline_differs_only_by_float_noise():
    # Values equal to 0.3 up to rounding: the MAD is about 8e-17, not 0, so a MAD-based floor would drop to
    # about 1e-16. The physical floor (0.05) must still block a 0.03 change, as sim=False does.
    noisy = [0.30000000000000004, 0.30000000000000016, 0.29999999999999993, 0.3000000000000001]
    baseline = [_var_run(f"b{i}", v) for i, v in enumerate(noisy)]
    candidate = _var_run("c", 0.33)
    assert not any(f.metric == "ekf_vel_var_p95" for f in cmp_mod.compare(candidate, baseline, sim=False).findings)
    assert not any(f.metric == "ekf_vel_var_p95" for f in cmp_mod.compare(candidate, baseline, sim=True).findings)


def test_identical_run_is_not_flagged_in_either_mode():
    baseline = [_run("b1", 0.05), _run("b2", 0.06), _run("b3", 0.04), _run("b4", 0.05)]
    candidate = _run("c", 0.05)
    for sim in (False, True):
        assert not any(f.metric == "vibe_p95" for f in cmp_mod.compare(candidate, baseline, sim=sim).findings)
