# Thesis outline

Version 0.1 (2026-11-27), draft for approval. Page counts are targets for the main text
(60–80 pages without appendices). Each chapter opens with a short introduction and closes
with conclusions that the next chapter builds on.

Objective: to increase the reliability of case-outcome and penalty assertions in a knowledge
graph built from a corpus of court decisions by determining their contextual status.

| Task | Content | Chapter |
|---|---|---|
| T1 | Analyse approaches to fact extraction from judicial acts and to assertion status detection | 1 |
| T2 | Develop a typology of assertion statuses and annotation guidelines that account for the instance level and the structure of the act | 2 |
| T3 | Build an annotated gold standard and measure inter-annotator agreement | 2 |
| T4 | Implement structural, contextual-rule, trainable and local-LLM methods | 3 |
| T5 | Compare the methods by quality, transferability to new regions and scalability | 4 |
| T6 | Apply the best method to the graph and measure the effect with internal metrics and domain scenarios | 5 |

| Research question / hypothesis | Where it is answered |
|---|---|
| RQ1, H1: precision gain for "imposed by this court" (CI of the difference excludes 0) | 4.3 |
| H2: on appellate rulings trainable methods outperform the structural heuristic | 4.3, 4.6 |
| RQ2, H3: macro-F1 drop on held-out regions is small | 4.6 |
| H4: lightweight methods process the full corpus on a laptop; the LLM only samples | 4.7 |
| RQ3: change of internal graph metrics | 5.2 |
| RQ4, H5: scenario answers closer to the gold standard after resolution | 5.3, 5.4 |

## Front matter

Title page, assignment and abstract are filled in ISU / my.itmo. CONTENTS, ABBREVIATIONS,
TERMS AND DEFINITIONS (from [glossary.md](glossary.md)).

## INTRODUCTION (4–5 pages)

Relevance; degree of development of the problem; research gap; objective and tasks;
object and subject of research; research questions and hypotheses; scientific novelty;
practical significance; methods; methodological and theoretical basis; statements for
defence; reliability of results; approbation (NIR paper, NIR defences, pre-defences);
personal contribution; structure of the thesis. The working scenario (case outcome and
penalty) is introduced here.

## 1 DOMAIN ANALYSIS AND RELATED WORK (14–16 pages)

1.1 Judicial acts in Russian criminal procedure: types of acts, instance levels and the
    structure of a verdict and of an appellate ruling
1.2 Knowledge graphs in the legal domain
1.3 Information extraction from court decisions
1.4 Rhetorical roles and segmentation of judicial texts
1.5 Assertion status and factuality: NegEx, ConText, i2b2 assertion classification,
    FactBank, PARC, negation and modality in legal texts
1.6 Transfer across regions, courts and domains
1.7 Comparison of approaches and the research gap (comparison table)
Conclusions of Chapter 1

## 2 TYPOLOGY OF ASSERTION STATUSES AND GOLD STANDARD DATASET (10–12 pages)

2.1 Sources of erroneous assertions in CourtGraph-RU (corpus composition by act type,
    position of assertions relative to the operative part)
2.2 Typology of assertion statuses and its justification (CPC RF structure, ConText,
    FactBank, PARC)
2.3 Annotation guidelines
2.4 Sampling design: strata by act type, assertion type and scenario
2.5 Development and test splits; held-out regions
2.6 Inter-annotator agreement
2.7 Descriptive statistics of the gold standard
Conclusions of Chapter 2

## 3 METHODS FOR DETERMINING ASSERTION STATUS (12–14 pages)

3.1 Formal problem statement
3.2 Baseline pipeline
3.3 Structural method: operative-part rule
3.4 Contextual rules
3.5 Trainable classifier
3.6 Local LLM without fine-tuning
3.7 Computational complexity of the methods
3.8 Implementation and reproducibility
Conclusions of Chapter 3

## 4 EXPERIMENTAL EVALUATION OF METHODS (14–16 pages)

4.1 Evaluation protocol
4.2 Metrics and statistical procedure (per-status P/R/F1, macro-F1, paired cluster
    bootstrap over documents, 95% CI)
4.3 Results on the test split (H1, H2)
4.4 Ablation study
4.5 Error analysis
4.6 Transferability: held-out regions, first instance and appellate acts separately (H3)
4.7 Scalability: time and memory on 10/25/50/100% of the corpus (H4)
4.8 Discussion of hypotheses H1–H4
Conclusions of Chapter 4

## 5 KNOWLEDGE GRAPH APPLICATION AND SCENARIO-BASED EVALUATION (8–10 pages)

5.1 Application of the selected method to CourtGraph-RU
5.2 Internal metrics before and after status resolution (RQ3)
5.3 Domain scenarios:
    (1) penalties for an article in a region;
    (2) share of verdicts upheld, modified or reversed on appeal;
    (3) share of acquittals, compared with official statistics of the Judicial Department;
    (4) final penalty according to an appellate ruling
5.4 Comparison of scenario answers with the gold standard (H5)
5.5 Limitations: acts of different instances in one case are not linked; the gold standard
    is a sample; positional heuristics are not manual annotation
Conclusions of Chapter 5

## CONCLUSION (2–3 pages)

Answers to tasks T1–T6 in order; how the statements for defence are proved; limitations;
future work.

## REFERENCES

At least 40 sources from the last five years; at least 50% from the VAK list and 25% indexed
in WoS/Scopus; state policy documents. Order of first citation.

## APPENDICES

APPENDIX A Annotation guidelines
APPENDIX B Anonymised examples of assertions with statuses
APPENDIX C Repository description and reproduction instructions
APPENDIX D Additional tables
