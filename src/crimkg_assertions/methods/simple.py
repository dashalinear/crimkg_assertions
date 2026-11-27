"""Reference methods: the baseline pipeline and the operative-part rule."""

from __future__ import annotations

from collections.abc import Sequence

from crimkg_assertions.assertions import Assertion
from crimkg_assertions.methods.base import Prediction
from crimkg_assertions.structure import OPERATIVE, Structure
from crimkg_assertions.typology import MAIN, NOT_MAIN


class BaselineMethod:
    """The baseline pipeline: every extracted assertion is treated as a main assertion.

    The CrimKG-RU snapshot stores all assertions with the scope DOCUMENT_MENTION and no
    main flag, so any query over the graph counts every assertion. This is equivalent to
    assigning the status IMPOSED to all of them.
    """

    name = "baseline"

    def predict(
        self, text: str, structure: Structure, assertions: Sequence[Assertion]
    ) -> list[Prediction]:
        return [Prediction(MAIN.value, "all_main") for _ in assertions]


class OperativePartRule:
    """Structural method: an assertion is main if its span lies in the operative part.

    The method is binary. Decisions without an operative-part marker have no operative
    part, and all their assertions are predicted as not main.
    """

    name = "operative_rule"

    def predict(
        self, text: str, structure: Structure, assertions: Sequence[Assertion]
    ) -> list[Prediction]:
        result = []
        for assertion in assertions:
            if structure.part_of(assertion.char_start) == OPERATIVE:
                result.append(Prediction(MAIN.value, "in_operative_part"))
            else:
                result.append(Prediction(NOT_MAIN, "outside_operative_part"))
        return result
