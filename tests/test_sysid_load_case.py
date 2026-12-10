"""sysid_check.load must find .bin logs in any letter case (the CI runner is case-sensitive)."""
from autonomy_eval import sysid_check


def test_load_finds_lowercase_and_uppercase_logs(tmp_path, monkeypatch):
    base = tmp_path / "base"
    (base / "sub").mkdir(parents=True)
    for name in ("upper.BIN", "lower.bin", "mixed.Bin", "notes.txt"):
        (base / name).write_bytes(b"")
    (base / "sub" / "nested.bin").write_bytes(b"")
    seen = []

    def fake_measure(path):
        seen.append(path)
        return {"margin_pm_deg": 40.0, "margin_gm_db": 9.0, "margin_unmeasurable": 0.0}

    monkeypatch.setattr(sysid_check, "measure", fake_measure)
    groups = sysid_check.load(tmp_path)
    names = sorted(p.rsplit("\\", 1)[-1].rsplit("/", 1)[-1] for p in seen)
    assert names == ["lower.bin", "mixed.Bin", "nested.bin", "upper.BIN"]
    assert len(groups["base"]) == 4


def test_load_still_skips_other_files(tmp_path, monkeypatch):
    (tmp_path / "base").mkdir()
    (tmp_path / "base" / "readme.md").write_bytes(b"")
    monkeypatch.setattr(sysid_check, "measure", lambda p: {"margin_unmeasurable": 1.0})
    assert sysid_check.load(tmp_path) == {"base": []}
