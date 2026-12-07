"""Contextual rules: a ConText-style method for assertion status.

For every assertion the method looks for trigger phrases in the sentence that contains the
evidence span. A trigger is valid if it stands on the required side of the span, within its
maximum distance, in the same clause unless it may cross clauses, and if no termination term
lies between the trigger and the span. A sentence never crosses the border of a part of the
decision, so a trigger in the descriptive part does not act on the operative part. Statuses
are tried in the order of the decision tree of the typology; the first status with a valid
trigger is assigned.

If no trigger is valid, a structural default is used. It depends on the instance level and
type of the decision, on the part of the decision that contains the span and, for decisions
issued on review, on the review outcome stated in the operative part.

The components can be switched off one by one through `RuleConfig`; this is how the
ablation study is run.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from crimkg_assertions.assertions import PENALTY, Assertion
from crimkg_assertions.methods import lexicon
from crimkg_assertions.methods.base import Prediction
from crimkg_assertions.methods.lexicon import BEFORE, REVIEWED, Trigger
from crimkg_assertions.structure import (
    INTRODUCTORY,
    OPERATIVE,
    ORDER,
    R_MODIFIED,
    R_REVERSED,
    R_UPHELD,
    VERDICT,
    Structure,
)
from crimkg_assertions.textutil import clause_bounds, normalise, sentence_bounds
from crimkg_assertions.typology import Status

UNKNOWN_PART = "UNKNOWN"


@dataclass(frozen=True)
class RuleConfig:
    """Switches of the contextual rules, used for ablation."""

    use_triggers: bool = True
    use_structure: bool = True
    use_termination: bool = True
    use_review_outcome: bool = True
    disabled_statuses: frozenset[str] = field(default_factory=frozenset)

    @property
    def label(self) -> str:
        parts = []
        if not self.use_triggers:
            parts.append("no_triggers")
        if not self.use_structure:
            parts.append("no_structure")
        if not self.use_termination:
            parts.append("no_termination")
        if not self.use_review_outcome:
            parts.append("no_review_outcome")
        parts.extend(f"no_{s.lower()}_triggers" for s in sorted(self.disabled_statuses))
        return "+".join(parts) or "full"


def _applicable(trigger: Trigger, assertion: Assertion, part: str, is_review: bool) -> bool:
    if trigger.subtypes is not None and assertion.value_type not in trigger.subtypes:
        return False
    if trigger.zones is not None and part not in trigger.zones:
        return False
    return trigger.review is None or trigger.review == is_review


def _distance(
    trigger: Trigger,
    norm: str,
    assertion: Assertion,
    sentence: tuple[int, int],
    clause: tuple[int, int],
    use_termination: bool,
) -> int | None:
    """Distance from a valid trigger to the span, or None if the trigger does not apply."""
    lo, hi = sentence if trigger.cross_clause else clause
    stop = trigger.stop or lexicon.TERMINATION.get(trigger.status)
    if trigger.direction == BEFORE:
        region_lo = max(lo, assertion.char_start - trigger.max_distance)
        matches = list(trigger.pattern.finditer(norm[region_lo : assertion.char_start]))
        if not matches:
            return None
        gap = norm[region_lo + matches[-1].end() : assertion.char_start]
    else:
        region_hi = min(hi, assertion.char_end + trigger.max_distance)
        match = trigger.pattern.search(norm[assertion.char_end : region_hi])
        if match is None:
            return None
        gap = norm[assertion.char_end : assertion.char_end + match.start()]
    if use_termination and stop is not None and stop.search(gap):
        return None
    return len(gap)


class ContextRules:
    """Contextual rules with structural defaults."""

    def __init__(self, config: RuleConfig | None = None):
        self.config = config or RuleConfig()
        label = self.config.label
        self.name = "context_rules" if label == "full" else f"context_rules[{label}]"

    # -- single assertion ---------------------------------------------------------------

    def _sentence(self, text: str, structure: Structure, a: Assertion) -> tuple[int, int]:
        lo, hi = sentence_bounds(text, a.char_start, a.char_end)
        if not self.config.use_structure:
            return lo, hi
        return max(lo, structure.part_start(a.char_start)), min(
            hi, max(a.char_end, structure.part_end(a.char_start))
        )

    def _trigger_status(
        self, text: str, norm: str, structure: Structure, assertion: Assertion, part: str
    ) -> tuple[str, str] | None:
        sentence = self._sentence(text, structure, assertion)
        clause = clause_bounds(text, assertion.char_start, assertion.char_end, *sentence)
        best: dict[str, tuple[int, str]] = {}
        for trigger in lexicon.TRIGGERS:
            key = str(trigger.status)
            if key in self.config.disabled_statuses:
                continue
            if not _applicable(trigger, assertion, part, structure.is_review):
                continue
            distance = _distance(
                trigger, norm, assertion, sentence, clause, self.config.use_termination
            )
            if distance is None:
                continue
            if key not in best or distance < best[key][0]:
                best[key] = (distance, trigger.name)
        for status in lexicon.PRIORITY:
            if str(status) in best:
                name = best[str(status)][1]
                return self._earlier_decision(str(status), name, structure), name
        return None

    def _earlier_decision(self, status: str, trigger: str, structure: Structure) -> str:
        """Tell the verdict being executed from a previous conviction.

        A first-instance decision that is not a verdict is issued at the stage of execution
        of a verdict; a reference to "the verdict of <date>" in it points to that verdict.
        """
        if status != Status.PRIOR_CONVICTION or trigger not in lexicon.EXECUTION_TRIGGERS:
            return status
        if self.config.use_structure and self._execution_stage(structure):
            return Status.EXECUTED_SENTENCE
        return status

    @staticmethod
    def _execution_stage(structure: Structure) -> bool:
        if structure.is_review:
            return structure.reviewed_decision == ORDER
        return structure.decision_type != VERDICT

    def _imposes(self, text: str, norm: str, structure: Structure, a: Assertion) -> bool:
        lo, _ = self._sentence(text, structure, a)
        return bool(lexicon.IMPOSE.search(norm[max(lo, a.char_start - 300) : a.char_start]))

    def _default(
        self, text: str, norm: str, structure: Structure, assertion: Assertion, part: str
    ) -> tuple[str, str]:
        if not self.config.use_structure:
            return Status.IMPOSED, "default:no_structure"
        imposes = self._imposes(text, norm, structure, assertion)
        if structure.is_review:
            if part != OPERATIVE:
                if assertion.kind == PENALTY and self._execution_stage(structure):
                    return Status.EXECUTED_SENTENCE, "default:review_of_order"
                return REVIEWED, "default:review_outside_operative"
            if imposes:
                return Status.IMPOSED, "default:review_operative_imposes"
            if self.config.use_review_outcome and structure.review_outcome == R_UPHELD:
                return Status.UPHELD, "default:review_operative_upheld"
            return Status.IMPOSED, "default:review_operative"
        if part == OPERATIVE:
            return Status.IMPOSED, "default:first_operative"
        if structure.decision_type != VERDICT:
            if imposes and part != INTRODUCTORY:
                return Status.IMPOSED, "default:first_order_imposes"
            if assertion.kind == PENALTY:
                return Status.EXECUTED_SENTENCE, "default:first_order"
            return Status.PARTY_POSITION, "default:first_order_outcome"
        if part == INTRODUCTORY:
            return Status.PRIOR_CONVICTION, "default:first_introductory"
        if imposes:
            return Status.IMPOSED, "default:first_reasoning_imposes"
        return Status.STATUTORY_NORM, "default:first_reasoning"

    # -- document -----------------------------------------------------------------------

    def predict(
        self, text: str, structure: Structure, assertions: Sequence[Assertion]
    ) -> list[Prediction]:
        norm = normalise(text)
        provisional: list[tuple[str, str]] = []
        for assertion in assertions:
            part = structure.part_of(assertion.char_start) or UNKNOWN_PART
            found = None
            if self.config.use_triggers:
                found = self._trigger_status(text, norm, structure, assertion, part)
            provisional.append(found or self._default(text, norm, structure, assertion, part))

        imposed_types = {
            a.value_type
            for a, (status, _) in zip(assertions, provisional, strict=True)
            if status == Status.IMPOSED and a.kind == PENALTY
        }
        resolved: list[tuple[str, str]] = []
        for assertion, (status, rule) in zip(assertions, provisional, strict=True):
            if status == REVIEWED:
                status = self._reviewed(structure, assertion, imposed_types)
            resolved.append((str(status), rule))
        finals = self._final_flags(text, norm, structure, assertions, resolved)
        return [
            Prediction(status, rule, final)
            for (status, rule), final in zip(resolved, finals, strict=True)
        ]

    def _reviewed(self, structure: Structure, assertion: Assertion, imposed_types: set) -> str:
        """Fate of an outcome or penalty of the decision under review."""
        outcome = structure.review_outcome if self.config.use_review_outcome else R_UPHELD
        if outcome == R_REVERSED:
            return Status.MODIFIED_OR_REVERSED
        if outcome == R_MODIFIED and assertion.kind == PENALTY:
            if assertion.value_type in imposed_types:
                return Status.MODIFIED_OR_REVERSED
        return Status.UPHELD

    def final_flags(
        self, text: str, structure: Structure, assertions: Sequence[Assertion],
        statuses: Sequence[str],
    ) -> list[bool | None]:
        """Final-penalty flags for statuses predicted by another method.

        The aggregation detector does not depend on how the statuses were obtained, so the
        same flags can be computed for the statuses of the encoder.
        """
        resolved = [(str(s), "") for s in statuses]
        return self._final_flags(text, normalise(text), structure, assertions, resolved)

    def _final_flags(
        self,
        text: str,
        norm: str,
        structure: Structure,
        assertions: Sequence[Assertion],
        resolved: Sequence[tuple[str, str]],
    ) -> list[bool | None]:
        """Mark final penalties among the imposed ones.

        If the decision aggregates penalties (Art. 69, 70 of the Criminal Code), only the
        penalties introduced by the aggregation formula are final. Otherwise every imposed
        penalty is final.
        """
        imposed = [
            i
            for i, (a, (status, _)) in enumerate(zip(assertions, resolved, strict=True))
            if status == Status.IMPOSED and a.kind == PENALTY
        ]
        marked = set()
        for i in imposed:
            a = assertions[i]
            lo, _ = self._sentence(text, structure, a)
            if lexicon.FINAL.search(norm[max(lo, a.char_start - 400) : a.char_start]):
                marked.add(i)
        flags: list[bool | None] = [None] * len(assertions)
        for i in imposed:
            flags[i] = i in marked if marked else True
        return flags
