from pathlib import Path

from autonomy_eval.dataflash import text_severity

# 254 distinct DataFlash text messages from 235 nominal SITL flights (Copter 4.6.2 logs from
# the seed-1, seed-2 and seed-3 batches). None of them should trip a severity keyword rule.
# A new rule that matches ordinary boot or arming text fails here before it reaches a real gate.
REAL_TEXT = Path(__file__).parent / "data" / "sitl_nominal_text.txt"


def test_real_nominal_sitl_text_gets_no_severity():
    texts = REAL_TEXT.read_text(encoding="utf-8").splitlines()
    assert len(texts) == 254
    matched = [t for t in texts if text_severity(t) is not None]
    assert matched == []


def test_keyword_rules_still_fire_on_failure_text():
    assert text_severity("Crash: Disarming") is not None
    assert text_severity("Failsafe - Radio") is not None
    assert text_severity("Error: bad thing") is not None
