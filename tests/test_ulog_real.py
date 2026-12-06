"""Real PX4 .ulg smoke test. Skipped unless AUTONOMY_EVAL_REAL_ULG names one .ulg file.

Logs are not committed (several MB each; public PX4 logs are CC-BY from logs.px4.io). Run, for example:

    AUTONOMY_EVAL_REAL_ULG=/path/to/flight.ulg pytest tests/test_ulog_real.py
"""
import os
from pathlib import Path

import pytest
from pyulog import ULog

from autonomy_eval import metrics
from autonomy_eval import ulog as ulog_mod
from autonomy_eval.telemetry import Param

LOG = os.environ.get("AUTONOMY_EVAL_REAL_ULG", "")
pytestmark = pytest.mark.skipif(not LOG or not Path(LOG).is_file(),
                                reason="set AUTONOMY_EVAL_REAL_ULG to a real PX4 .ulg file")


def test_every_parameter_pyulog_reads_becomes_a_param_record():
    log = ULog(LOG)                                   # full parse, as the reference
    expected = len(log.initial_parameters) + len(log.changed_parameters)
    params = [r for r in ulog_mod.read_ulog(LOG) if isinstance(r, Param)]
    assert len(params) == expected
    assert all(r.t >= 0 for r in params)


def test_summary_carries_the_parameters_the_vehicle_flew_with():
    s = metrics.load(LOG)
    assert s.vehicle == "PX4"
    assert len(s.params) > 100
