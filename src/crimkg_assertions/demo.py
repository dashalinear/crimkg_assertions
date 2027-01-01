"""Analysis of one decision for the demonstration site.

The same function builds the prepared examples of the site and runs in the browser on a text
entered by the visitor, so the site shows the method of the thesis and not a copy of it.
Only the standard library is used.
"""

from __future__ import annotations

from crimkg_assertions import structure
from crimkg_assertions.assertions import extract_assertions
from crimkg_assertions.methods.context_rules import ContextRules
from crimkg_assertions.typology import MAIN


def analyze_text(text: str, court: str = "", doc_id: str = "demo") -> dict:
    """Assertions of the baseline pipeline with the statuses given by the contextual rules."""
    s = structure.analyze(text, court)
    assertions = extract_assertions(doc_id, text)
    predictions = ContextRules().predict(text, s, assertions)
    return {
        "decision_type": str(s.decision_type),
        "instance": str(s.instance),
        "review_outcome": str(s.review_outcome),
        "assertions": [
            {
                "kind": a.kind,
                "type": a.value_type,
                "term_months": a.term_months,
                "fine_rub": a.fine_rub,
                "conditional": a.conditional,
                "start": a.char_start,
                "end": a.char_end,
                "part": s.part_of(a.char_start) or "UNKNOWN",
                "status": str(p.status),
                "rule": p.rule,
                "main": p.status == MAIN,
                "final": p.final,
            }
            for a, p in zip(assertions, predictions, strict=True)
        ],
    }
