"""Common interface of the status resolution methods."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from crimkg_assertions.assertions import Assertion
from crimkg_assertions.structure import Structure


@dataclass(frozen=True)
class Prediction:
    """Status predicted for one assertion.

    `status` is a value of `typology.Status`, or `typology.NOT_MAIN` for binary methods.
    `rule` names the rule, trigger or model that produced the status and is used in the
    error analysis. `final` is set for penalties with the status IMPOSED: True if the
    penalty is the final penalty of the decision, False if it is a component that is
    aggregated into the final penalty.
    """

    status: str
    rule: str = ""
    final: bool | None = None


class Method(Protocol):
    """A method assigns a status to every assertion of one document."""

    name: str

    def predict(
        self, text: str, structure: Structure, assertions: Sequence[Assertion]
    ) -> list[Prediction]: ...
