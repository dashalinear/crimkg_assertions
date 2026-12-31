# Thesis outline

Version 1.0 (2026-11-27), approved. Page counts are targets for the main text
(60–80 pages without appendices, ITMO requirements v4.0). Each chapter opens with a short
introduction and closes with conclusions that the next chapter builds on.

Headings below follow the ITMO rules: no full stop, no hyphenation, no abbreviations. Lines
marked *Content* are notes for the author and are not part of the headings.

Objective: to increase the reliability of case-outcome and penalty assertions in a knowledge
graph built from a corpus of court decisions by determining their contextual status.

| Task | Content | Chapter |
|---|---|---|
| T1 | Analyse approaches to fact extraction from court decisions and to assertion status detection | 1 |
| T2 | Develop a typology of assertion statuses and annotation guidelines that account for the instance level and the structure of the decision | 2 |
| T3 | Build an annotated gold standard and measure the agreement of its annotation | 2 |
| T4 | Implement structural, contextual-rule, trainable and local-LLM methods | 3 |
| T5 | Compare the methods by quality, transferability to new regions and scalability | 4 |
| T6 | Apply the best method to the graph and measure the effect with internal metrics and domain scenarios | 5 |

| Research question / hypothesis | Where it is tested |
|---|---|
| RQ1, H1: precision gain for the status "imposed by this court" over the baseline pipeline; the 95% CI of the difference excludes 0 | 4.3 |
| H2: on appellate decisions trainable methods outperform the structural method | 4.3, 4.6 |
| RQ2, H3: the drop of macro-F1 on held-out regions is small | 4.6 |
| H4: lightweight methods process the full corpus on a laptop; the local LLM processes samples only | 4.7 |
| RQ3: change of internal graph metrics | 5.2 |
| RQ4, H5: scenario answers are closer to the gold standard after contextual resolution | 5.4 |

Thresholds that make H1–H5 testable (what counts as a "small" drop, an acceptable
processing time, "closer") are fixed in Table 4.1 of the thesis before the test split is
used; they are proposals of Run A and await the author's approval.

## Front matter

Title page, assignment and abstract are filled in ISU / my.itmo. Then CONTENTS,
ABBREVIATIONS, TERMS AND DEFINITIONS (both built from [glossary.md](glossary.md)).

## INTRODUCTION (4–5 pages)

*Content:* relevance, with references to state policy documents (National AI Development
Strategy, Presidential Decree No. 490; Federal Law No. 262-FZ on access to information on
court activities; Federal Law No. 152-FZ on personal data; Concept of the information policy
of the judicial system for 2020–2030; current editions to be checked); degree of development
of the problem; research gap; problem being solved; objective and tasks; object and subject
of research; research questions and hypotheses; scientific novelty; practical significance;
research methods; methodological and theoretical basis; statements for defence; reliability
of results; approbation (paper accepted at IEEE SIBIRCON 2026, NIR defences, pre-defences);
personal contribution (including the role of the second annotator); structure of the thesis.
The working scenario (case outcome and penalty) is introduced here.

Draft wording for the author's decision:
object of research: case-outcome and penalty assertions extracted from Russian criminal court
decisions into a knowledge graph; subject of research: methods for contextual resolution of
assertion status and their effect on the graph.

## 1 DOMAIN ANALYSIS AND RELATED WORK (14–16 pages)

1.1 Court decisions in Russian criminal procedure
    *Content:* verdicts, court rulings and court orders; instance levels; structure of a
    verdict (Art. 304–308 CPC RF) and of an appellate decision (Art. 389.20, 389.28)
1.2 Knowledge graphs in the legal domain
1.3 Information extraction from court decisions
    *Content:* international and Russian-language work; rule-based, encoder-based and
    large-language-model-based extraction
1.4 Rhetorical roles and segmentation of judicial texts
1.5 Assertion status and factuality detection
    *Content:* NegEx, ConText, i2b2 assertion classification, FactBank, PARC; negation and
    modality in legal texts; large language models for assertion classification
1.6 Transfer across regions, courts and domains
1.7 Comparison of approaches and the research gap
    *Content:* comparison table of approaches
Conclusions of Chapter 1

## 2 TYPOLOGY OF ASSERTION STATUSES AND GOLD STANDARD DATASET (10–12 pages)

2.1 Corpus and knowledge graph snapshot
    *Content:* sources, regions, courts, types of decisions; graph schema and statistics of
    the snapshot of 2026-11-03; personal data protection and local processing
2.2 Sources of erroneous assertions
    *Content:* corpus composition by type of decision; position of assertions relative to the
    operative part; motivation of the typology
2.3 Typology of assertion statuses and its justification
    *Content:* structure of decisions under the CPC RF; ConText, FactBank, PARC
2.4 Annotation guidelines and pilot annotation
    *Content:* pilot set of 100–150 assertions and the revisions it caused
2.5 Sampling design
    *Content:* strata by type of decision, assertion type and scenario
2.6 Development and test splits and held-out regions
2.7 Agreement of repeated annotation
2.8 Descriptive statistics of the gold standard
Conclusions of Chapter 2

## 3 METHODS FOR DETERMINING ASSERTION STATUS (12–14 pages)

*Content of each method section:* idea, features or input, justification of the choice,
computational complexity.

3.1 Formal problem statement
3.2 Baseline pipeline
3.3 Structural method based on the operative part
3.4 Contextual rules
3.5 Trainable classifier
    *Content:* choice of the encoder model, fine-tuning procedure
3.6 Local large language model without fine-tuning
    *Content:* choice of the model, prompt design, output parsing
3.7 Implementation and reproducibility
Conclusions of Chapter 3

## 4 EXPERIMENTAL EVALUATION OF METHODS (14–16 pages)

4.1 Evaluation protocol
    *Content:* the test split is used once, after all methods are frozen; thresholds for
    the hypotheses
4.2 Metrics and statistical procedure
    *Content:* per-status precision, recall and F1, macro-F1, recall of the status "imposed by
    this court" alongside its precision; paired cluster bootstrap over documents, 95% CI
4.3 Results on the test split
    *Content:* H1, H2
4.4 Ablation study
4.5 Error analysis
4.6 Transferability to held-out regions and instance levels
    *Content:* H3; first-instance and appellate decisions separately
4.7 Scalability
    *Content:* H4; time and memory on 10, 25, 50 and 100% of the corpus
4.8 Discussion of hypotheses and threats to validity
    *Content:* H1–H4; comparison with published results of analogous methods where the
    tasks are comparable
4.9 Selection of the method for the knowledge graph
    *Content:* criteria: quality, transferability, scalability; justification of the choice
Conclusions of Chapter 4

## 5 KNOWLEDGE GRAPH APPLICATION AND SCENARIO-BASED EVALUATION (8–10 pages)

5.1 Application of the selected method to the knowledge graph
5.2 Internal metrics before and after contextual resolution
    *Content:* RQ3; share of correct assertions, number of penalties per case
5.3 Domain scenarios
    *Content:* choice of scenarios and their relevance for judges and lawyers;
    (1) penalties for an article of the Criminal Code in a region;
    (2) share of verdicts upheld, modified or reversed on appeal;
    (3) share of acquittals, compared with official statistics of the Judicial Department
        at the Supreme Court of the Russian Federation;
    (4) final penalty according to an appellate decision
5.4 Comparison of scenario answers with the gold standard
    *Content:* RQ4, H5
5.5 Refinement of other graph values
    *Content:* manual check of the refinement rules; accepted and rejected rules; terms,
    provisions and locations before and after
5.6 Limitations
    *Content:* decisions of different instances in one case are not linked; the gold
    standard is a sample; positional heuristics are not manual annotation
Conclusions of Chapter 5

## CONCLUSION (2–3 pages)

*Content:* answers to tasks T1–T6 in order; answers to RQ1–RQ4 and the outcome of H1–H5; how
the statements for defence are proved; limitations; future work.

## REFERENCES

*Content:* at least 40 scientific sources from the last five years; at least 50% from the VAK
list and at least 25% indexed in WoS/Scopus; state policy documents. Numbered in order of
first citation.

## Appendices

APPENDIX A Annotation guidelines
APPENDIX B Anonymised examples of assertions with statuses
APPENDIX C Trigger lexicon of the contextual rules and prompt templates of the local model
APPENDIX D Repository description and reproduction instructions
APPENDIX E Additional tables

## Volume check

| Part | Pages |
|---|---|
| Introduction | 4–5 |
| Chapter 1 | 14–16 |
| Chapter 2 | 10–12 |
| Chapter 3 | 12–14 |
| Chapter 4 | 14–16 |
| Chapter 5 | 8–10 |
| Conclusion | 2–3 |
| **Main text** | **64–76** |
| Contents, abbreviations, terms | about 4 |
| References (40+ sources) | about 5 |

If the 60–80 page limit includes the contents, the lists and the references, the main text
has to stay near the lower bounds [TODO: check against ITMO requirements v4.0].
