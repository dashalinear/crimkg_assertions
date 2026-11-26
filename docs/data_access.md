# Data access

## What is used

| Resource | Size (snapshot of 2026-11-03) | Published here |
|---|---|---|
| CrimKG-RU graph (Neo4j) | 591,069 nodes, 1,510,163 relationships; 104,388 `Case` nodes, of which 53,760 have text | no |
| Document corpus | 53,760 documents from 27 regions and 64 courts | no |
| Annotated assertions (pilot, gold standard) | planned | labels and identifiers only, if anonymisation allows; no text |

## Why the texts are not published

Court decisions contain names, addresses and other personal data of defendants, victims and
witnesses. Their redistribution is restricted by Federal Law No. 152-FZ "On Personal Data".
All text processing in this project is local; only aggregated counts and metrics leave the
local machine.

## Corpus record schema

One JSON object per line:

| Field | Type | Description |
|---|---|---|
| `doc_id` | string | Internal document identifier |
| `case_number` | string | Court case number (personal data context; never published) |
| `source_file` | string | Name of the source dump file |
| `court` | string | Court name |
| `region` | string | Region of the court |
| `case_types` | list of string | Criminal Code articles from court metadata |
| `provisions` | list of string | Legal provisions extracted from the text |
| `roles` | list of string | Participant roles extracted from the text |
| `outcomes` | list of string | Outcome types extracted by the baseline pipeline |
| `penalty_types` | list of string | Penalty types extracted by the baseline pipeline |
| `max_term_months` | integer or null | Longest extracted imprisonment term, months |
| `max_fine_rub` | integer or null | Largest extracted fine, roubles |
| `any_suspended` | integer (0/1) | Whether a conditional conviction was extracted |
| `locations` | list of string | Locations extracted from the text |
| `text_sha256` | string | SHA-256 of the text |
| `text_len` | integer | Text length in characters |
| `text` | string | Full text of the court decision |

## Offsets

Character offsets stored in the graph follow Neo4j string semantics, that is UTF-16 code
units. Python strings index by code points; the package converts between the two when it
extracts the context of an assertion.

## Synthetic data

Unit tests use short synthetic texts written for this repository. They imitate the structure
of court decisions and contain no real names or case details.
