"""--debug prints the traceback of an error; without it the error stays one line."""
from autonomy_eval.cli import main


def test_debug_flag_prints_traceback(tmp_path, capsys):
    missing = str(tmp_path / "missing.BIN")
    assert main(["--debug", "summarize", missing]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error:")
    assert "Traceback" in err


def test_error_without_debug_is_one_line(tmp_path, capsys):
    missing = str(tmp_path / "missing.BIN")
    assert main(["summarize", missing]) == 2
    err = capsys.readouterr().err
    assert "error:" in err
    assert "Traceback" not in err
