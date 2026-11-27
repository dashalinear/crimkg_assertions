"""Trigger lexicon of the contextual rules (version 1).

The lexicon adapts the ConText algorithm to Russian criminal court decisions. A trigger is
a phrase that signals a status for an assertion inside its scope. As in ConText, a trigger
has a direction (it stands before or after the evidence span), a maximum distance, and its
scope is closed by termination terms.

The phrases were written from the wording of the Criminal Procedure Code and the Criminal
Code of the Russian Federation and from standard formulas of court decisions. They were
not derived by reading the corpus. Patterns are applied to normalised text (lower case,
"ё" replaced by "е").

The lexicon of this version precedes the gold standard; patterns and distances are tuned on
the development split only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from crimkg_assertions.typology import Status

BEFORE, AFTER = "before", "after"
#: Placeholder for "belongs to the decision under review"; resolved from the review outcome.
REVIEWED = "_REVIEWED"


@dataclass(frozen=True)
class Trigger:
    name: str
    status: str
    pattern: re.Pattern
    direction: str = BEFORE
    max_distance: int = 250
    subtypes: frozenset[str] | None = None
    review: bool | None = None
    zones: frozenset[str] | None = None
    cross_clause: bool = False
    stop: re.Pattern | None = None
    note: str = ""


def _t(name: str, status: str, pattern: str, **kwargs) -> Trigger:
    stop = kwargs.pop("stop", None)
    for key in ("subtypes", "zones"):
        if key in kwargs:
            kwargs[key] = frozenset(kwargs[key])
    return Trigger(
        name, status, re.compile(pattern), stop=re.compile(stop) if stop else None, **kwargs
    )


_NON_INTRO = ("DESCRIPTIVE", "OPERATIVE", "UNKNOWN")
_NON_OPERATIVE = ("INTRODUCTORY", "DESCRIPTIVE", "UNKNOWN")

_STOP_IMPOSE = r"\bназначить\b|\bназначает\b|\bокончательно\b|\bприговорил"
_STOP_COURT_SPEAKS = (
    r"суд\w*\s+(?:апелляционной\s+инстанции\s+|кассационной\s+инстанции\s+|первой\s+инстанции\s+)?"
    r"(?:\S+\s+)?(?:счита|наход|приход|полага|назнач|признал|учитыва|не\s+наход|не\s+усматрива)"
    r"|судебная\s+коллегия|проверив\b|изучив\b|выслушав\b|заслушав\b"
)
_STOP_CURRENT_CONVICTION = (
    r"[,;]\s*осужден[аы]?\s+(?:по|за|к)\b|,\s*осужден[аы]?\s*:|настоящим\s+приговором"
    r"|обжалуем\w+|этим\s+же\s+приговором|признан\w*\s+виновн\w+|" + _STOP_IMPOSE
)

#: Default termination terms of a status, used when a trigger has no own `stop`.
TERMINATION: dict[str, re.Pattern] = {
    Status.NEGATED: re.compile(r"[;:]|\bно\b|\bа\s+также\s+назнач"),
    Status.STATUTORY_NORM: re.compile(_STOP_IMPOSE + r"|\bпросит\b|\bпросил"),
    Status.OTHER_PERSON: re.compile(_STOP_IMPOSE),
    Status.PARTY_POSITION: re.compile(_STOP_COURT_SPEAKS),
    Status.PRIOR_CONVICTION: re.compile(_STOP_CURRENT_CONVICTION),
    Status.MODIFIED_OR_REVERSED: re.compile(_STOP_IMPOSE),
    Status.UPHELD: re.compile(r"\bизменить\b|\bотменить\b"),
    REVIEWED: re.compile(_STOP_IMPOSE + r"|\bсмягчить\b|\bснизить\b|\bусилить\b"),
}

#: Verbs with which a court imposes a penalty or decides an outcome in its own name.
IMPOSE = re.compile(
    r"\bназнач(?:ить|ив|ает|ая)\b|\bприговорить\b|\bподвергнуть\b|\bокончательно\b"
    r"|\bопределить\s+(?:наказание|к\s+отбытию)|\bпризнать\s|\bоправдать\b|\bпрекратить\b"
)

#: Words that mark the final penalty after aggregation (Art. 69 and 70 of the Criminal Code).
FINAL = re.compile(
    r"\bокончательн\w+|по\s+совокупности\s+(?:преступлений|приговоров)|ст\.\s*(?:69|70)\b"
)

TRIGGERS: tuple[Trigger, ...] = (
    # --- EXTRACTION_ERROR: the span is not a criminal penalty ---------------------------
    _t("court_fine", Status.EXTRACTION_ERROR, r"судебн\w+\s+$", subtypes=["FINE"],
       max_distance=20, note="судебный штраф (ст. 76.2, 104.4 УК РФ) is not a penalty"),
    _t("court_fine_measure", Status.EXTRACTION_ERROR,
       r"мер\w+\s+уголовно-правового\s+характера", subtypes=["FINE"], max_distance=120),
    _t("administrative_penalty", Status.EXTRACTION_ERROR, r"административн\w+",
       subtypes=["FINE", "COMPULSORY_LABOR"], max_distance=90,
       note="administrative penalty under the Code of Administrative Offences"),
    _t("administrative_code", Status.EXTRACTION_ERROR,
       r"\bкоап\b|об\s+административных\s+правонарушениях",
       subtypes=["FINE", "COMPULSORY_LABOR"], max_distance=250),
    _t("administrative_code_after", Status.EXTRACTION_ERROR,
       r"\bкоап\b|об\s+административных\s+правонарушениях", direction=AFTER,
       subtypes=["FINE", "COMPULSORY_LABOR"], max_distance=120),
    _t("freedom_of_movement", Status.EXTRACTION_ERROR, r"^\s+(?:передвижени|действи)",
       direction=AFTER, subtypes=["RESTRICTION_OF_FREEDOM"], max_distance=30),
    # --- NEGATED: the penalty is not imposed, the outcome does not take place ----------
    _t("without", Status.NEGATED,
       r"\bбез\s+(?:назначения\s+|применения\s+)?(?:дополнительн\w+\s+(?:вид\w+\s+)?"
       r"наказани\w+\s+)?(?:в\s+виде\s+)?(?:штрафа\s*(?:,|и|и\s+без|либо|или)\s*)?"
       r"(?:в\s+виде\s+)?$",
       max_distance=120, note="без штрафа и ограничения свободы"),
    _t("not_impose", Status.NEGATED, r"\bне\s+(?:назнач|примен)(?!\w*(?:ется|ются)\b)\w+",
       max_distance=160),
    _t("no_grounds", Status.NEGATED,
       r"\b(?:оснований|необходимости|целесообразности)\s+(?:для|к|в)\s", max_distance=220,
       note="оснований для назначения ... не имеется"),
    _t("not_impose_after", Status.NEGATED,
       r"^[^,;:]{0,60}\bне\s+(?:назнач|примен)(?!\w*(?:ется|ются)\b)\w+",
       direction=AFTER, max_distance=90),
    # --- STATUTORY_NORM: a legal norm or an explanation of the law ---------------------
    _t("sanction", Status.STATUTORY_NORM, r"\bсанкци\w+", max_distance=250),
    _t("provides", Status.STATUTORY_NORM,
       r"предусматрива\w+|\bпредусмотрен\w+|\bнаказывается\b|\bнаказуем\w+", max_distance=200),
    _t("may_be_imposed", Status.STATUTORY_NORM,
       r"(?:не\s+)?(?:может|могут)\s+быть\s+(?:назнач|замен|примен)\w+|\bназнача[ею]тся\b"
       r"|\bзаменя[ею]тся\b|\bисчисля[ею]тся\b", max_distance=200),
    _t("may_be_imposed_after", Status.STATUTORY_NORM,
       r"(?:не\s+)?(?:может|могут)\s+быть\s+назнач\w+|\bзаменя[ею]тся\b|\bне\s+назнача[ею]тся\b"
       r"|\bназнача[ею]тся\s+(?:лиц|только|в\s+случа)", direction=AFTER, max_distance=150),
    _t("in_case_of", Status.STATUTORY_NORM,
       r"в\s+случае\s+(?:злостного\s+)?(?:уклонения|неуплаты|неисполнения|нарушения|отмены)"
       r"|\bразъяснить\b", max_distance=300, stop=r"\bпросит\b|\bпросил",
       note="warning about the consequences of evading the penalty"),
    _t("according_to_law", Status.STATUTORY_NORM,
       r"\b(?:согласно|по\s+смыслу|исходя\s+из\s+положений|в\s+соответствии\s+с\s+положениями)\s",
       max_distance=160, zones=_NON_OPERATIVE),
    # --- OTHER_PERSON -------------------------------------------------------------------
    _t("separate_proceedings", Status.OTHER_PERSON,
       r"выделен\w+\s+в\s+отдельное\s+производство"
       r"|в\s+отношении\s+(?:иного|другого|неустановленного|установленного)\s+лица",
       max_distance=250),
    _t("witness_or_victim_record", Status.OTHER_PERSON,
       r"(?:свидетел\w+|потерпевш\w+)\s+(?:\S+\s+){0,3}(?:ранее\s+)?(?:судим|осужд)",
       max_distance=220),
    # --- PARTY_POSITION -----------------------------------------------------------------
    _t("asks", Status.PARTY_POSITION, r"\bпрос(?:ит|ил|ила|или|ят|я|ивш\w+|ьб\w+)\b",
       max_distance=320, zones=_NON_INTRO),
    _t("motion", Status.PARTY_POSITION, r"\bходатайств\w+", max_distance=250,
       zones=_NON_INTRO),
    _t("proposes", Status.PARTY_POSITION,
       r"\bпредлага\w+|\bпредложил\w*|\bнастаива\w+|\bтребу(?:ет|ют)\b", max_distance=250,
       zones=_NON_INTRO),
    _t("opinion", Status.PARTY_POSITION,
       r"по\s+мнению|\bполага(?:ет|ют|л|ла|ли|я|вш\w+)\b"
       r"|(?<!суд )(?<!коллегия )(?<!инстанции )\bсчита(?:ет|ют|я)\s*,?\s+что",
       max_distance=250, zones=_NON_INTRO),
    _t("appeal_text", Status.PARTY_POSITION,
       r"\bв\s+(?:апелляционн\w+\s+|кассационн\w+\s+|надзорн\w+\s+)?(?:жалоб\w+|представлени\w+)"
       r"|\bавтор\w*\s+(?:жалоб\w+|представлени\w+)|\bв\s+возражени\w+",
       max_distance=400, zones=_NON_INTRO, cross_clause=True),
    _t("party_speaks", Status.PARTY_POSITION,
       r"(?:государственн\w+\s+обвинител\w+|прокурор\w*|защитник\w*|адвокат\w*|потерпевш\w+)\s+"
       r"(?:\S+\s+){0,4}(?:проси|полага|предлож|указыва|счита|поддержа|заяви)|\bв\s+прениях\b",
       max_distance=320, zones=_NON_INTRO),
    _t("disagrees", Status.PARTY_POSITION,
       r"выража\w+\s+несогласие|\bне\s+соглас(?:ен|на|ны|ившись|ился|илась|аясь|ается)\b",
       max_distance=320, zones=_NON_INTRO),
    # --- PRIOR_CONVICTION ---------------------------------------------------------------
    _t("criminal_record", Status.PRIOR_CONVICTION, r"(?<!не )\bсудим\w*|\bсудимост\w+",
       max_distance=700, cross_clause=True, note="ранее судим, судимость"),
    _t("previous_verdict", Status.PRIOR_CONVICTION,
       r"по\s+(?:предыдущ\w+|прежн\w+|перв\w+)\s+приговор\w+|\bнеотбыт\w+|\bне\s+отбыт\w+"
       r"|условно-досрочн\w+|\bосвобожден\w*\s+(?:\S+\s+){0,4}(?:по\s+отбыти|условно|из\s+мест)"
       r"|\bотбыва(?:л|ла|ет|вш\w+|ющ\w+)\s+наказани\w+|наказание\s+(?:отбыто|не\s+отбыто)"
       r"|в\s+период\s+испытательного\s+срока|\bрецидив\w*",
       max_distance=320, stop=_STOP_CURRENT_CONVICTION + r"|\bна\s+$",
       note="the scope ends where the replacing penalty begins: заменить ... на ..."),
    _t("served_after", Status.PRIOR_CONVICTION,
       r"^[^;.]{0,90}(?:\bосвобожден\w*|наказание\s+отбыто|снят\w*\s+с\s+учета"
       r"|условно-досрочн|\bзаменен\w*\b)",
       direction=AFTER, max_distance=160),
    _t("by_verdict_of", Status.PRIOR_CONVICTION,
       r"приговор\w+\s+(?:\S+\s+){0,12}?от\s+\d|\bосужден\w*\s+(?:\S+\s+){0,3}(?:приговором|\d{1,2}[.\s])"
       r"|\d{1,2}\.\d{2}\.\d{4}\s+(?:года\s+|г\.\s+)?(?:\S+\s+){0,8}(?:судом|судьей|судьи)\s",
       max_distance=400, review=False, cross_clause=True,
       note="in a first-instance decision a dated verdict is an earlier one"),
    # --- Decision under review, in the operative part of a review decision --------------
    _t("exclude_from_verdict", Status.MODIFIED_OR_REVERSED,
       r"\bисключить\b|\bотменить\s+(?:назначение|указание)", max_distance=220, review=True,
       zones=["OPERATIVE"]),
    _t("left_unchanged_after", Status.UPHELD, r"остав\w+\s+без\s+изменени", direction=AFTER,
       max_distance=500, review=True, zones=["OPERATIVE"], cross_clause=True),
    _t("described_verdict", REVIEWED,
       r"(?:приговор\w*|постановлени\w+)\s+(?:\S+\s+){0,25}?(?:котор\w+|в\s+отношении)\s+"
       r"(?:\S+\s+){0,12}?(?:осужд|признан)",
       max_distance=500, review=True, zones=["OPERATIVE"], cross_clause=True),
)

#: Triggers of an earlier verdict. In a first-instance decision that is not a verdict (an
#: order issued at the stage of execution) they point to the verdict being executed.
EXECUTION_TRIGGERS = frozenset({"previous_verdict", "served_after", "by_verdict_of"})

#: Order in which the statuses of triggers are tried; the first status with a valid trigger
#: wins. It repeats the decision tree of the typology.
PRIORITY: tuple[str, ...] = (
    Status.EXTRACTION_ERROR,
    Status.NEGATED,
    Status.STATUTORY_NORM,
    Status.OTHER_PERSON,
    Status.PARTY_POSITION,
    Status.PRIOR_CONVICTION,
    Status.MODIFIED_OR_REVERSED,
    Status.UPHELD,
    REVIEWED,
)


def export() -> list[dict]:
    """Lexicon as plain records, for the appendix of the thesis and for the results."""
    return [
        {
            "name": t.name,
            "status": str(t.status),
            "direction": t.direction,
            "max_distance": t.max_distance,
            "pattern": t.pattern.pattern,
            "restricted_to": ", ".join(
                part
                for part in (
                    "subtypes: " + "/".join(sorted(t.subtypes)) if t.subtypes else "",
                    "zones: " + "/".join(sorted(t.zones)) if t.zones else "",
                    {True: "review decisions", False: "first instance", None: ""}[t.review],
                )
                if part
            ),
            "note": t.note,
        }
        for t in TRIGGERS
    ]
