# Contextual Resolution of Extracted Assertions in a Court-Decision Knowledge Graph

Code and documentation for the master's thesis *Investigation of Methods for Contextual
Resolution of Extracted Assertions and Evaluation of Their Effectiveness Based on a Knowledge
Graph for Structuring a Corpus of Court Decisions* (ITMO University, programme "Big Data and
Machine Learning", 2027).

Author: Daria Ryzhikova. Supervisor: Sergey V. Kovalchuk.

## Status

Stage 0 (repository scaffolding). No experimental results are published yet. The sections
below mark every component as **done**, **in progress** or **planned**.

## Problem

CrimKG-RU is a Neo4j knowledge graph built from a corpus of Russian criminal court
decisions. Its extraction pipeline turns textual mentions of case outcomes and penalties into
graph assertions without checking the context in which they occur. A penalty quoted from the
first-instance verdict inside an appellate decision, a penalty requested by the prosecutor, a
prior conviction of the defendant, or the sanction of a Criminal Code article are all stored
as if the court had imposed them in the current decision.

The thesis studies **contextual resolution** of assertions: assigning each extracted outcome
or penalty assertion a status that describes its relation to the court decision it was
extracted from (for example, imposed by this court, upheld on review, modified or reversed,
party position, prior conviction, statutory norm). Terms are defined in [docs/glossary.md](docs/glossary.md).

### Research questions

- **RQ1.** How much does contextual resolution improve the precision of assertions with
  the status "imposed by this court" compared with the baseline pipeline?
- **RQ2.** How well do the methods transfer to court regions and instance levels not seen
  during development?
- **RQ3.** How do internal graph metrics change after contextual resolution?
- **RQ4.** Do answers to domain scenarios computed from the graph move closer to the gold
  standard after contextual resolution?

### Methods under comparison

| Method | Idea | Status |
|---|---|---|
| Baseline pipeline | Assertions as produced by the existing extractor | done: reproduced in `baseline/pipeline.py`, regression tests |
| Operative-part rule | Keep assertions located in the operative part of the decision | planned |
| Contextual rules | Trigger phrases and scopes in the style of ConText | planned |
| Trainable classifier | Fine-tuned compact Russian encoder (`cointegrated/rubert-tiny2`) | planned |
| Local LLM | Open-weight model run locally without fine-tuning | planned |

All methods are designed to run on a CPU-only laptop (8 cores, 16 GB RAM).

## Repository layout

```
src/crimkg_assertions/
  baseline/pipeline.py   Outcome and penalty extraction of the baseline pipeline   done
  graph/readonly.py      Read-only Neo4j access with a write guard                 done
  graph/metrics.py       Internal metrics of outcome and penalty assertions        done
  sampling.py            Deterministic stratified sampling of assertions           done
  evaluation/agreement.py  Inter-annotator agreement (Cohen's kappa)               done
  offsets.py             UTF-16 / code-point offsets, context windows              done
  io_utils.py            CSV, JSON and JSON Lines helpers                          done
  methods/               Status resolution methods                                 planned
tests/                   Unit tests on synthetic texts                             in progress
scripts/db_snapshot.ps1  Offline snapshot of the graph into a read-only instance   done
configs/                 Experiment configurations                                 planned
annotation/              Annotation guidelines and synthetic examples              planned
results/                 Aggregated, anonymised experiment results                 planned
docs/                    Glossary, thesis outline, data access notes               done
```

## Data and access restrictions

The corpus consists of Russian court decisions and contains personal data. **Court texts,
extracted spans, graph dumps and annotation files with text fragments are not part of this
repository and will not be published.** Processing of the texts is performed locally only.

What the repository does contain:

- source code and configuration needed to rerun the experiments on a local copy of the data;
- synthetic texts written for unit tests;
- anonymised illustrative examples (no names, addresses, dates of birth or case numbers);
- aggregated results (counts and metrics) without text fragments.

Expected local inputs (paths are configured, never hard-coded):

| Input | Description |
|---|---|
| Neo4j database | CrimKG-RU snapshot, served read-only |
| Document corpus | JSON Lines file, one document per line with `text` and metadata (`region`, `court`, `case_types`, `provisions`, `outcomes`, `penalty_types`) |
| Annotation files | CSV files with assertion identifiers, offsets and status labels |

See [docs/data_access.md](docs/data_access.md) for the data schema and the reasons the data
are not published.

## Environment

- Python 3.13 (tested on Windows 10, CPU only)
- Neo4j 2026.01 for graph access (read-only)
- Dependencies are pinned in `pyproject.toml` as components are added; currently
  `neo4j==6.1.0`, and `pytest` and `ruff` for development. Planned: `numpy`, `scipy`,
  `scikit-learn`, `torch` (CPU) and `transformers` for the trainable classifier.

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Running the tests

```powershell
python -m pytest
python -m ruff check .
```

All tests use synthetic texts and run without the corpus or a database.

## Reproducing the experiments

The graph is never queried in place. A stopped Neo4j Desktop database is dumped offline and
loaded into an isolated local instance with authentication disabled and access limited to
`127.0.0.1`:

```powershell
.\scripts\db_snapshot.ps1 -RunId <run-id> -Step All -DbmsHome <neo4j-dbms-folder> -JavaHome <jdk-folder>
```

Internal metrics of outcome and penalty assertions are then computed with fixed read-only
queries:

```powershell
python -m crimkg_assertions.graph.metrics --uri bolt://127.0.0.1:17687 --database casesv42test --out results/<date>_graph_metrics_v1.csv
```

Planned: each further experiment will have a configuration file in `configs/`, an entry point
and an output file in `results/` named by date and version.

## Related work by the author

This repository continues the author's earlier research project on building a knowledge graph
from Russian criminal court decisions:
[dashalinear/Legal-Knowledge-Graph](https://github.com/dashalinear/Legal-Knowledge-Graph).
That repository contains the first prototype of the extraction pipeline (rule-based
extraction of Criminal Code articles and procedural roles) and a Streamlit demo.

The evaluation of the graph that precedes this thesis is described in the paper *Evaluating
Semantic Validity in Legal Knowledge Graph Construction: Evidence from CrimKG-RU*, accepted at
the 2026 IEEE International Multi-Conference on Engineering, Computer and Information Sciences
(SIBIRCON 2026). The bibliographic reference will be added when the proceedings are
published. The present repository covers the thesis work only: assertion status
resolution for case-outcome and penalty assertions, its evaluation and its application to the
graph.

## License

The code and documentation in this repository are released under the MIT License; see
[LICENSE](LICENSE). The license does not cover court decisions or any data derived from
them, which are not part of the repository.

## Citation

To be added after publication of the accompanying paper.
