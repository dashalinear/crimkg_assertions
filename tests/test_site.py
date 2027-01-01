import json
import subprocess
import sys
from pathlib import Path

from crimkg_assertions.demo import analyze_text

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


def load(name):
    text = (SITE / name).read_text(encoding="utf-8")
    return json.loads(text[text.index("=") + 1 : text.rindex(";")])


def test_examples_on_the_site_are_the_output_of_the_rules():
    for example in load("data.js")["examples"]:
        result = analyze_text(example["text"], example["court"], example["id"])
        assert {k: example[k] for k in result} == result


def test_numbers_on_the_site_are_the_registered_numbers():
    registry = json.loads(
        (ROOT / "results" / "20261127_thesis_numbers_v1.json").read_text(encoding="utf-8"))
    for key, value in load("data.js")["numbers"].items():
        assert registry[key]["value"] == value


def test_engine_is_current_and_needs_no_other_module(tmp_path):
    for path, code in load("engine.js").items():
        assert (ROOT / "src" / path).read_text(encoding="utf-8") == code
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(code, encoding="utf-8")
    run = "import sys; sys.path.insert(0, sys.argv[1]); import crimkg_assertions.demo as d; " \
          "assert d.__file__.startswith(sys.argv[1]); d.analyze_text('ПРИГОВОР')"
    subprocess.run([sys.executable, "-I", "-c", run, str(tmp_path)], check=True)
