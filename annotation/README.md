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

## Training

`examples/training_ru.json` holds 20 artificial decisions with answers and explanations. They
contain no court text and are never evaluated. Build the page and open
`annotation/private/training/annotate.html`:

```powershell
python -m crimkg_assertions.annotation.training
```

## Annotating and checking

```powershell
# 1. Build the annotation page (written into the private folder; it embeds court text)
python -m crimkg_assertions.annotation.tool annotation/private/pilot_v2
# 2. Open annotation/private/pilot_v2/annotate.html in a browser, annotate, and save the
#    labels with the export button; put annotation_labels.csv into the same folder.
# 3. Check the labels: allowed values and the rules of the guidelines (prints ids and counts only)
python -m crimkg_assertions.evaluation.gold annotation/private/pilot_v2 --labels-file annotation_labels.csv
# 4. Evaluate the methods on the annotated sample
python -m crimkg_assertions.experiments.predict --corpus <corpus.jsonl> --key annotation/private/pilot_v2/key.csv --out-dir data/predictions/pilot_v2
python -m crimkg_assertions.experiments.evaluate --gold-dir annotation/private/pilot_v2 --labels-file annotation_labels.csv --predictions data/predictions/pilot_v2 --out results/<date>_pilot_v2_evaluation_v1.json
```

The page works offline, saves the work in the browser and exports only identifiers and labels.
Filling `annotation.csv` in a spreadsheet editor is an alternative: the checker reads comma- or
semicolon-separated UTF-8 files.
