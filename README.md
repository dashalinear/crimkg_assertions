# Contextual Resolution of Extracted Assertions in a Court-Decision Knowledge Graph

Code and documentation for the master's thesis *Investigation of Methods for Contextual
Resolution of Extracted Assertions and Evaluation of Their Effectiveness Based on a Knowledge
Graph for Structuring a Corpus of Court Decisions* (ITMO University, programme "Big Data and
Machine Learning", 2027).

Author: Daria Ryzhikova. Supervisor: Sergey V. Kovalchuk.

## Status

| Part | Status |
|---|---|
| Typology of assertion statuses, annotation guidelines | done |
| Gold standard (800 assertions) | done |
| Repeated annotation (150 assertions), agreement | done |
| Methods: baseline, operative-part rule, contextual rules, rubert-tiny2 classifier, local LLM | done |
| Evaluation on the gold standard | done, see [Results](#results) |
| Corpus statistics, status distribution, scenarios, scalability | done (`results/`) |

## Problem

CrimKG-RU is a Neo4j knowledge graph built from a corpus of Russian criminal court
decisions. Its extraction pipeline turns every textual mention of a case outcome or a
penalty into a graph assertion without checking the context in which it occurs. A penalty
quoted from the first-instance verdict inside an appellate decision, a penalty requested by
the prosecutor, a prior conviction of the defendant, the sanction of a Criminal Code
article or a negated penalty («без ограничения свободы») are all stored as if the court had
imposed them in the current decision.

The thesis studies **contextual resolution**: assigning each extracted outcome or penalty
assertion a status that describes its relation to the court decision it was extracted from.
The ten statuses are defined in [docs/typology.md](docs/typology.md); terms are fixed in
[docs/glossary.md](docs/glossary.md).

### Research questions

- **RQ1.** How much does contextual resolution improve the precision of assertions with
  the status "imposed by this court" compared with the baseline pipeline?
- **RQ2.** How well do the methods transfer to court regions and instance levels not seen
  during development?
- **RQ3.** How do internal graph metrics change after contextual resolution?
- **RQ4.** Do answers to domain scenarios computed from the graph move closer to the gold
  standard after contextual resolution?

### Methods under comparison

| Method | Idea | Module |
|---|---|---|
| Baseline pipeline | Assertions as produced by the existing extractor; all are main | `baseline/pipeline.py`, `methods/simple.py` |
| Operative-part rule | An assertion is main if its span lies in the operative part | `structure.py`, `methods/simple.py` |
| Contextual rules | ConText-style triggers with scopes, termination terms and structural defaults | `methods/lexicon.py`, `methods/context_rules.py` |
| Trainable classifier | `cointegrated/rubert-tiny2` fine-tuned with span markers and a structural prefix | `methods/encoder.py` |
| Local LLM | Open-weight model run locally without fine-tuning (zero-shot prompt) | `methods/llm.py` |

All methods run on a CPU-only laptop (8 cores, 16 GB RAM).

## Results

Gold standard of 800 assertions annotated by the author: development 400, test 200, held-out regions 200. P, R and F1 refer to the status "imposed by this court"; macro-F1 is computed over five status groups. Confidence intervals and ablations are in [results/20261207_evaluation_gold_v1_v4.md](results/20261207_evaluation_gold_v1_v4.md).

**Test**

| Method | P | R | F1 | macro-F1 (5 groups) |
|---|---|---|---|---|
| Baseline pipeline | 0.255 | 1.000 | 0.406 | binary |
| Operative-part rule | 0.740 | 0.725 | 0.733 | binary |
| Contextual rules | 0.973 | 0.706 | 0.818 | 0.778 |
| rubert-tiny2 classifier | 0.900 | 0.882 | 0.891 | 0.825 |
| Local LLM (zero-shot) | 0.333 | 1.000 | 0.500 | 0.369 |

**Held-out regions**

| Method | P | R | F1 | macro-F1 (5 groups) |
|---|---|---|---|---|
| Baseline pipeline | 0.210 | 1.000 | 0.347 | binary |
| Operative-part rule | 0.642 | 0.810 | 0.716 | binary |
| Contextual rules | 0.943 | 0.786 | 0.857 | 0.785 |
| rubert-tiny2 classifier | 0.875 | 0.833 | 0.854 | 0.834 |
| Local LLM (zero-shot) | 0.300 | 1.000 | 0.462 | 0.357 |

**Annotation agreement**

150 assertions were annotated a second time by the same annotator without access to the first labels (intra-annotator agreement, [results/20261227_agreement_v1.json](results/20261227_agreement_v1.json)).

| Labels | Cohen's kappa [95% CI] | Observed agreement |
|---|---|---|
| Individual statuses | 0.714 [0.636, 0.787] | 0.760 |
| Status groups | 0.752 [0.676, 0.824] | 0.807 |
| Imposed vs other | 0.841 [0.726, 0.937] | 0.947 |

All 12 assertions marked UNCLEAR in the repeated pass had a different first label; 11 of them were judged from the text fragment without the full act.

Note on the classifier: the number of epochs is selected by cross-validation on the development pool only. The grid of epochs was extended after the first evaluation on the test pool; the earlier reports are kept in `results/`.

## Repository layout

```
src/crimkg_assertions/
  baseline/pipeline.py      Outcome and penalty extraction of the baseline pipeline
  structure.py, textutil.py Structure of a decision: type, instance, parts, review outcome
  corpus.py, assertions.py  Streaming corpus reader; assertions of one decision
  typology.py               Statuses, decision order, annotation schema
  methods/                  Status resolution methods
  annotation/               Sampling, development/test/held-out pools, repeated annotation
  evaluation/               Metrics, cluster bootstrap, agreement, gold-standard handling
  refine/                   Rules that re-read penalties, stages, locations and provisions
  review/                   Pages and metrics of the manual checks: triples, retrieval, entities
  experiments/              Prediction, evaluation, corpus resolution, scenarios, scalability
  graph/                    Read-only Neo4j access and internal graph metrics
  corpus_stats.py           Aggregate statistics of the corpus
scripts/                    Reference list, sampling design, number registry, figures,
                            document build, Neo4j snapshot
configs/                    Sampling configurations (pilot, gold standard)
annotation/                 Annotation guidelines (English, Russian); private files ignored
references/                 Verified sources, bibliography (BibTeX, GOST), official statistics
results/                    Aggregated, anonymised results with date, version and command
docs/                       Glossary, typology, thesis outline, data access notes
tests/                      Unit tests on synthetic texts
```

## Data and access restrictions

The corpus consists of Russian court decisions and contains personal data. **Court texts,
extracted spans, graph dumps, annotation files with text fragments, model answers and
trained models are not part of this repository and will not be published.** All methods
and experiments in this repository process the texts on the local computer; the local LLM
accepts only a loopback endpoint.

What the repository does contain:

- source code and configuration needed to rerun the experiments on a local copy of the data;
- synthetic texts written for unit tests and artificial examples in the guidelines;
- aggregated results (counts and metrics) without text fragments;
- the verified reference records and the official judicial statistics used for comparison.

Expected local inputs (paths are passed as arguments, never hard-coded):

| Input | Description |
|---|---|
| Document corpus | JSON Lines file, one decision per line with `text` and metadata (`region`, `court`, `case_number`, `case_types`); path in `--corpus` or `CRIMKG_CORPUS` |
| Neo4j database | CrimKG-RU snapshot, served read-only (graph metrics only) |
| Annotation files | written by the sampler into `annotation/private/` and filled in by annotators |
| Models | `cointegrated/rubert-tiny2` in the local Hugging Face cache; a GGUF model served by llama.cpp or a compatible application on 127.0.0.1 |

See [docs/data_access.md](docs/data_access.md) for the data schema.

## Environment

- Python 3.13 (tested on Windows 10, CPU only)
- Dependencies are pinned in `pyproject.toml`: core (`neo4j`, `numpy`, `psutil`), `encoder`
  (`torch`, `transformers`), `llm` (`llama-cpp-python`, optional), `thesis` (`python-docx`,
  `matplotlib`, `python-pptx`), `dev` (`pytest`, `ruff`)

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,encoder,thesis]"
```

## Running the tests

```powershell
python -m pytest
python -m ruff check .
```

All tests use synthetic texts and run without the corpus or a database; one test trains
rubert-tiny2 for one epoch on toy data if the model is in the local cache.

## Reproducing the experiments

Every command writes a results file with the time, the command and the git revision.

```powershell
$env:CRIMKG_CORPUS = "<path to corpus.jsonl>"
python -m crimkg_assertions.corpus_stats --corpus $env:CRIMKG_CORPUS --out results/<date>_corpus_stats_v1.json
python scripts/make_sampling_configs.py
python -m crimkg_assertions.annotation.sample --corpus $env:CRIMKG_CORPUS --config configs/pilot_v2.json --out-dir annotation/private/pilot_v2 --manifest-copy results/<date>_pilot_v2_manifest.json
python -m crimkg_assertions.annotation.sample --corpus $env:CRIMKG_CORPUS --config configs/gold_v1.json --out-dir annotation/private/gold_v1 --exclude-key-csv annotation/private/pilot_v2/key.csv --manifest-copy results/<date>_gold_v1_manifest.json
python -m crimkg_assertions.annotation.second --gold-dir annotation/private/gold_v1 --config configs/gold_v1.json --out-dir annotation/private/gold_v1_second
python -m crimkg_assertions.methods.encoder --corpus $env:CRIMKG_CORPUS --gold-dir annotation/private/gold_v1 --labels-file annotation_labels.csv --out models/rubert_tiny2_v1 --report results/<date>_encoder_training_v1.json
python -m crimkg_assertions.experiments.predict --corpus $env:CRIMKG_CORPUS --key annotation/private/gold_v1/key.csv --out-dir data/predictions/gold_v1 --encoder models/rubert_tiny2_v1
python -m crimkg_assertions.methods.llm --corpus $env:CRIMKG_CORPUS --key annotation/private/gold_v1/key.csv --backend server --model <model name> --out data/predictions/gold_v1/llm.csv --timing results/<date>_llm_timing_v1.json
python -m crimkg_assertions.experiments.evaluate --gold-dir annotation/private/gold_v1 --labels-file annotation_labels.csv --predictions data/predictions/gold_v1 --out results/<date>_evaluation_v1.json
python -m crimkg_assertions.experiments.agreement_report --gold-dir annotation/private/gold_v1 --second annotation/private/gold_v1_second/annotation_labels.csv --kind intra --out results/<date>_agreement_v1.json
python -m crimkg_assertions.experiments.selection --gold-dir annotation/private/gold_v1 --labels-file annotation_labels.csv --predictions data/predictions/gold_v1 --out results/<date>_method_selection_v1.json
python -m crimkg_assertions.experiments.scenarios_gold --gold-dir annotation/private/gold_v1 --labels-file annotation_labels.csv --predictions data/predictions/gold_v1 --out results/<date>_scenarios_gold_v1.json
python -m crimkg_assertions.experiments.encoder_corpus --corpus $env:CRIMKG_CORPUS --model models/rubert_tiny2_v1 --predictions data/predictions/encoder_corpus.csv --out results/<date>_encoder_corpus_v1.json
python -m crimkg_assertions.experiments.resolve_corpus --corpus $env:CRIMKG_CORPUS --table data/assertion_table_v1.csv --out results/<date>_status_distribution_v1.json
# official statistics: download the XLS forms of 2010-2016 from cdep.ru by hand first (pip install -e .[statistics])
python scripts/build_official_statistics.py data/official_forms
python -m crimkg_assertions.experiments.scenarios --corpus $env:CRIMKG_CORPUS --table data/assertion_table_v1.csv --out results/<date>_scenarios_v2.json
python -m crimkg_assertions.experiments.scalability --corpus $env:CRIMKG_CORPUS --out results/<date>_scalability_v1.json
python -m crimkg_assertions.experiments.gold_stats --gold-dir annotation/private/gold_v1 --labels-file annotation_labels.csv --out results/<date>_gold_stats_v1.json
# refinement of other graph values; <evidence.jsonl> is a graph export with offsets and without text
python -m crimkg_assertions.experiments.refine_corpus --corpus $env:CRIMKG_CORPUS --evidence <evidence.jsonl> --out results/<date>_refinement_v1.json --sample annotation/private/refinement_v1
python -m crimkg_assertions.refine.sample annotation/private/refinement_v1 --out results/<date>_refinement_check_v1.json
# rules accepted after the check, written as a local layer beside the graph
python -m crimkg_assertions.experiments.apply_refinement --corpus $env:CRIMKG_CORPUS --evidence <evidence.jsonl> --layer build/refinement_layer_v1.csv --out results/<date>_refinement_applied_v1.json
# manual checks: `prepare` writes a local page into a private folder, `evaluate` reads the exported answers
python -m crimkg_assertions.review.triples prepare --sample <triple_sample.csv> --corpus $env:CRIMKG_CORPUS --folder annotation/private/triples_v2
python -m crimkg_assertions.review.triples evaluate --folder annotation/private/triples_v2 --out results/<date>_triple_precision_v1.json
python -m crimkg_assertions.review.retrieval prepare --pool <qrels_template.csv> --queries <queries_test.csv> <queries_dev.csv> --corpus $env:CRIMKG_CORPUS --folder annotation/private/retrieval_v1
python -m crimkg_assertions.review.retrieval evaluate --folder annotation/private/retrieval_v1 --runs <runs> --out results/<date>_retrieval_v1.json
python -m crimkg_assertions.review.entities prepare --selection <gold100_selection.csv> --corpus $env:CRIMKG_CORPUS --folder annotation/private/gold100_v1
python -m crimkg_assertions.review.entities evaluate --folder annotation/private/gold100_v1 --corpus $env:CRIMKG_CORPUS --predictions <predictions_gold100.jsonl> --out results/<date>_extraction_v1.json
python -m crimkg_assertions.review.quality --indicators <data_quality_indicators.csv> --refinement results/20261230_refinement_v1.json --statuses results/20261127_status_distribution_v1.json --out results/<date>_data_quality_v1.json
```

The graph is never queried in place. A stopped Neo4j Desktop database is dumped offline and
loaded into an isolated local instance with authentication disabled and access limited to
`127.0.0.1`:

```powershell
.\scripts\db_snapshot.ps1 -RunId <run-id> -Step All -DbmsHome <neo4j-dbms-folder> -JavaHome <jdk-folder>
python -m crimkg_assertions.graph.metrics --uri bolt://127.0.0.1:17687 --database casesv42test --out results/<date>_graph_metrics_v1.csv
```

## Demonstration site

`site/` is a static page that shows the graph of five artificial decisions before and after
contextual resolution and runs the rules in the browser on a text entered by the visitor. It
contains artificial texts and aggregate results only. The published version is at
<https://dashalinear.github.io/crimkg_assertions/>.

```
python scripts/build_site.py                      # data.js and engine.js from the package and results/
python -m http.server 8765 --directory site       # local copy at http://localhost:8765
```

## Result files

| File | Content |
|---|---|
| `results/20261207_evaluation_gold_v1_v4.md` | evaluation of all methods on the gold standard |
| `results/20261227_agreement_v1.json` | agreement of the repeated annotation by the same annotator |
| `results/20261207_method_selection_v2.json` | paired comparison of the methods and of the ablated variants |
| `results/20261208_scenarios_gold_v1.json` | scenario answers compared with the gold statuses |
| `results/20261230_gold_stats_v1.json` | gold statuses by pool and instance level |
| `results/20261230_refinement_v1.json` | counts of values changed by the refinement rules; these are rule outputs, their accuracy is measured on a sample in the next file |
| `results/20261231_refinement_check_v2.json` | manual check of 284 sampled records of the refinement rules, by stratum; the provisions were shown grouped by stratum, not mixed |
| `results/20261231_refinement_applied_v1.json` | terms of imprisonment, provisions and locations before and after the accepted rules; the graph itself is not changed |
| `results/20261231_data_quality_v1.json` | data quality indicators of the graph and shares of values changed by the rules; the manual checks are not done yet and are marked as such |
| `results/20261127_corpus_stats_v1.json` | corpus composition; the baseline reproduces the graph exactly; positions of assertions by part and instance level |
| `results/20261127_status_distribution_v1.json` | statuses predicted by each method over the corpus; penalties per decision before and after |
| `results/20261204_scenarios_v2.json` | domain scenarios before and after, with official statistics |
| `results/20261127_scalability_v1.json` | time and memory on 10, 25, 50 and 100% of the corpus |
| `results/20261127_*_manifest.json` | sampling frames and strata of the pilot, the gold standard and the subsample for the repeated annotation |
| `results/20261127_thesis_numbers_v1.json` | every number of the thesis text with its source file and formula; the table that links each sentence of the text to its number is built locally by `scripts/check_numbers.py` |
| `references/summary.json` | counts of verified sources and their VAK and Scopus/WoS status |

## Related work by the author

This repository continues the author's earlier research project on building a knowledge graph
from Russian criminal court decisions:
[dashalinear/Legal-Knowledge-Graph](https://github.com/dashalinear/Legal-Knowledge-Graph).
The evaluation of the graph that precedes this thesis is described in the paper *Evaluating
Semantic Validity in Legal Knowledge Graph Construction: Evidence from CrimKG-RU*, accepted at
the 2026 IEEE International Multi-Conference on Engineering, Computer and Information Sciences
(SIBIRCON 2026). The bibliographic reference will be added when the proceedings are
published.

## License

The code and documentation in this repository are released under the MIT License; see
[LICENSE](LICENSE). The license does not cover court decisions or any data derived from
them, which are not part of the repository. Official judicial statistics in
`references/official_statistics/` are public data of the Judicial Department at the Supreme
Court of the Russian Federation, quoted with their source.

## Citation

To be added after publication of the accompanying paper.
