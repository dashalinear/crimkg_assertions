"""Trainable classifier: a compact Russian encoder fine-tuned on annotated assertions.

Input of one assertion: the evidence span marked by [S] ... [/S] with up to `left` and
`right` characters of context, optionally preceded by a short structural prefix (instance
level, type of decision, part of the decision and review outcome found by
`crimkg_assertions.structure`). The prefix can be switched off for the ablation study.

The encoder is `cointegrated/rubert-tiny2` (about 29 million parameters, 312-dimensional
hidden states, up to 2048 tokens); with 512-token inputs it is fine-tuned on a CPU in
minutes. The model is loaded from the local Hugging Face cache only (no network access).

Training uses the development pool of the gold standard only. The number of epochs is
selected by k-fold cross-validation over case groups inside the development pool; the
final model is trained on the whole development pool with the selected number of epochs.
Every fold is trained once for the largest number of epochs of the grid and evaluated at
each number of the grid (checkpoints), with the learning-rate schedule of the largest number;
the final model follows the same schedule and stops at the selected number.

Usage:
    python -m crimkg_assertions.methods.encoder --corpus <corpus.jsonl> \
        --gold-dir annotation/private/gold_v1 --out models/rubert_tiny2_v1 \
        --report results/<date>_encoder_training_v1.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from crimkg_assertions.assertions import Assertion
from crimkg_assertions.methods.base import Prediction
from crimkg_assertions.structure import Structure
from crimkg_assertions.typology import DECISION_ORDER

MODEL_NAME = "cointegrated/rubert-tiny2"
SPAN_OPEN, SPAN_CLOSE = "[S]", "[/S]"
LABELS: tuple[str, ...] = tuple(str(s) for s in DECISION_ORDER)


@dataclass
class EncoderConfig:
    model_name: str = MODEL_NAME
    left: int = 600
    right: int = 300
    max_length: int = 512
    use_structure_prefix: bool = True
    epochs_grid: tuple[int, ...] = (12, 20, 30, 40)
    learning_rate: float = 5e-5
    batch_size: int = 16
    weight_decay: float = 0.01
    class_weights: bool = True
    folds: int = 5
    seed: int = 20261127
    labels: tuple[str, ...] = field(default_factory=lambda: LABELS)


def structure_prefix(structure: Structure, char_start: int) -> str:
    part = structure.part_of(char_start) or "UNKNOWN"
    return (
        f"инстанция {structure.instance}; акт {structure.decision_type}; "
        f"часть {part}; пересмотр {structure.review_outcome}"
    )


def build_input(
    text: str, structure: Structure, assertion: Assertion, config: EncoderConfig
) -> str:
    """Text fed to the encoder for one assertion."""
    start, end = assertion.char_start, assertion.char_end
    left = text[max(0, start - config.left) : start]
    right = text[end : end + config.right]
    body = f"{left} {SPAN_OPEN} {text[start:end]} {SPAN_CLOSE} {right}"
    if config.use_structure_prefix:
        return f"{structure_prefix(structure, start)} | {body}"
    return body


def _seed_everything(seed: int) -> None:
    import numpy as np
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def local_path(path_or_name: str) -> str:
    """A local folder for a model: the folder itself, or its snapshot in the HF cache.

    The cache may hold a snapshot without the reference file that maps a repository name to
    it; the newest snapshot is then used directly, so that no network access is needed.
    """
    if Path(path_or_name).is_dir():
        return path_or_name
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
    repo = home / "hub" / ("models--" + path_or_name.replace("/", "--")) / "snapshots"
    snapshots = sorted(repo.glob("*"), key=lambda p: p.stat().st_mtime) if repo.is_dir() else []
    if not snapshots:
        raise FileNotFoundError(f"model {path_or_name} is not in the local cache")
    return str(snapshots[-1])


def load_model(path_or_name: str, labels: Sequence[str]):
    """Tokenizer and classification model, from a local folder or the local cache."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    path_or_name = local_path(path_or_name)

    tokenizer = AutoTokenizer.from_pretrained(path_or_name, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        path_or_name,
        num_labels=len(labels),
        id2label=dict(enumerate(labels)),
        label2id={label: i for i, label in enumerate(labels)},
        local_files_only=True,
        ignore_mismatched_sizes=True,
    )
    if SPAN_OPEN not in tokenizer.get_vocab():
        tokenizer.add_special_tokens({"additional_special_tokens": [SPAN_OPEN, SPAN_CLOSE]})
        model.resize_token_embeddings(len(tokenizer))
    return tokenizer, model


def train(
    inputs: Sequence[str], labels: Sequence[str], config: EncoderConfig, epochs: int,
    schedule_epochs: int | None = None, on_epoch=None,
):
    """Fine-tune a fresh model and return (tokenizer, model, training log).

    The learning rate decays linearly over `schedule_epochs` (default: `epochs`); training
    stops after `epochs`. `on_epoch(epoch, tokenizer, model)` is called after every epoch.
    """
    import torch
    from torch.utils.data import DataLoader

    _seed_everything(config.seed)
    tokenizer, model = load_model(config.model_name, config.labels)
    label_id = {label: i for i, label in enumerate(config.labels)}
    y = torch.tensor([label_id[label] for label in labels])
    enc = tokenizer(list(inputs), truncation=True, max_length=config.max_length,
                    padding=True, return_tensors="pt")
    dataset = list(zip(enc["input_ids"], enc["attention_mask"], y, strict=True))
    generator = torch.Generator().manual_seed(config.seed)
    loader = DataLoader(dataset, batch_size=config.batch_size, shuffle=True, generator=generator)
    weight = None
    if config.class_weights:
        counts = Counter(labels)
        weight = torch.tensor(
            [len(labels) / (len(counts) * counts[label]) if counts[label] else 0.0
             for label in config.labels]
        )
    loss_fn = torch.nn.CrossEntropyLoss(weight=weight)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay
    )
    total = max(1, (schedule_epochs or epochs) * len(loader))
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda step: 1 - step / total)
    log = []
    model.train()
    for epoch in range(epochs):
        t0, running = time.perf_counter(), 0.0
        for ids, mask, target in loader:
            optimizer.zero_grad()
            logits = model(input_ids=ids, attention_mask=mask).logits
            loss = loss_fn(logits, target)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running += float(loss.detach()) * len(target)
        log.append({"epoch": epoch + 1, "loss": running / len(dataset),
                    "seconds": time.perf_counter() - t0})
        if on_epoch is not None:
            model.eval()
            on_epoch(epoch + 1, tokenizer, model)
            model.train()
    model.eval()
    return tokenizer, model, log


def predict_labels(tokenizer, model, inputs: Sequence[str], max_length: int = 512,
                   batch_size: int = 32) -> list[str]:
    import torch

    labels = [model.config.id2label[i] for i in range(model.config.num_labels)]
    out: list[str] = []
    with torch.inference_mode():
        for i in range(0, len(inputs), batch_size):
            enc = tokenizer(list(inputs[i : i + batch_size]), truncation=True,
                            max_length=max_length, padding=True, return_tensors="pt")
            logits = model(**enc).logits
            out.extend(labels[j] for j in logits.argmax(-1).tolist())
    return out


def folds_by_group(groups: Sequence[str], k: int, seed: int) -> list[int]:
    """Fold index of every example; all examples of a case group share a fold."""
    def fold(group: str) -> int:
        return int(hashlib.sha256(f"{seed}|fold|{group}".encode()).hexdigest()[:8], 16) % k

    return [fold(g) for g in groups]


def select_epochs(inputs, labels, groups, config: EncoderConfig) -> dict:
    """Cross-validated macro-F1 for each number of epochs in the grid."""
    from crimkg_assertions.evaluation.metrics import macro_f1

    fold = folds_by_group(groups, config.folds, config.seed)
    grid, last = set(config.epochs_grid), max(config.epochs_grid)
    gold_all: list[str] = []
    pred_all: dict[int, list[str]] = {e: [] for e in sorted(grid)}
    for f in range(config.folds):
        tr = [i for i, x in enumerate(fold) if x != f]
        te = [i for i, x in enumerate(fold) if x == f]
        if not te or not tr:
            continue
        test_inputs = [inputs[i] for i in te]

        def checkpoint(epoch, tok, model, test_inputs=test_inputs):
            if epoch in grid:
                pred_all[epoch] += predict_labels(tok, model, test_inputs, config.max_length)

        train([inputs[i] for i in tr], [labels[i] for i in tr], config, last, last, checkpoint)
        gold_all += [labels[i] for i in te]
    scores = {e: macro_f1(gold_all, p) for e, p in pred_all.items()}
    best = max(scores, key=lambda e: (scores[e] or 0, -e))
    return {"cv_macro_f1": scores, "selected_epochs": best, "schedule_epochs": last}


class EncoderMethod:
    """Status resolution with a fine-tuned encoder saved by `main`."""

    def __init__(self, model_dir: str | Path, config: EncoderConfig | None = None,
                 name: str = "encoder"):
        self.config = config or EncoderConfig()
        saved = Path(model_dir) / "encoder_config.json"
        if saved.exists():
            values = json.loads(saved.read_text(encoding="utf-8"))
            values["epochs_grid"] = tuple(values.get("epochs_grid", ()))
            values["labels"] = tuple(values.get("labels", LABELS))
            self.config = EncoderConfig(**values)
        self.tokenizer, self.model = load_model(str(model_dir), self.config.labels)
        self.model.eval()
        self.name = name

    def predict(self, text: str, structure: Structure, assertions: Sequence[Assertion]):
        inputs = [build_input(text, structure, a, self.config) for a in assertions]
        labels = predict_labels(self.tokenizer, self.model, inputs, self.config.max_length)
        return [Prediction(label, "encoder") for label in labels]


def collect_examples(corpus: Path, gold_rows: list[dict], config: EncoderConfig):
    """Inputs for annotated assertions, read from the corpus; text never leaves memory."""
    from crimkg_assertions import structure as st
    from crimkg_assertions.assertions import extract_assertions
    from crimkg_assertions.corpus import iter_documents

    wanted = {r["assertion_id"]: r for r in gold_rows}
    docs = {r["doc_id"] for r in gold_rows}
    inputs: dict[str, str] = {}
    for doc in iter_documents(corpus, doc_ids=docs):
        s = st.analyze(doc.text, doc.court)
        for a in extract_assertions(doc.doc_id, doc.text):
            if a.assertion_id in wanted:
                inputs[a.assertion_id] = build_input(doc.text, s, a, config)
    missing = set(wanted) - set(inputs)
    if missing:
        raise RuntimeError(f"{len(missing)} annotated assertions not found in the corpus")
    return [inputs[r["assertion_id"]] for r in gold_rows]


def main(argv: list[str] | None = None) -> int:
    from crimkg_assertions.evaluation.gold import load_sample
    from crimkg_assertions.io_utils import console_utf8, utc_now, write_json
    from crimkg_assertions.typology import UNCLEAR

    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--gold-dir", required=True, type=Path)
    parser.add_argument("--labels-file", default="annotation.csv")
    parser.add_argument("--out", required=True, type=Path, help="model folder (not committed)")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--no-structure-prefix", action="store_true")
    parser.add_argument("--epochs", type=int, help="skip cross-validation")
    args = parser.parse_args(argv)

    config = EncoderConfig(use_structure_prefix=not args.no_structure_prefix)
    rows, validation = load_sample(args.gold_dir, args.labels_file)
    if not validation.ok:
        raise SystemExit(f"annotation is not valid: {validation.as_dict()}")
    dev = [r for r in rows if r["pool"] == "dev" and r["gold_status"] not in ("", UNCLEAR)]
    labels = [r["gold_status"] for r in dev]
    inputs = collect_examples(args.corpus, dev, config)
    groups = [r["case_group"] for r in dev]
    t0 = time.perf_counter()
    selection = (
        {"cv_macro_f1": None, "selected_epochs": args.epochs}
        if args.epochs else select_epochs(inputs, labels, groups, config)
    )
    tokenizer, model, log = train(inputs, labels, config, selection["selected_epochs"],
                                  selection.get("schedule_epochs"))
    args.out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.out)
    tokenizer.save_pretrained(args.out)
    (args.out / "encoder_config.json").write_text(
        json.dumps(asdict(config), ensure_ascii=False, indent=1), encoding="utf-8"
    )
    write_json(args.report, {
        "created_at": utc_now(),
        "config": asdict(config),
        "training_examples": len(dev),
        "label_distribution": dict(Counter(labels)),
        **selection,
        "final_training_log": log,
        "total_seconds": time.perf_counter() - t0,
    })
    print(f"trained on {len(dev)} assertions; epochs {selection['selected_epochs']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
