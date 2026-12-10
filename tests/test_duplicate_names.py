"""Two uploads with one file name would overwrite each other when staged; duplicate_names finds them."""
from autonomy_eval.sysid_check import duplicate_names


def test_no_duplicates():
    assert duplicate_names(["a.bin", "b.bin"]) == []


def test_repeated_names_are_listed_once_each():
    assert duplicate_names(["a.bin", "b.bin", "a.bin", "a.bin", "c.bin", "b.bin"]) == ["a.bin", "b.bin"]


def test_names_are_case_sensitive():
    # A.bin and a.bin are different files on disk on Linux, so they do not collide
    assert duplicate_names(["A.bin", "a.bin"]) == []


def test_empty():
    assert duplicate_names([]) == []
