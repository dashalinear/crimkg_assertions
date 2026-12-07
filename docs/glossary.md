# Glossary

Fixed terminology for the thesis, the paper, the code and the documentation. One term
denotes one concept; a term is not replaced by a synonym anywhere in the text. Russian
equivalents are given for terms of Russian criminal procedure; article references are to the
current edition of the CPC RF and the CC RF.

Version 1.1 (2026-11-27). Version 1.0 was approved by the author; 1.1 replaces the working status labels of Section 4 with typology 0.2-pilot and adds Section 4a;
the typology is fixed at Stage 1.

## 1. Court decisions and their structure

| Term | Russian | Definition |
|---|---|---|
| court decision | судебное решение | Verdict, court ruling or court order issued in a criminal case (Art. 5(53.1) CPC RF). One court decision is one document of the corpus. The thesis title uses this term; the synonym "judicial act" is not used. |
| verdict | приговор | Court decision on the guilt or innocence of the defendant and on the penalty or release from it, issued by a court of first or appellate instance (Art. 5(28) CPC RF). |
| court ruling | определение | Court decision other than a verdict and a cassation ruling issued collegially by a court of first, appellate or cassation instance (Art. 5(23) CPC RF). |
| court order | постановление | Court decision other than a verdict issued by a single judge, or a decision of a court presidium on review of a final court decision (Art. 5(25) CPC RF). |
| instance level | инстанция | First, appellate or cassation instance of the court that issued the court decision. |
| first-instance decision | решение суда первой инстанции | Court decision of the court that hears the case on the merits: a verdict or a court order, for example on termination of the case. |
| first-instance verdict | приговор суда первой инстанции | Verdict of the court of first instance. |
| appellate decision | апелляционные приговор, определение, постановление | Court decision of an appellate court reviewing a first-instance decision (Ch. 45.1, Art. 389.28 CPC RF): an appellate ruling, an appellate order or an appellate verdict. |
| cassation decision | кассационное определение, постановление | Court decision of a cassation court (Ch. 47.1 CPC RF). |
| lower court | нижестоящий суд | Court whose decision is reviewed in an appellate or cassation decision. |
| appellate review outcome | решение суда апелляционной инстанции | Result of appellate review under Art. 389.20 CPC RF: the decision is upheld, modified, or reversed (with a new verdict, remand or termination). |
| introductory part | вводная часть | Part of a verdict with the court, the bench, the participants and the charge (Art. 304 CPC RF); appellate decisions have an analogous part. |
| descriptive-motivational part | описательно-мотивировочная часть | Part with the facts established by the court, the evidence, the positions of the parties and the reasoning (Art. 305, 307 CPC RF). |
| operative part | резолютивная часть | Part that states the decision of the court (Art. 306, 308 CPC RF). |
| operative-part marker | маркер резолютивной части | Word that opens the operative part, for example «приговорил», «постановил», «определила». |

## 2. Criminal-law content

| Term | Russian | Definition |
|---|---|---|
| case | уголовное дело | Criminal case, which may pass through several instance levels and produce several court decisions. |
| case outcome | исход дела | Result stated in a court decision for the case: conviction, acquittal, termination of the case, return of the case to the prosecutor. |
| conviction | обвинительный приговор | Outcome in which the defendant is found guilty (Art. 302 CPC RF). |
| acquittal | оправдательный приговор | Outcome in which the defendant is found not guilty (Art. 302 CPC RF). |
| termination | прекращение уголовного дела | Outcome in which the case or the criminal prosecution is terminated. |
| return to the prosecutor | возвращение дела прокурору | Outcome under Art. 237 CPC RF. |
| penalty | наказание | Criminal punishment of a specific type and size (imprisonment, fine, compulsory labour, correctional labour, restriction of freedom and others). The word "sentence" is not used for this concept, to avoid confusion with a sentence of the text; the graph node label `Sentence` is cited only as a code identifier. |
| penalty type | вид наказания | Category of a penalty according to Art. 44 CC RF. |
| conditional conviction | условное осуждение | Conditional non-execution of a penalty under Art. 73 CC RF. Used instead of "suspended sentence" for the reason given under "penalty". |
| prior conviction | судимость | Earlier conviction of the defendant mentioned in the current court decision. |
| sanction | санкция статьи | Range of penalties provided by an article of the Criminal Code. |
| party position | позиция стороны | Request or argument of the prosecution or the defence, for example a penalty requested by the prosecutor or an argument of an appeal. |
| article of the Criminal Code | статья УК РФ | Legal qualification of the offence; in the graph it comes from court metadata (`case_types`), not from the text. |

## 3. Knowledge graph and extraction

| Term | Definition |
|---|---|
| knowledge graph | Graph-structured representation of entities and the relations between them, here a labelled property graph stored in Neo4j. |
| CrimKG-RU | The knowledge graph built from the corpus; the snapshot of 2026-11-03 is used throughout. Earlier working materials and source code comments call it LegalGraph-RU or CourtGraph-RU; these names denote the same graph and are not used in the text. |
| Case node | Graph node that represents one court decision. Decisions of different instance levels in one case are separate Case nodes and are not linked. "Per case" in graph metrics means per Case node. |
| baseline pipeline | The existing extraction pipeline that populated CrimKG-RU; outcomes and penalties are extracted with rule-based patterns. Used without changes as the reference method. |
| assertion | Statement stored in the knowledge graph that a court decision has a given case outcome or penalty, together with its evidence span. In this thesis "assertion" always means an outcome assertion or a penalty assertion. |
| outcome assertion | Assertion linking a Case node to a case outcome (graph relationship `HAS_OUTCOME`). |
| penalty assertion | Assertion linking a Case node to a penalty (graph relationship `HAS_SENTENCE`). |
| evidence span | Fragment of the text from which the assertion was extracted, given by character offsets. |
| context window | Text around the evidence span that a method may use to determine the assertion status. |
| provenance | Metadata of an assertion: evidence span, offsets, extractor name and version, confidence, source file. |
| assertion status | Relation of an assertion to the court decision it was extracted from: whether the court that issued the decision decides the outcome or imposes the penalty, or the outcome or penalty is only mentioned (see Section 4). |
| contextual resolution | Assignment of an assertion status to an extracted assertion on the basis of its textual and structural context. |
| main assertion | Assertion with the status `IMPOSED`; after contextual resolution only main assertions are counted by scenario queries. |

## 4. Assertion statuses (typology version 0.2-pilot, fixed as 1.0 after the pilot)

Full definitions, marker phrases and the decision tree: [typology.md](typology.md).

| Label | Name | Short definition |
|---|---|---|
| `IMPOSED` | imposed by this court | The court that issued the decision decides the outcome or imposes the penalty, including a new penalty imposed on review. |
| `UPHELD` | upheld on review | The outcome or penalty of the decision under review, which stays in force. |
| `MODIFIED_OR_REVERSED` | modified or reversed | The outcome or penalty of the decision under review, which is changed, excluded or reversed. |
| `EXECUTED_SENTENCE` | executed sentence | The outcome or penalty of the verdict whose execution the current decision deals with. |
| `PRIOR_CONVICTION` | prior conviction | An earlier conviction of the same person in another case, mentioned as part of the criminal record. |
| `PARTY_POSITION` | party position | The outcome or penalty is requested, proposed or argued by a participant of the proceedings. |
| `STATUTORY_NORM` | statutory norm | The penalty or outcome is named as part of a legal norm or an explanation of the law. |
| `OTHER_PERSON` | other person | The outcome or penalty concerns a person who is not a defendant or convicted person in the current decision. Co-defendants tried in the same decision are not other persons. |
| `NEGATED` | negated | The text states that the penalty is not imposed or that the outcome does not take place. |
| `EXTRACTION_ERROR` | extraction error | The span does not denote a criminal penalty or a case outcome. A wrong type or size of a correctly identified penalty is recorded separately (`value_correct`). |
| `UNCLEAR` | unclear | Annotator label only, resolved at adjudication. |

## 4a. Types of penalties and outcomes (Art. 44 CC RF)

| Code identifier | Term | Russian |
|---|---|---|
| `IMPRISONMENT` | imprisonment (deprivation of liberty for a fixed term) | лишение свободы на определённый срок |
| `FINE` | fine | штраф |
| `CORRECTIONAL_LABOR` | correctional labour | исправительные работы |
| `COMPULSORY_LABOR` | compulsory labour | обязательные работы |
| `RESTRICTION_OF_FREEDOM` | restriction of freedom | ограничение свободы |
| — | forced labour (not extracted by the baseline) | принудительные работы |
| — | court fine (a measure under criminal law, not a penalty, Art. 104.4 CC RF) | судебный штраф |
| `CONVICTION`, `ACQUITTAL`, `TERMINATION`, `RETURN_TO_PROSECUTOR` | conviction, acquittal, termination, return to the prosecutor | see Section 2 |

## 5. Methods

| Term | Definition |
|---|---|
| structural method | Method that determines the status from the position of the evidence span relative to the parts of the court decision. |
| operative-part rule | Structural method: an assertion is `IMPOSED` if its evidence span lies in the operative part. |
| contextual rules | Method based on trigger phrases and their scopes in the context window, following the ConText algorithm. |
| trigger phrase | Phrase that signals a status, for example «государственный обвинитель просил» (party position) or «ранее судим» (prior conviction). |
| trainable classifier | Encoder model fine-tuned on annotated assertions to predict the status. |
| local LLM | Open-weight large language model run on the local machine without fine-tuning and prompted to predict the status. |
| ablation study | Evaluation of a method with one component removed, to measure the contribution of that component. |

## 6. Data and evaluation

| Term | Definition |
|---|---|
| pilot set | First 100–150 annotated assertions used to refine the typology and the guidelines. |
| gold standard | Main annotated set of 600–800 assertions used for evaluation. |
| annotation guidelines | Written rules for assigning assertion statuses. |
| stratified sample | Sample drawn separately within strata (type of decision, assertion type, scenario) with known inclusion probabilities. |
| development split / test split | Parts of the gold standard used for building methods and for the final evaluation; split by Case node, so that the assertions of one court decision never appear in both. |
| held-out regions | Court regions excluded from development and used only to measure transferability. |
| inter-annotator agreement | Agreement between two annotators on the same assertions, measured with Cohen's kappa. |
| intra-annotator agreement | Agreement between two annotations of the same assertions by one annotator, made at an interval and without access to the first labels; measured with Cohen's kappa. |
| adjudication | Resolution of disagreements between annotators into one final label. |
| precision / recall / F1 | Share of predicted assertions of a status that are correct / share of true assertions of a status that are found / harmonic mean of the two. |
| macro-F1 | Unweighted mean of F1 over statuses. |
| cluster bootstrap | Bootstrap resampling of documents rather than assertions, used to compute confidence intervals that respect the dependence of assertions within one court decision. |
| transferability | Change in quality of a method on held-out regions and on another instance level. |
| scalability | Processing time and memory of a method as a function of corpus size. |
| internal evaluation | Evaluation of the graph by its own statistics, such as the share of correct assertions and the number of penalties per Case node, before and after contextual resolution. |
| scenario-based evaluation | Evaluation of answers to domain questions computed from the graph, compared with answers derived from the gold standard and with official judicial statistics. |
| scenario | Domain question used in scenario-based evaluation, for example the distribution of penalties for an article of the Criminal Code in a region. |
| official judicial statistics | Statistics published by the Judicial Department at the Supreme Court of the Russian Federation. |

## Abbreviations

| Abbreviation | Expansion |
|---|---|
| CC RF | Criminal Code of the Russian Federation (УК РФ) |
| CI | confidence interval |
| CPC RF | Criminal Procedure Code of the Russian Federation (УПК РФ) |
| CPU | central processing unit |
| F1 | harmonic mean of precision and recall |
| H1–H5 | hypotheses of the study |
| KG | knowledge graph |
| LLM | large language model |
| NER | named entity recognition |
| RQ | research question |
