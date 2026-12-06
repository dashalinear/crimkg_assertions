"""The annotation page is built from a sample folder and keeps the text inside the page."""

import csv
import json
import re

import pytest

from crimkg_assertions.annotation import tool

FIELDS = ["sample_id", "kind", "extracted_value", "context_before", "evidence",
          "context_after", "full_text_file", "status", "part", "value_correct",
          "final_penalty", "decision_type", "instance", "review_outcome", "comment"]


def _sample(folder, rows):
    folder.mkdir(parents=True)
    with open(folder / "annotation.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in FIELDS})


def _payload(html: str) -> dict:
    match = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
    return json.loads(match.group(1).replace("<\\/", "</"))


def test_page_embeds_rows_and_prefilled_labels(tmp_path):
    folder = tmp_path / "private" / "s"
    _sample(folder, [
        {"sample_id": "P001", "kind": "PENALTY", "evidence": "лишение свободы",
         "context_after": " </script> end", "full_text_file": "texts/P001.html"},
        {"sample_id": "P002", "kind": "OUTCOME", "status": "upheld", "part": "DESCRIPTIVE"},
    ])
    out = tool.build(folder)
    html = out.read_text(encoding="utf-8")
    assert "</script> end" not in html  # text cannot close the script element
    data = _payload(html)
    assert [r["sample_id"] for r in data["rows"]] == ["P001", "P002"]
    assert data["prefilled"]["P002"]["status"] == "upheld"
    assert "P001" not in data["prefilled"]
    assert data["config"]["order"][0] == "EXTRACTION_ERROR"
    assert data["config"]["order"][-1] == "IMPOSED"


def test_page_is_refused_outside_private(tmp_path):
    folder = tmp_path / "public"
    _sample(folder, [{"sample_id": "P001", "kind": "PENALTY"}])
    with pytest.raises(SystemExit):
        tool.main([str(folder)])


def test_page_with_the_first_rows_of_one_pool(tmp_path):
    folder = tmp_path / "private" / "s"
    _sample(folder, [{"sample_id": f"G{i}", "kind": "PENALTY"} for i in range(6)])
    with open(folder / "key.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["sample_id", "pool"])
        writer.writerows([f"G{i}", "dev" if i % 2 else "test"] for i in range(6))
    out = tool.build(folder, pool="dev", limit=2)
    assert out.name == "annotate_dev_2.html"
    rows = _payload(out.read_text(encoding="utf-8"))["rows"]
    assert [r["sample_id"] for r in rows] == ["G1", "G3"]


def test_keys_follow_the_order_of_the_page():
    from crimkg_assertions.annotation import keys

    assert keys.KEYS["1"] == "EXTRACTION_ERROR" and keys.KEYS["9"] == "UPHELD"
    assert keys.KEYS["0"] == "IMPOSED" and keys.KEYS["U"] == "UNCLEAR"
    rows = keys.convert([{"s": "G1", "k": "2", "c": " без "}, {"s": "G2", "k": "u", "c": ""}])
    assert [r["status"] for r in rows] == ["NEGATED", "UNCLEAR"] and rows[0]["comment"] == "без"
