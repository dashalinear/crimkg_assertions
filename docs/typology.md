# Typology of assertion statuses

Version 0.2-pilot (2026-11-27). The typology is fixed as version 1.0 after the pilot
annotation; changes made after the pilot are listed at the end of this file. The code
counterpart is `src/crimkg_assertions/typology.py`.

## 1. What is classified

An **assertion** is an outcome or penalty assertion extracted by the baseline pipeline from
one court decision (see [glossary.md](glossary.md)). Its **status** answers one question:
*what is the relation of this outcome or penalty to the court decision from which it was
extracted?* Only one status is assigned to an assertion. The status does not judge whether
the court decided correctly and does not depend on what happened later in the case.

## 2. Statuses

| Label | Name | Definition | Typical Russian wording (marker phrases) | Legal basis |
|---|---|---|---|---|
| `IMPOSED` | imposed by this court | The court that issued the decision decides this outcome or imposes this penalty in the decision itself, including a new penalty imposed on review. | «признать виновным … назначить наказание»; «окончательно назначить»; «оправдать»; «уголовное дело прекратить»; in an appellate decision: «назначить … наказание в виде» after «приговор изменить» | CPC Art. 302, 306, 308; Art. 389.20(1) items 2, 3, 5, 6, 8, 9 |
| `UPHELD` | upheld on review | The outcome or penalty belongs to the decision under review and stays in force unchanged after the review. | «приговор … оставить без изменения»; the penalty retold in the introductory or descriptive part of an appellate decision that upholds the verdict | CPC Art. 389.20(1) item 1; Art. 389.28(3); Art. 401.14(1) item 1 |
| `MODIFIED_OR_REVERSED` | modified or reversed | The outcome or penalty belongs to the decision under review and no longer stands after the review: it is changed, excluded, or the decision is reversed. | «приговор изменить: смягчить наказание до …» (the old penalty); «исключить указание на назначение …»; «приговор отменить» | CPC Art. 389.20(1) items 2–9; Art. 389.15; Art. 401.14(1) items 2–6 |
| `EXECUTED_SENTENCE` | executed sentence | The outcome or penalty belongs to the verdict whose execution the current decision deals with: parole, replacement of the unserved part, revocation of a conditional conviction, set-off of time and similar matters. | «осужденного приговором от … к …, рассмотрев ходатайство об условно-досрочном освобождении»; «неотбытую часть наказания в виде исправительных работ заменить …» (the replaced penalty) | CPC Art. 396–399; CC Art. 74, 79, 80 |
| `PRIOR_CONVICTION` | prior conviction | The outcome or penalty comes from an earlier conviction of the same person in another case and is mentioned as part of the criminal record. | «ранее судим: … к лишению свободы на …»; «судимость не снята и не погашена»; «освобожден по отбытии наказания» | CC Art. 18, 86; CPC Art. 304 item 4 |
| `PARTY_POSITION` | party position | The outcome or penalty is requested, proposed or argued by a party or another participant of the proceedings. | «государственный обвинитель просил назначить»; «в апелляционной жалобе осужденный просит»; «защитник полагает», «в возражениях» | CPC Art. 292, 389.6, 389.28(3) item 6 |
| `STATUTORY_NORM` | statutory norm | The penalty or outcome is named as part of a legal norm or an explanation of the law, not as a decision about a person. | «санкция ч. 2 ст. 158 УК РФ предусматривает»; «наказание в виде … не назначается лицам …»; «в случае злостного уклонения … штраф заменяется» | CC Special Part sanctions; CC Art. 46–56 |
| `OTHER_PERSON` | other person | The outcome or penalty concerns a person who is not a defendant or convicted person in the current decision. Co-defendants tried in the same decision are **not** other persons. | «в отношении которого уголовное дело выделено в отдельное производство»; «свидетель … ранее судим» | — |
| `NEGATED` | negated | The text states that the penalty is not imposed or that the outcome does not take place. | «без ограничения свободы»; «без штрафа»; «оснований для назначения дополнительного наказания … не усматривает»; «не назначать» | CC Art. 45 (optional additional penalties) |
| `EXTRACTION_ERROR` | extraction error | The evidence span does not denote a criminal penalty or a case outcome. | «судебный штраф» (Art. 76.2, 104.4 CC; a measure, not a penalty); «административный штраф»; «ограничение свободы передвижения» | — |

`UNCLEAR` is an annotator label for an assertion whose status cannot be decided from the
decision text. It is resolved at adjudication and is never predicted by a method.

## 3. Decision tree

The questions are asked in this order; the first answer "yes" gives the status.

1. Does the span denote something other than a criminal penalty or a case outcome? → `EXTRACTION_ERROR`
2. Does the text say that this penalty is not imposed or this outcome does not take place? → `NEGATED`
3. Is the penalty named as part of a legal norm or an explanation of the law? → `STATUTORY_NORM`
4. Does it concern a person who is not a defendant or convicted person of this decision? → `OTHER_PERSON`
5. Is it requested, proposed or argued by a participant, not decided by the court? → `PARTY_POSITION`
6. Does it come from an earlier conviction in another case, as part of the criminal record? → `PRIOR_CONVICTION`
7. Does it belong to the verdict whose execution this decision deals with? → `EXECUTED_SENTENCE`
8. Does it belong to the decision under review, which is changed or reversed in that part? → `MODIFIED_OR_REVERSED`
9. Does it belong to the decision under review, which stays in force in that part? → `UPHELD`
10. Otherwise the court of this decision decides it. → `IMPOSED`

The order first removes what is not a fact about a person (1–3), then other persons and
other voices (4–5), then earlier decisions (6–9). It follows the order of ConText, where
negation is resolved before attribution, and of FactBank, where the source of a statement
is established before its factuality.

## 4. Relation to existing typologies

| Status | ConText (Harkema et al.) | FactBank (Saurí, Pustejovsky) | PARC (Pareti) |
|---|---|---|---|
| `IMPOSED` | affirmed, current, patient | CT+ by the author | — (not attributed) |
| `UPHELD`, `MODIFIED_OR_REVERSED` | historical | CT+ / CT− by an embedded source (the lower court) | attribution to the lower court |
| `EXECUTED_SENTENCE`, `PRIOR_CONVICTION` | historical | CT+ by an embedded source | attribution to an earlier decision |
| `PARTY_POSITION` | — | PR / PS by an embedded source | attribution with a source cue |
| `STATUTORY_NORM` | hypothetical | uncommitted (Uu) | — |
| `OTHER_PERSON` | experiencer: other | — | — |
| `NEGATED` | negated | CT− by the author | — |
| `EXTRACTION_ERROR` | — | — | — |

The new element of the typology is the review dimension (`UPHELD` vs
`MODIFIED_OR_REVERSED`) and the execution stage (`EXECUTED_SENTENCE`): their source is the
procedural structure of Russian criminal proceedings (Art. 389.20, 389.28, 396–399 CPC RF),
not the language of the sentence.

## 5. Auxiliary attributes

Annotated together with the status (columns of the annotation file):

| Column | Values | Used for |
|---|---|---|
| `part` | `INTRODUCTORY`, `DESCRIPTIVE`, `OPERATIVE`, `UNCLEAR` | evaluation of the structural heuristic |
| `value_correct` | `YES`, `NO`, `NA` | correctness of the extracted type and size, independent of the status |
| `final_penalty` | `YES`, `NO`, `NA` | for `IMPOSED` penalties: the final penalty after Art. 69, 70 CC (scenario 4) |
| `decision_type` | `VERDICT`, `ORDER`, `RULING`, `OTHER` | evaluation of the structural heuristic |
| `instance` | `FIRST`, `APPELLATE`, `CASSATION`, `SUPERVISORY`, `UNCLEAR` | evaluation of the structural heuristic; transfer by instance level |
| `review_outcome` | `UPHELD`, `MODIFIED`, `REVERSED`, `OTHER`, `NA` | scenario 2; document attribute, the same for all assertions of a decision |
| `comment` | free text | borderline cases, proposals for the typology |

## 6. Changes after the pilot

[[PENDING-GOLD: changes to the typology after the pilot annotation]]
