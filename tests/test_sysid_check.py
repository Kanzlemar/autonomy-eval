"""The margin-batch check: the floors, the separation, and the rule that unreadable logs fail the check."""
from autonomy_eval.sysid_check import summarize


def flight(pm, gm):
    return {"margin_pm_deg": pm, "margin_gm_db": gm, "margin_unmeasurable": 0.0}


def unmeasurable():
    return {"margin_unmeasurable": 1.0}


BASE = [flight(40.0, 8.8), flight(40.2, 8.8), flight(40.1, 8.9), flight(40.0, 8.8), flight(40.3, 8.9),
        flight(40.1, 8.8)]


def test_fault_level_past_both_floors_is_moved():
    report, problems = summarize({"base": BASE, "r016": [flight(30.0, 7.7), flight(30.2, 7.7), flight(30.1, 7.8)]})
    lvl = report["levels"]["r016"]
    assert problems == []
    assert lvl["pm_moved"] and lvl["gm_moved"]
    assert lvl["gm_separation_db"] >= 1.0          # smallest baseline 8.8 minus largest fault 7.8


def test_small_shift_is_not_moved():
    # gain margin drops 0.3 dB: below the 1 dB floor in both the median and the separation
    report, problems = summarize({"base": BASE, "r016": [flight(39.5, 8.5), flight(39.6, 8.5), flight(39.4, 8.5)]})
    lvl = report["levels"]["r016"]
    assert problems == []
    assert not lvl["gm_moved"]
    assert not lvl["pm_moved"]


def test_unmeasurable_fault_log_fails_the_check():
    report, problems = summarize({"base": BASE, "r025": [flight(15.0, 5.4), unmeasurable(), flight(15.1, 5.4)]})
    assert any("r025" in p and "unmeasurable" in p for p in problems)
    assert report["levels"]["r025"]["unmeasurable"] == 1


def test_too_few_baseline_logs_fails_the_check():
    report, problems = summarize({"base": BASE[:2], "r016": [flight(30.0, 7.7)]})
    assert any(p.startswith("base:") for p in problems)


def test_empty_fault_group_fails_the_check():
    _, problems = summarize({"base": BASE, "r020": []})
    assert any("r020" in p and "no logs" in p for p in problems)


def test_unmeasurable_baseline_log_fails_and_is_not_counted():
    report, problems = summarize({"base": BASE + [unmeasurable()], "r016": [flight(30.0, 7.7)] * 3})
    assert report["baseline"]["n"] == len(BASE)
    assert any(p.startswith("base:") and "unmeasurable" in p for p in problems)
