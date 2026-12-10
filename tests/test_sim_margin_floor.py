"""--sim must not shrink the stability-margin floors below the drift SITL shows between CI jobs.

Values are real SITL SystemID chirps (Copter 4.6.2, same settings and wind draws): six healthy flights from each of
two CI jobs (runs 48342111949 and 48411373534), and a roll-gain fault (ATC_RAT_RLL_P 0.16) from the first run.
"""
from autonomy_eval.compare import compare
from autonomy_eval.metrics import FlightSummary


def chirp(pm, gm, i=0):
    return FlightSummary(source=f"f{i}.BIN", vehicle="ArduCopter", mav_type=2, firmware="1ebd4d99",
                         metrics={"margin_pm_deg": pm, "margin_gm_db": gm, "margin_unmeasurable": 0.0})


JOB_A = [chirp(pm, gm, i) for i, (pm, gm) in enumerate(
    [(40.1, 8.78), (40.0, 8.80), (40.1, 8.78), (40.6, 8.92), (40.1, 8.78), (40.6, 8.91)])]
JOB_B = [chirp(pm, gm, i) for i, (pm, gm) in enumerate(
    [(38.6, 9.32), (38.4, 9.37), (38.5, 9.37), (38.7, 9.32), (38.4, 9.37), (38.5, 9.36)])]


def test_gain_drift_between_jobs_is_not_flagged_with_sim():
    # 0.6 dB below job B's median: job-to-job drift, not a fault. 10 MADs of job B is only 0.05 dB.
    assert not compare(JOB_A[0], JOB_B, sim=True).failed
    assert not compare(JOB_A[0], JOB_B, sim=False).failed


def test_phase_drift_between_jobs_is_not_flagged_with_sim():
    # 1.7 degrees below job A's median. 10 MADs of job A is 0.5 degrees.
    assert not compare(JOB_B[1], JOB_A, sim=True).failed
    assert not compare(JOB_B[1], JOB_A, sim=False).failed


def test_roll_gain_fault_is_still_flagged_with_sim():
    fault = chirp(30.2, 7.72)
    for base in (JOB_A, JOB_B):
        for sim in (True, False):
            c = compare(fault, base, sim=sim)
            assert {f.metric for f in c.regressions} == {"margin_pm_deg", "margin_gm_db"}


def test_other_metrics_keep_the_sim_floor():
    # the exemption is for the margins only: armed time still uses 10 MADs (1 s here) under --sim
    base = [FlightSummary(source=f"b{i}", vehicle="ArduCopter", mav_type=2, metrics={"armed_time_s": v})
            for i, v in enumerate([9.9, 10.1, 10.0, 9.8, 10.2])]
    cand = FlightSummary(source="c", vehicle="ArduCopter", mav_type=2, metrics={"armed_time_s": 11.5})
    assert compare(cand, base, sim=True).failed          # 1.5 s: past 10 MADs, under the 2 s floor
    assert not compare(cand, base, sim=False).failed
