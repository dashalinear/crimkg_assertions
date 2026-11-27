"""Processing time and memory of the methods on 10, 25, 50 and 100% of the corpus.

Each measurement runs in a separate process, so that the peak memory of one run does not
include the memory of another. A run reads the whole corpus file and processes the
documents of a deterministic nested subset (`corpus.in_fraction`): the 10% subset is part
of the 25% subset and so on. Two times are recorded: the wall time of the whole run
(including reading and parsing the file) and the processing time spent on the documents of
the subset (structure, extraction and status resolution).

Methods:
* `baseline` - extraction of assertions by the baseline pipeline only;
* `operative_rule`, `context_rules` - extraction, structure detection and the method;
* `encoder` - extraction, structure detection and inference of rubert-tiny2 with a
  classification head. Inference time does not depend on the values of the weights, so
  the measurement is valid before the head is trained; it uses the pretrained encoder.

The local LLM is measured separately on a sample (`crimkg_assertions.methods.llm --limit`)
and extrapolated, because processing the whole corpus is not feasible on a laptop.

Usage:
    python -m crimkg_assertions.experiments.scalability --corpus <corpus.jsonl> \
        --out results/<date>_scalability_v1.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

FRACTIONS = (0.10, 0.25, 0.50, 1.00)
METHODS = ("baseline", "operative_rule", "context_rules", "encoder")
REPEATS_SMALLEST = 3


class PeakMemory:
    """Peak resident memory of this process, sampled every 0.2 s (peak working set on
    Windows, where the operating system reports it directly)."""

    def __init__(self):
        import psutil

        self.process = psutil.Process()
        self.peak = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            self.peak = max(self.peak, self.process.memory_info().rss)
            time.sleep(0.2)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()
        info = self.process.memory_info()
        self.peak = max(self.peak, getattr(info, "peak_wset", 0), info.rss)


def worker(corpus: Path, method: str, fraction: float, batch: int = 64) -> dict:
    from crimkg_assertions import structure as st
    from crimkg_assertions.assertions import extract_assertions
    from crimkg_assertions.corpus import iter_documents
    from crimkg_assertions.methods.context_rules import ContextRules
    from crimkg_assertions.methods.simple import OperativePartRule

    t_start = time.perf_counter()
    with PeakMemory() as memory:
        tokenizer = model = None
        if method == "encoder":
            from crimkg_assertions.methods import encoder as enc

            config = enc.EncoderConfig()
            tokenizer, model = enc.load_model(config.model_name, config.labels)
            model.eval()
        rule = {"operative_rule": OperativePartRule(), "context_rules": ContextRules()}.get(method)
        docs = assertions = 0
        processing = 0.0
        pending: list[str] = []

        def flush():
            from crimkg_assertions.methods.encoder import predict_labels

            predict_labels(tokenizer, model, pending, config.max_length, batch)
            pending.clear()

        for doc in iter_documents(corpus, fraction=fraction):
            t0 = time.perf_counter()
            found = extract_assertions(doc.doc_id, doc.text)
            docs += 1
            assertions += len(found)
            if found and method != "baseline":
                s = st.analyze(doc.text, doc.court)
                if rule is not None:
                    rule.predict(doc.text, s, found)
                else:
                    pending.extend(enc.build_input(doc.text, s, a, config) for a in found)
                    if len(pending) >= batch:
                        flush()
            processing += time.perf_counter() - t0
        if pending:
            t0 = time.perf_counter()
            flush()
            processing += time.perf_counter() - t0
    return {
        "method": method,
        "fraction": fraction,
        "documents": docs,
        "assertions": assertions,
        "wall_seconds": time.perf_counter() - t_start,
        "processing_seconds": processing,
        "peak_memory_bytes": memory.peak,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--method", choices=METHODS)
    parser.add_argument("--fraction", type=float)
    parser.add_argument("--methods", default=",".join(METHODS))
    args = parser.parse_args(argv)
    if args.worker:
        print(json.dumps(worker(args.corpus, args.method, args.fraction)))
        return 0

    import os
    import platform

    import psutil

    from crimkg_assertions.io_utils import code_revision, utc_now, write_json

    revision = code_revision()  # recorded before the runs, which may take an hour
    runs = []
    for method in args.methods.split(","):
        for fraction in FRACTIONS:
            for repeat in range(REPEATS_SMALLEST if fraction == FRACTIONS[0] else 1):
                cmd = [sys.executable, "-m", "crimkg_assertions.experiments.scalability",
                       "--worker", "--corpus", str(args.corpus), "--method", method,
                       "--fraction", str(fraction)]
                done = subprocess.run(cmd, capture_output=True, text=True, check=True,
                                      env={**os.environ, "PYTHONIOENCODING": "utf-8"})
                run = json.loads(done.stdout.strip().splitlines()[-1])
                run["repeat"] = repeat
                runs.append(run)
                print(f"{method} {fraction:.0%} #{repeat}: {run['processing_seconds']:.1f} s "
                      f"processing, {run['peak_memory_bytes'] / 2**20:.0f} MiB", flush=True)
    write_json(args.out, {
        "created_at": utc_now(),
        "code_revision": revision,
        "machine": {
            "processor": platform.processor(),
            "logical_cpus": psutil.cpu_count(),
            "physical_cpus": psutil.cpu_count(logical=False),
            "memory_bytes": psutil.virtual_memory().total,
            "python": platform.python_version(),
            "os": platform.platform(),
        },
        "note": "encoder: inference with the pretrained encoder and an untrained head; "
        "time does not depend on the weights",
        "command": "python -m crimkg_assertions.experiments.scalability --corpus <corpus.jsonl> "
        f"--out {args.out.as_posix()}",
        "runs": runs,
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
