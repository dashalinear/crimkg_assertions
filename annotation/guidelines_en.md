# Annotation guidelines: status of outcome and penalty assertions

Version 0.2-pilot, revision 5, candidate for version 1.0 (2026-12-03). Typology: [docs/typology.md](../docs/typology.md).
All examples below are artificial. They were written for these guidelines, imitate the
wording of court decisions and contain no real names, courts or case details.

## 1. Task

Each row of the annotation file is one **assertion**: a case outcome or a penalty that the
extraction pipeline found in a court decision. The row shows the extracted value, the
evidence span (highlighted in the full text), about 700 characters before it and 400
after it, and a link to the full text of the decision.

For each row, fill in:

1. `status` — the relation of the assertion to *this* decision (Section 3);
2. `part` — the part of the decision that contains the span;
3. `value_correct` — whether the extracted type and size are correct;
4. `final_penalty` — for penalties with the status `IMPOSED` only;
5. `decision_type`, `instance`, `review_outcome` — attributes of the decision;
6. `comment` — anything unusual, in particular the reason for `UNCLEAR`.

Read the full text whenever the context window does not show who decides, requests or
mentions the outcome or penalty. Do not guess from the context window alone.

## 2. General principles

* **One decision, one point of view.** The status is always judged from the decision in
  which the span stands, not from the case as a whole. An acquittal reversed later by
  another court is still `IMPOSED` in the verdict that delivered it.
* **The span, not the sentence.** If one sentence names several penalties, each assertion
  gets its own status. In «назначить лишение свободы на 2 года без ограничения свободы»
  the imprisonment is `IMPOSED`, the restriction of freedom is `NEGATED`.
* **Who speaks.** If the penalty is retold from someone else's text (a lower court, a
  party, an earlier verdict), the status follows the source, not the verb of the retelling.
* **Content, not position.** The operative part usually holds imposed penalties, but
  not always; the descriptive part usually holds retold penalties, but not always. Decide
  from the content; the `part` column records the position separately.
* **When in doubt.** Use `UNCLEAR` and explain in `comment`. Do not use `UNCLEAR` for a
  merely difficult case that the rules below decide.

## 3. Decision tree

Ask the questions in this order and stop at the first "yes". The order settles cases in which
two answers are true at once. If the text does not show whether an answer is true, the order does
not help: use `UNCLEAR`, not the status that stands higher.

| Step | Question | Status |
|---|---|---|
| 1 | Is the span not a criminal penalty or a case outcome at all? | `EXTRACTION_ERROR` |
| 2 | Does the text say this penalty is not imposed or this outcome does not happen? | `NEGATED` |
| 3 | Is it part of a legal norm or an explanation of the law? | `STATUTORY_NORM` |
| 4 | Does it concern a person who is not a defendant or convicted person of this decision? | `OTHER_PERSON` |
| 5 | Is it requested, proposed or argued by a participant? | `PARTY_POSITION` |
| 6 | Does it come from an earlier conviction in another case (criminal record)? | `PRIOR_CONVICTION` |
| 7 | Does it belong to the verdict whose execution this decision deals with? | `EXECUTED_SENTENCE` |
| 8 | Does it belong to the decision under review, changed or reversed in this part? | `MODIFIED_OR_REVERSED` |
| 9 | Does it belong to the decision under review, left in force in this part? | `UPHELD` |
| 10 | Otherwise: this court decides it. | `IMPOSED` |

## 4. Statuses with examples

The statuses follow the order of the decision tree (Section 3). On the annotation page, keys
1–9 stand for steps 1–9 and key 0 for step 10.

### `EXTRACTION_ERROR`

The span is not a criminal penalty or a case outcome.

> «… прекратить уголовное дело с назначением меры уголовно-правового характера в виде
> **судебного штрафа**.» *(… terminate the case with a court fine as a measure under criminal
> law.)* — the court fine is not a penalty (Art. 104.4 CC RF); the termination itself, if
> extracted, is `IMPOSED`.

> «… привлечен к административной ответственности в виде **административного штрафа**.»

A wrong size (for example, 6 months read as 6 years) is **not** an extraction error: set
`value_correct = NO` and choose the status as usual.

### `NEGATED`

The text says the penalty is not imposed or the outcome does not take place.

> «… без **ограничения свободы**.» *(… without restriction of freedom.)*

> «Оснований для назначения дополнительного наказания в виде **штрафа** суд не находит.»
> *(The court finds no grounds for an additional fine.)*

### `STATUTORY_NORM`

A penalty named as part of a norm or an explanation of the law.

> «Санкция ч. 2 ст. 158 УК РФ предусматривает наказание в виде **принудительных работ**.»
> *(The sanction of Art. 158(2) CC RF provides for forced labour.)*

> «Разъяснить осужденному, что в случае злостного уклонения от уплаты **штрафа** он может
> быть заменен иным видом наказания.» *(Explain that the fine may be replaced if the
> convicted person maliciously evades payment.)*

### `OTHER_PERSON`

A person who is not a defendant or convicted person in this decision.

> «В., в отношении которого уголовное дело выделено в отдельное производство, осужден к
> **лишению свободы на 2 года**.» *(V., whose case was separated into separate proceedings,
> was sentenced to 2 years of imprisonment.)*

Co-defendants tried in the same decision are not other persons: their penalties are
`IMPOSED`, `UPHELD` and so on.

### `PARTY_POSITION`

A request, proposal or argument of a party or another participant.

> «Государственный обвинитель просил назначить подсудимому наказание в виде **лишения
> свободы на 4 года**.» *(The public prosecutor asked for 4 years of imprisonment.)*

> «В апелляционной жалобе осужденный просит заменить наказание на **штраф**.»
> *(In the appeal the convicted person asks to replace the penalty with a fine.)*

The court's own rejection of the request does not change the status of the requested
penalty. A penalty named inside an argument («считает 3 года лишения свободы чрезмерно
суровыми», *considers 3 years of imprisonment too severe*) is also `PARTY_POSITION`, although
it was really imposed: the party is speaking.

### `PRIOR_CONVICTION`

A conviction in another, earlier case, mentioned as part of the criminal record.

> «Б., ранее судимый: 12.03.2018 Энским городским судом по ч. 1 ст. 161 УК РФ к **лишению
> свободы на 1 год**, освобожден по отбытии наказания …»
> *(B., previously convicted on 12.03.2018 under Art. 161(1) CC RF to 1 year of
> imprisonment, released after serving the penalty …)*

If the earlier verdict is aggregated with the current one under Art. 70 CC, the earlier
penalty is still `PRIOR_CONVICTION`; the aggregated final penalty is `IMPOSED`.

### `EXECUTED_SENTENCE`

The penalty of the verdict being executed, in an order on execution matters (parole,
replacement of the unserved part, revocation of a conditional conviction, set-off).

> «Рассмотрев представление уголовно-исполнительной инспекции в отношении Б., осужденного
> приговором от 01.02.2020 к **исправительным работам** на срок 1 год, суд постановил:
> заменить неотбытую часть наказания лишением свободы на 2 месяца.»
> *(Considering the submission concerning B., sentenced to corrective labour for 1 year,
> the court ordered to replace the unserved part with imprisonment for 2 months.)* — the
> corrective labour is `EXECUTED_SENTENCE`; the 2 months of imprisonment are `IMPOSED`.

All cases of sentence execution are collected in Section 5.1.

### `MODIFIED_OR_REVERSED`

The penalty or outcome of the decision under review that no longer stands.

> «Приговор изменить: смягчить назначенное А. наказание в виде **лишения свободы на 3
> года** до 2 лет 6 месяцев.»
> *(The verdict is modified: the imprisonment of 3 years imposed on A. is reduced to 2
> years 6 months.)* — the 3 years are `MODIFIED_OR_REVERSED`, the 2 years 6 months
> are `IMPOSED`.

Also: everything retold from a verdict that is reversed in full; a penalty of the
reviewed verdict that the court «исключает». An excluded prior conviction stays
`PRIOR_CONVICTION`, because that step of the tree comes first.

### `UPHELD`

The penalty or outcome of the decision under review, which stays in force.

> «Приговором Энского районного суда А. осужден по ч. 2 ст. 228 УК РФ к **лишению свободы
> на 3 года** … Приговор оставить без изменения, апелляционную жалобу — без удовлетворения.»
> *(By the verdict of the district court A. was sentenced to 3 years of imprisonment … The
> verdict is upheld, the appeal is dismissed.)*

If the appellate court modifies the verdict in one respect only (for example, changes the
regime of the colony), penalties not affected by the change stay `UPHELD`.

### `IMPOSED`

The court of this decision decides the outcome or imposes the penalty.

> «Признать А. виновным в совершении преступления, предусмотренного п. «в» ч. 2 ст. 158
> УК РФ, и назначить ему наказание в виде **обязательных работ** на срок 300 часов.»
> *(Find A. guilty under Art. 158(2)(c) CC RF and impose compulsory labour of 300 hours.)*

Also `IMPOSED`: a new penalty imposed by an appellate court («приговор изменить, назначить
… **лишение свободы на 1 год**»); the penalty for each offence before aggregation; the final
penalty after Art. 69 or 70 CC; a conditional conviction (the penalty is imposed, its
execution is conditional; the `conditional` flag is checked through `value_correct`).

## 5. Borderline cases

| Case | Rule |
|---|---|
| Appellate decision retells the verdict and modifies only the regime of the colony | penalties: `UPHELD`; note in `comment` |
| Appellate decision reverses the verdict and delivers its own verdict | old penalties: `MODIFIED_OR_REVERSED`; new ones: `IMPOSED` |
| Cassation decision retells both the verdict and the appellate decision | follow the decision under review in cassation: the latest one; penalties of the verdict changed on appeal are `MODIFIED_OR_REVERSED` if the cassation court does not restore them |
| Execution of a sentence: parole, replacement, revocation of a conditional conviction | Section 5.1 |
| Convicted on one charge and acquitted on another in the same verdict | both outcomes: `IMPOSED`; `[частичное оправдание]` (partial acquittal) in `comment` |
| «Назначить наказание … условно с испытательным сроком» | `IMPOSED`; conditional execution does not change the status |
| Penalty in the court's reasoning: «суд считает необходимым назначить лишение свободы» | `IMPOSED` if it is the penalty that is then imposed; otherwise `UNCLEAR` with a comment |
| Several defendants, penalty of a co-defendant | the same status as for the defendant |
| The same penalty extracted twice (overlapping spans) | both rows get the same status; note «duplicate» in `comment` |
| Outcome "conviction" extracted from «обвинительный приговор» in an appellate ruling | the conviction of the lower court: `UPHELD` or `MODIFIED_OR_REVERSED` |
| Text is cut off or the operative part is missing | judge from the available text; if impossible, `UNCLEAR` |
| The review court repeats a penalty without changing its type or size («считать осуждённым к …») | `UPHELD`; if the offence is also requalified, the new penalty is `IMPOSED` |
| «Без ограничения свободы» in a verdict that is reversed | `NEGATED`: this step comes first |
| Another person convicted by the same reviewed verdict who did not appeal | as for the others, by the review outcome, not `OTHER_PERSON` |
| The text only says that the law allows or does not forbid the penalty for this person | `STATUTORY_NORM` |
| Convicted and at once released from the penalty under an amnesty | `IMPOSED`; `[амнистия]` (amnesty) in `comment` |
| A decision of another court is appended after the signature and contains the span | `UNCLEAR`; `[приписка]` (appended text) in `comment` |
| Two decisions follow one another in one file | fill in the fields for the decision that contains the span |
| A penalty or an outcome named in a quotation of the law | `STATUTORY_NORM`. Step 1 applies only if the span names no criminal penalty or outcome at all |
| «Орган, осуществляющий надзор за отбыванием наказания в виде **ограничения свободы**» (the supervising body) | `STATUTORY_NORM`: a formula of Art. 53 CC that does not state an imposition |

### 5.1. Execution of a sentence

This table takes precedence over the order of the tree: it decides between `EXECUTED_SENTENCE`
and `PRIOR_CONVICTION`.

| What the span contains | Status |
|---|---|
| The penalty of the verdict being executed, whether the request is granted or refused | `EXECUTED_SENTENCE` |
| The same penalty sent to actual serving when a conditional conviction is revoked | `EXECUTED_SENTENCE` |
| A verdict is brought into line with a new law (Art. 10 CC): the earlier penalty | `EXECUTED_SENTENCE` |
| A new penalty by which this court replaces the earlier one | `IMPOSED` |
| Review of such an order: the penalty of the executed verdict | `EXECUTED_SENTENCE` |
| Review of such an order: the penalty introduced by the order itself | `UPHELD` or `MODIFIED_OR_REVERSED` |
| A new verdict revokes an earlier conditional conviction (Art. 74, 70 CC): the earlier penalty | `PRIOR_CONVICTION` |

## 6. Auxiliary columns

* `part`: `INTRODUCTORY` up to «установил(а)»; `DESCRIPTIVE` from «установил(а)» to the
  operative-part marker («приговорил», «постановил», «определил(а)»); `OPERATIVE` after it.
  Use `UNCLEAR` if the markers are absent.
* `value_correct`: `YES` if the type and size of the penalty (term, amount, conditional
  flag) or the outcome type are extracted correctly, `NO` otherwise, `NA` for
  `EXTRACTION_ERROR`. Only what is shown is judged: a correct type shown without a term is `YES`.
* `final_penalty`: `YES` for the penalty to be served after aggregation, `NO` for the
  penalty of a single offence that is then aggregated, `NA` for all statuses other than
  `IMPOSED` and for outcomes.
* `decision_type`, `instance`: from the heading of the decision. A district court that reviews a
  verdict of a justice of the peace is `APPELLATE`. An abridged account of a decision is `OTHER`. A cassation ruling issued
  before 2013 is also `CASSATION`, although cassation was then the second instance; the code
  separates these decisions by date.
* `review_outcome`: for decisions issued on review, the outcome for the reviewed decision
  as a whole (`MODIFIED` if it is reversed in part and upheld in the rest); `NA` for
  first-instance decisions. Judge the operative part as a whole, not its first formula: «оставить
  без изменения, исключить ссылку на …» is `MODIFIED`.

## 7. Procedure

1. **Pilot** (150 assertions): the author annotates the pilot, records every case not
   covered by these rules in `comment`, and the guidelines and typology are revised
   (version 1.0). Pilot labels are not used for the final evaluation.
2. **Gold standard** (800 assertions): annotated by the author with guidelines 1.0. The
   annotation file does not show the strata, the heuristics or the predictions of any
   method.
3. **Second annotator** (150 assertions from the gold standard): annotated independently
   with the same guidelines, without access to the first annotation.
4. **Agreement**: Cohen's kappa on `status` (all labels) and on the binary task
   (`IMPOSED` vs other); confusion matrix of disagreements.
5. **Adjudication**: disagreements are discussed and resolved into one final label; the
   reason is recorded. The adjudicated label is the gold label. `UNCLEAR` labels are
   resolved in the same way or the assertion is excluded with a recorded reason.
