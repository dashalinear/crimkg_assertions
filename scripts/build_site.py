"""Build the data of the demonstration site (site/).

The site contains artificial decisions and aggregate results only. The statuses of the
examples are produced here by the contextual rules, the numbers are read from the number
registry of the thesis, and the Python modules that run in the browser are copied from the
package, so that none of the three is typed by hand.

Usage:
    python scripts/build_site.py
"""

from __future__ import annotations

import json
from pathlib import Path

from crimkg_assertions.demo import analyze_text
from crimkg_assertions.typology import DEFINITIONS

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PACKAGE = ROOT / "src" / "crimkg_assertions"
REGISTRY = ROOT / "results" / "20261127_thesis_numbers_v1.json"

#: Modules needed by crimkg_assertions.demo; all of them use the standard library only.
MODULES = (
    "__init__.py", "assertions.py", "demo.py", "structure.py", "textutil.py", "typology.py",
    "baseline/__init__.py", "baseline/pipeline.py", "methods/__init__.py", "methods/base.py",
    "methods/context_rules.py", "methods/lexicon.py",
)
NUMBERS = (
    "documents", "regions", "courts", "status_assertions", "status_context_rules_imposed",
    "status_context_rules_imposed_pct", "ev_test_n", "ev_test_baseline_p", "ev_test_rules_p",
    "ev_test_rules_p_lo", "ev_test_rules_p_hi", "ev_test_rules_r", "ev_test_rules_r_lo",
    "ev_test_rules_r_hi", "s3_before_all_documents_pct", "s3_before_first_instance_documents_pct",
    "s3_after_first_instance_imposed_pct", "s3_official_all_pct", "s3_official_public_pct",
    "s1_before_all_assertions_n", "s1_after_imposed_final_n", "s1_before_all_assertions_tv",
    "s1_after_imposed_final_tv",
)
PENALTIES = (
    ("imprisonment", "Imprisonment (real)"),
    ("conditional_imprisonment", "Imprisonment (conditional)"),
    ("correctional_labor", "Correctional labour"),
    ("compulsory_labor", "Compulsory labour"),
    ("fine", "Fine"),
    ("restriction_of_freedom", "Restriction of freedom"),
)


def site_data() -> dict:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    examples = json.loads((SITE / "examples.json").read_text(encoding="utf-8"))
    return {
        "examples": [{**e, **analyze_text(e["text"], e["court"], e["id"])} for e in examples],
        "definitions": {str(k): v for k, v in DEFINITIONS.items()},
        "numbers": {k: registry[k]["value"] for k in NUMBERS},
        "penalties": [
            {"label": label,
             "before": registry[f"s1_before_all_assertions_{key}_pct"]["value"],
             "after": registry[f"s1_after_imposed_final_{key}_pct"]["value"],
             "official": registry[f"s1_official_{key}_pct"]["value"]}
            for key, label in PENALTIES],
    }


def engine() -> dict[str, str]:
    return {f"crimkg_assertions/{m}": (PACKAGE / m).read_text(encoding="utf-8")
            for m in MODULES}


def script(name: str, value: dict) -> str:
    payload = json.dumps(value, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f"window.{name} = {payload};\n"


def main() -> int:
    for file, name, value in (("data.js", "SITE_DATA", site_data()),
                              ("engine.js", "ENGINE", engine())):
        (SITE / file).write_text(script(name, value), encoding="utf-8", newline="\n")
        print(f"written: site/{file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
