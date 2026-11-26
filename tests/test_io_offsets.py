import pytest

from crimkg_assertions import io_utils, offsets


def test_csv_round_trip_with_bom(tmp_path):
    path = tmp_path / "a.csv"
    n = io_utils.write_csv(path, ["id", "status"], [{"id": 1, "status": "IMPOSED"}, {"id": 2}])
    assert n == 2
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert io_utils.read_csv(path) == [
        {"id": "1", "status": "IMPOSED"},
        {"id": "2", "status": ""},
    ]


def test_csv_saved_by_excel_with_semicolons(tmp_path):
    path = tmp_path / "excel.csv"
    path.write_text("﻿id;status\r\n1;UPHELD\r\n2;IMPOSED\r\n", encoding="utf-8")
    assert io_utils.read_csv(path) == [
        {"id": "1", "status": "UPHELD"},
        {"id": "2", "status": "IMPOSED"},
    ]


def test_json_and_jsonl_round_trip(tmp_path):
    io_utils.write_json(tmp_path / "x.json", {"a": "приговор"})
    assert io_utils.read_json(tmp_path / "x.json") == {"a": "приговор"}
    assert io_utils.write_jsonl(tmp_path / "x.jsonl", [{"a": 1}, {"a": 2}]) == 2
    assert [r["a"] for r in io_utils.iter_jsonl(tmp_path / "x.jsonl")] == [1, 2]


def test_safe_div():
    assert io_utils.safe_div(1, 0) is None
    assert io_utils.safe_div(1, 4) == 0.25


def test_offsets_equal_for_cyrillic():
    text = "приговорил: лишение свободы"
    assert offsets.utf16_len(text) == len(text)
    assert offsets.py_to_utf16(text, 11) == 11
    assert offsets.utf16_to_py(text, 11) == 11


def test_offsets_shift_after_character_outside_bmp():
    text = "a\U0001d11eb"  # the middle character takes two UTF-16 code units
    assert offsets.utf16_len(text) == 4
    assert offsets.py_to_utf16(text, 2) == 3
    assert offsets.utf16_to_py(text, 3) == 2
    assert offsets.utf16_to_py(text, 4) == 3
    with pytest.raises(ValueError):
        offsets.utf16_to_py(text, 2)


def test_context_window_clips_at_text_bounds():
    text = "0123456789"
    ctx = offsets.context_window(text, 4, 6, left=2, right=10)
    assert (ctx.left, ctx.span, ctx.right) == ("23", "45", "6789")
    with pytest.raises(IndexError):
        offsets.context_window(text, 5, 11)
