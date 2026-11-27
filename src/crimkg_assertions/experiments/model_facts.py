"""Size of the encoder used by the trainable classifier, read from the local model files.

Usage:
    python -m crimkg_assertions.experiments.model_facts --out results/<date>_encoder_model_v1.json
"""

from __future__ import annotations

import argparse
from pathlib import Path

from crimkg_assertions.io_utils import code_revision, utc_now, write_json
from crimkg_assertions.methods import encoder as enc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    config = enc.EncoderConfig()
    tokenizer, model = enc.load_model(config.model_name, config.labels)
    encoder_params = sum(p.numel() for n, p in model.named_parameters()
                         if not n.startswith("classifier"))
    write_json(args.out, {
        "created_at": utc_now(),
        "code_revision": code_revision(),
        "model": config.model_name,
        "parameters_total": sum(p.numel() for p in model.parameters()),
        "parameters_encoder": encoder_params,
        "hidden_size": model.config.hidden_size,
        "layers": model.config.num_hidden_layers,
        "attention_heads": model.config.num_attention_heads,
        "max_position_embeddings": model.config.max_position_embeddings,
        "vocabulary_with_span_markers": len(tokenizer),
        "labels": len(config.labels),
        "input": {"left": config.left, "right": config.right, "max_length": config.max_length},
        "training": {"epochs_grid": list(config.epochs_grid), "learning_rate": config.learning_rate,
                     "batch_size": config.batch_size, "folds": config.folds,
                     "weight_decay": config.weight_decay},
    })
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
