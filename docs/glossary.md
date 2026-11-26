# Glossary

Fixed terminology for the thesis, the paper, the code and the documentation. One term
denotes one concept; a term is not replaced by a synonym anywhere in the text. Russian
equivalents are given for terms of Russian criminal procedure.

Version 0.1 (2026-11-27), draft for approval. Status labels in Section 4 are working names;
the typology is fixed at Stage 1.

## 1. Judicial acts and their structure

| Term | Russian | Definition |
|---|---|---|
| judicial act | судебный акт | Any procedural decision of a court issued in a criminal case and present in the corpus as one document. |
| verdict | приговор | Judicial act deciding on guilt and punishment (Art. 5(28), Art. 296 CPC RF). Issued by a first-instance court and, in exceptional cases, by an appellate court (appellate verdict, Art. 389.20 CPC RF). |
| court order | постановление | Judicial act other than a verdict issued by a single judge or by a presidium (Art. 5(25) CPC RF), including termination of a case and appellate review by a single judge. |
| court ruling | определение | Judicial act other than a verdict issued by a collegial court (Art. 5(23) CPC RF), including appellate review by a panel. |
| first-instance verdict | приговор суда первой инстанции | Verdict of the court that heard the case on the merits. |
| appellate ruling | апелляционное определение / апелляционное постановление | Court ruling or court order of an appellate court that reviews a first-instance decision (Ch. 45.1 CPC RF). Used as the umbrella term for both forms. |
| cassation ruling | кассационное определение / постановление | Judicial act of a cassation court (Ch. 47.1 CPC RF). |
| instance level | инстанция | First instance, appellate instance or cassation instance of the court that issued the judicial act. |
| introductory part | вводная часть | Part of the act with the court, the composition of the bench, the participants and the charge. |
| descriptive-motivational part | описательно-мотивировочная часть | Part of the act with the facts established by the court, the evidence, the positions of the parties and the reasoning. |
| operative part | резолютивная часть | Part of the act that states the decision of the court; it starts with a marker such as «приговорил», «постановил» or «определил». |
| operative-part marker | маркер резолютивной части | Word or phrase that opens the operative part. |
| lower court | нижестоящий суд | Court whose decision is reviewed in an appellate or cassation act. |

## 2. Criminal-law content

| Term | Russian | Definition |
|---|---|---|
| case outcome | исход дела | Result of the case at the level of the decision: conviction, acquittal, termination of the case, return of the case to the prosecutor. |
| conviction | обвинительный приговор | Outcome in which the defendant is found guilty. |
| acquittal | оправдательный приговор | Outcome in which the defendant is acquitted. |
| termination | прекращение уголовного дела | Outcome in which the case or the prosecution is terminated. |
| return to the prosecutor | возвращение дела прокурору | Outcome under Art. 237 CPC RF. |
| penalty | наказание | Criminal punishment of a specific type and size (imprisonment, fine, compulsory labour, correctional labour, restriction of freedom and others). The word "sentence" is not used for this concept in the text to avoid confusion with a sentence of the text; the graph node label `Sentence` is cited as a code identifier only. |
| penalty type | вид наказания | Category of a penalty according to Art. 44 CC RF. |
| suspended sentence | условное осуждение | Conditional non-execution of a penalty under Art. 73 CC RF. Fixed legal idiom, kept as is. |
| prior conviction | судимость | Earlier conviction of the defendant mentioned in the current act. |
| sanction | санкция статьи | Range of penalties provided by an article of the Criminal Code. |
| party position | позиция стороны | Request or argument of the prosecution or the defence, for example a penalty requested by the prosecutor or an appeal argument. |
| article of the Criminal Code | статья УК РФ | Legal qualification of the offence; in the graph it comes from court metadata (`case_types`). |

## 3. Knowledge graph and extraction

| Term | Definition |
|---|---|
| knowledge graph | Labelled property graph whose nodes represent cases, persons, participations, legal provisions, outcomes and penalties, and whose relationships connect them. |
| CrimKG-RU | The knowledge graph built from the corpus; snapshot of 2026-11-03 is used throughout. Earlier working materials and source code comments call it LegalGraph-RU or CourtGraph-RU; these names denote the same graph and are not used in the text. |
| baseline pipeline | The existing extraction pipeline that populated CrimKG-RU (rule-based patterns and named entity recognition), used without changes as the reference method. |
| assertion | A statement stored in the knowledge graph that a case has a given outcome or penalty, together with its evidence span. In this thesis "assertion" always refers to an outcome assertion or a penalty assertion. |
| outcome assertion | Assertion linking a case to a case outcome (graph relationship `HAS_OUTCOME`). |
| penalty assertion | Assertion linking a case to a penalty (graph relationship `HAS_SENTENCE`). |
| evidence span | Fragment of the text from which the assertion was extracted, given by character offsets. |
| context window | Text around the evidence span that a method may use to determine the assertion status. |
| provenance | Metadata of an assertion: evidence span, offsets, extractor name and version, confidence, source file. |
| assertion status | Relation of an assertion to the current judicial act: whether the outcome or penalty is decided by the court that issued the act, or only mentioned in it (see Section 4). |
| contextual resolution | Assignment of an assertion status to an extracted assertion from its textual and structural context. |
| main assertion | Assertion with the status "imposed by this court"; it is the assertion that scenario queries should count. |

## 4. Assertion statuses (working names, fixed at Stage 1)

| Label | Working name | Short definition |
|---|---|---|
| `IMPOSED` | imposed by this court | The court that issued the act decides the outcome or imposes the penalty. |
| `UPHELD` | upheld on review | The act leaves a lower-court decision unchanged; the assertion repeats that decision. |
| `MODIFIED_OR_REVERSED` | modified or reversed | The act changes or cancels a lower-court decision; the assertion describes the changed or cancelled decision. |
| `PARTY_POSITION` | party position | The outcome or penalty is requested or argued by a party. |
| `PRIOR_CONVICTION` | prior conviction | The assertion describes an earlier conviction of the defendant. |
| `STATUTORY_NORM` | statutory norm | The assertion repeats the sanction of an article or another legal norm. |
| `OTHER_PERSON` | other person | The outcome or penalty concerns a person other than the defendant of the current act, for example a co-defendant in a separate case. |
| `EXTRACTION_ERROR` | extraction error | The span does not express an outcome or penalty, or the type or size is extracted incorrectly. |

## 5. Methods

| Term | Definition |
|---|---|
| structural method | Method that determines the status from the position of the evidence span relative to the parts of the act (for example, the operative-part rule). |
| operative-part rule | Structural method: an assertion is "imposed by this court" if its evidence span lies in the operative part. |
| contextual rules | Method based on trigger phrases and their scopes in the context window, following the ConText algorithm. |
| trigger phrase | Phrase that signals a status, for example «государственный обвинитель просил» (party position) or «ранее судим» (prior conviction). |
| trainable classifier | Encoder model fine-tuned on annotated assertions to predict the status. |
| local LLM | Open-weight large language model run on the local machine without fine-tuning, prompted to predict the status. |

## 6. Data and evaluation

| Term | Definition |
|---|---|
| pilot set | First 100–150 annotated assertions used to refine the typology and the guidelines. |
| gold standard | Main annotated set of 600–800 assertions used for evaluation. |
| annotation guidelines | Written rules for assigning assertion statuses. |
| development split / test split | Parts of the gold standard used for building methods and for final evaluation; split by case so that one case never appears in both. |
| held-out regions | Court regions excluded from development and used only to measure transferability. |
| inter-annotator agreement | Agreement between two annotators on the same assertions, measured with Cohen's kappa. |
| transferability | Change in quality of a method on held-out regions and on another instance level. |
| scalability | Processing time and memory of a method as a function of corpus size. |
| internal evaluation | Evaluation of the graph by its own statistics: share of correct assertions, number of penalties per case and similar indicators, before and after status resolution. |
| scenario-based evaluation | Evaluation of answers to domain questions computed from the graph, compared with answers derived from the gold standard and with official judicial statistics. |
| scenario | Domain question used in scenario-based evaluation, for example the distribution of penalties for an article in a region. |
| cluster bootstrap | Bootstrap resampling of documents rather than assertions, used to compute confidence intervals that respect the dependence of assertions within one document. |

## Abbreviations

| Abbreviation | Expansion |
|---|---|
| CC RF | Criminal Code of the Russian Federation (УК РФ) |
| CPC RF | Criminal Procedure Code of the Russian Federation (УПК РФ) |
| CI | confidence interval |
| CPU | central processing unit |
| F1 | harmonic mean of precision and recall |
| KG | knowledge graph |
| LLM | large language model |
| NER | named entity recognition |
| P / R | precision / recall |
| RQ | research question |
| H1–H5 | hypotheses of the study |
