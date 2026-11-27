# Annotation

| File | Content |
|---|---|
| [guidelines_en.md](guidelines_en.md) | Annotation guidelines (English; Appendix A of the thesis) |
| [guidelines_ru.md](guidelines_ru.md) | The same guidelines in Russian, for annotators |
| `private/` | Annotation files with court text. **Never committed** (ignored by git) |

## Samples

All samples are drawn by `crimkg_assertions.annotation.sample` with deterministic hash
priorities, so they can be reproduced from the corpus and the configuration. The sampling
design is written by `scripts/make_sampling_configs.py`.

| Sample | Configuration | Size | Output folder | Manifest (counts only) |
|---|---|---|---|---|
| Pilot | `configs/pilot_v2.json` | 150, development pool only | `private/pilot_v2/` | `results/20261127_pilot_v2_manifest.json` |
| Gold standard | `configs/gold_v1.json` | 800: development 400, test 200, held-out regions 200; pilot excluded | `private/gold_v1/` | `results/20261127_gold_v1_manifest.json` |
| Second annotator | `second_annotator` in `configs/gold_v1.json` | 150 from the gold standard: 50 development, 50 test, 50 held-out | `private/gold_v1_second/` | `results/20261127_gold_v1_second_manifest.json` |

`pilot_v1` (120 assertions, an earlier sampling design) is superseded by `pilot_v2` and is
not annotated.

Commands (the corpus path is local):

```powershell
python scripts/make_sampling_configs.py
python -m crimkg_assertions.annotation.sample --corpus <corpus.jsonl> --config configs/pilot_v2.json --out-dir annotation/private/pilot_v2 --manifest-copy results/20261127_pilot_v2_manifest.json
python -m crimkg_assertions.annotation.sample --corpus <corpus.jsonl> --config configs/gold_v1.json --out-dir annotation/private/gold_v1 --exclude-key-csv annotation/private/pilot_v2/key.csv --manifest-copy results/20261127_gold_v1_manifest.json
python -m crimkg_assertions.annotation.second --gold-dir annotation/private/gold_v1 --config configs/gold_v1.json --out-dir annotation/private/gold_v1_second
```

## Files of one sample

| File | For whom | Content |
|---|---|---|
| `annotation.csv` | annotator | extracted value, evidence span with context, link to the full text, empty label columns; rows shuffled, no strata or predictions shown |
| `texts/*.html` | annotator | full text of the decision with the span highlighted |
| `key.csv` | analysis only | identifiers, offsets, stratum, pool, design weight, heuristic structure |
| `manifest.json` | analysis only | configuration and frame sizes per stratum (copied to `results/`) |

Label columns and allowed values are defined in `crimkg_assertions.typology.ANNOTATION_FIELDS`.
