"""Local large language model used without fine-tuning (zero-shot).

For each assertion the model receives an instruction with the typology (labels, short
definitions in Russian and the decision tree), the heading of the decision, and the
context window with the evidence span marked by [S] ... [/S]. It must answer with a JSON
object {"status": "<LABEL>"}. The answer is parsed leniently: the first valid label found
in the answer is taken; an answer without a valid label is recorded as UNCLEAR and counted
as an error in the evaluation.

Three local backends are supported, all CPU-only and without network access at run time:

* `server`: a GGUF model served on this computer by llama.cpp (`llama-server`), LM Studio
  or Ollama through the standard chat-completions endpoint on the loopback address;
* `llama_cpp`: a GGUF model through the `llama-cpp-python` bindings of llama.cpp;
* `transformers`: a model in the local Hugging Face cache, greedy decoding.

Prompts and answers contain court text. They are cached in a private JSON Lines file
(default `data/llm_cache/`, ignored by git) and are never printed.

Usage:
    python -m crimkg_assertions.methods.llm --corpus <corpus.jsonl> \
        --key annotation/private/gold_v1/key.csv --backend server \
        --model qwen2.5-7b-instruct --out data/predictions/gold_v1/llm.csv \
        --timing results/<date>_llm_timing_v1.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from collections.abc import Sequence
from pathlib import Path

from crimkg_assertions.assertions import Assertion
from crimkg_assertions.methods.base import Prediction
from crimkg_assertions.structure import Structure
from crimkg_assertions.typology import DECISION_ORDER, UNCLEAR, Status

PROMPT_VERSION = "llm_prompt_v1"
LABELS = tuple(str(s) for s in DECISION_ORDER)

DEFINITIONS_RU: dict[str, str] = {
    Status.EXTRACTION_ERROR: "выделенный фрагмент вообще не является уголовным наказанием "
    "или исходом дела (например, судебный штраф, административный штраф)",
    Status.NEGATED: "в тексте сказано, что это наказание не назначается или исход не "
    "наступает (например, «без ограничения свободы», «оснований для назначения нет»)",
    Status.STATUTORY_NORM: "наказание названо как часть нормы закона или разъяснения закона "
    "(санкция статьи, «может быть заменен», «не назначается лицам»)",
    Status.OTHER_PERSON: "речь о лице, которое не является подсудимым или осужденным по "
    "этому акту (соучастники, осужденные этим же актом, не считаются другими лицами)",
    Status.PARTY_POSITION: "это просьба, предложение или довод участника процесса "
    "(прокурор просил, в жалобе просит, защитник полагает)",
    Status.PRIOR_CONVICTION: "прежняя судимость по другому, более раннему делу",
    Status.EXECUTED_SENTENCE: "наказание по приговору, исполнение которого решается в этом "
    "акте (условно-досрочное освобождение, замена неотбытой части, отмена условного)",
    Status.MODIFIED_OR_REVERSED: "наказание или исход пересматриваемого решения, которое "
    "в этой части изменено, исключено или отменено",
    Status.UPHELD: "наказание или исход пересматриваемого решения, которое в этой части "
    "оставлено без изменения",
    Status.IMPOSED: "этот суд в этом акте сам назначает наказание или принимает решение об "
    "исходе (в том числе новое наказание суда апелляционной инстанции)",
}

SYSTEM = (
    "Ты помогаешь размечать утверждения, извлеченные из российских судебных актов по "
    "уголовным делам. Отвечай только JSON-объектом."
)


def build_prompt(text: str, assertion: Assertion, left: int = 1200, right: int = 400,
                 head: int = 400) -> str:
    """User message for one assertion."""
    start, end = assertion.char_start, assertion.char_end
    window = (
        text[max(0, start - left) : start] + "[S]" + text[start:end] + "[/S]"
        + text[end : end + right]
    )
    tree = "\n".join(
        f"{i}. {label}: {DEFINITIONS_RU[label]}" for i, label in enumerate(LABELS, 1)
    )
    kind = "наказание" if assertion.kind == "PENALTY" else "исход дела"
    return (
        "Определи статус утверждения относительно судебного акта, из которого оно извлечено.\n"
        f"Утверждение: {kind} ({assertion.value_type}), выделено в тексте как [S]...[/S].\n\n"
        "Статусы проверяются по порядку; выбери первый подходящий:\n"
        f"{tree}\n\n"
        f"Начало акта:\n{text[:head]}\n\n"
        f"Фрагмент акта:\n{window}\n\n"
        'Ответ: {"status": "<метка>"}, где метка — одна из: ' + ", ".join(LABELS) + "."
    )


_LABEL_RE = re.compile("|".join(sorted(LABELS, key=len, reverse=True)))


def parse_answer(answer: str) -> str:
    """First valid label in the answer, UNCLEAR if there is none."""
    try:
        value = json.loads(answer.strip().strip("`").removeprefix("json").strip())
        if isinstance(value, dict) and str(value.get("status", "")).upper() in LABELS:
            return str(value["status"]).upper()
    except (json.JSONDecodeError, AttributeError):
        pass
    match = _LABEL_RE.search(answer.upper())
    return match.group(0) if match else UNCLEAR


class LlamaCppBackend:
    def __init__(self, model_path: str, n_ctx: int = 4096, n_threads: int | None = None):
        from llama_cpp import Llama

        self.llm = Llama(model_path=model_path, n_ctx=n_ctx, n_threads=n_threads,
                         verbose=False, seed=0)
        self.name = Path(model_path).name

    def __call__(self, system: str, user: str) -> str:
        out = self.llm.create_chat_completion(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.0, max_tokens=24,
        )
        return out["choices"][0]["message"]["content"] or ""


class LocalServerBackend:
    """A model served on this computer through a standard chat-completions HTTP endpoint.

    Works with the llama.cpp server (`llama-server`), LM Studio and Ollama. Only loopback
    addresses are accepted, so that court text cannot be sent to another host.
    """

    def __init__(self, model: str, url: str = "http://127.0.0.1:1234/v1/chat/completions"):
        from urllib.parse import urlparse

        host = urlparse(url).hostname
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("only a local server on the loopback address is allowed")
        self.url, self.model, self.name = url, model, model

    def __call__(self, system: str, user: str) -> str:
        import urllib.request

        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": 0.0,
            "max_tokens": 24,
            "seed": 0,
        }).encode("utf-8")
        request = urllib.request.Request(
            self.url, data=body, headers={"Content-Type": "application/json"}
        )
        # No proxy, whatever HTTP_PROXY says: the request goes straight to the local server.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=600) as response:  # noqa: S310
            data = json.loads(response.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"] or ""


class TransformersBackend:
    def __init__(self, model_name: str):
        import os

        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name, local_files_only=True, torch_dtype=torch.bfloat16
        )
        self.model.eval()
        self.name = model_name

    def __call__(self, system: str, user: str) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        ids = self.tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, return_tensors="pt"
        )
        with self.torch.inference_mode():
            out = self.model.generate(ids, max_new_tokens=24, do_sample=False)
        return self.tokenizer.decode(out[0, ids.shape[1]:], skip_special_tokens=True)


class Cache:
    """Private cache of answers keyed by model, prompt version and prompt hash."""

    def __init__(self, path: Path | None):
        self.path = path
        self.items: dict[str, str] = {}
        if path and path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.items[row["key"]] = row["answer"]

    @staticmethod
    def key(model: str, prompt: str) -> str:
        return hashlib.sha256(f"{model}|{PROMPT_VERSION}|{prompt}".encode()).hexdigest()

    def get(self, key: str) -> str | None:
        return self.items.get(key)

    def put(self, key: str, answer: str) -> None:
        self.items[key] = answer
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"key": key, "answer": answer}, ensure_ascii=False) + "\n")


class LLMMethod:
    """Zero-shot status resolution with a local model."""

    def __init__(self, backend, cache: Cache | None = None, name: str = "llm"):
        self.backend = backend
        self.cache = cache or Cache(None)
        self.name = name
        self.calls = 0
        self.seconds = 0.0
        self.durations: list[float] = []

    def predict(self, text: str, structure: Structure, assertions: Sequence[Assertion]):
        out = []
        for a in assertions:
            prompt = build_prompt(text, a)
            key = Cache.key(getattr(self.backend, "name", "model"), prompt)
            answer = self.cache.get(key)
            if answer is None:
                t0 = time.perf_counter()
                answer = self.backend(SYSTEM, prompt)
                elapsed = time.perf_counter() - t0
                self.seconds += elapsed
                self.durations.append(elapsed)
                self.calls += 1
                self.cache.put(key, answer)
            out.append(Prediction(parse_answer(answer), "llm"))
        return out


def make_backend(kind: str, model: str, url: str | None = None):
    if kind == "server":
        return LocalServerBackend(model, url) if url else LocalServerBackend(model)
    if kind == "llama_cpp":
        return LlamaCppBackend(model)
    if kind == "transformers":
        return TransformersBackend(model)
    raise ValueError(kind)


def duration_quantiles(durations: Sequence[float]) -> dict | None:
    """Minimum, median, 90th percentile and maximum of the call durations, in seconds."""
    if not durations:
        return None
    ordered = sorted(durations)

    def q(share: float) -> float:
        return ordered[min(len(ordered) - 1, int(share * (len(ordered) - 1) + 0.5))]

    return {"min": ordered[0], "median": q(0.5), "p90": q(0.9), "max": ordered[-1]}


def server_memory(pid: int | None) -> dict | None:
    """Current and peak memory of the server process (peak is reported on Windows only)."""
    if not pid:
        return None
    import psutil

    info = psutil.Process(pid).memory_info()
    return {"pid": pid, "rss_bytes": info.rss, "peak_bytes": getattr(info, "peak_wset", None)}


def main(argv: list[str] | None = None) -> int:
    from crimkg_assertions import structure as st
    from crimkg_assertions.assertions import extract_assertions
    from crimkg_assertions.corpus import iter_documents
    from crimkg_assertions.io_utils import (
        code_revision,
        console_utf8,
        read_csv,
        utc_now,
        write_csv,
        write_json,
    )

    console_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path, help="key.csv of a sample")
    parser.add_argument("--backend", choices=["server", "llama_cpp", "transformers"],
                        required=True)
    parser.add_argument("--model", required=True,
                        help="model name on the local server, GGUF path or HF cache name")
    parser.add_argument("--url", help="local server endpoint (loopback only)")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--timing", required=True, type=Path)
    parser.add_argument("--cache", type=Path, default=Path("data/llm_cache/answers.jsonl"))
    parser.add_argument("--limit", type=int, help="only the first N assertions (timing runs)")
    parser.add_argument("--server-pid", type=int,
                        help="process id of the local server, to record its peak memory")
    parser.add_argument("--runtime", default="",
                        help="runtime and build of the server, recorded in the timing file")
    args = parser.parse_args(argv)

    import psutil

    key = read_csv(args.key)
    if args.limit:
        key = key[: args.limit]
    wanted = {r["assertion_id"] for r in key}
    t_load = time.perf_counter()
    method = LLMMethod(make_backend(args.backend, args.model, args.url), Cache(args.cache))
    load_seconds = time.perf_counter() - t_load
    rows = []
    for doc in iter_documents(args.corpus, doc_ids={r["doc_id"] for r in key}):
        s = st.analyze(doc.text, doc.court)
        assertions = [a for a in extract_assertions(doc.doc_id, doc.text)
                      if a.assertion_id in wanted]
        for a, p in zip(assertions, method.predict(doc.text, s, assertions), strict=True):
            rows.append({"assertion_id": a.assertion_id, "status": p.status, "rule": p.rule,
                         "final": ""})
    write_csv(args.out, ["assertion_id", "status", "rule", "final"], rows)
    write_json(args.timing, {
        "created_at": utc_now(),
        "backend": args.backend,
        "model": Path(args.model).name,
        "prompt_version": PROMPT_VERSION,
        "assertions": len(rows),
        "model_calls": method.calls,
        "model_load_seconds": load_seconds,
        "inference_seconds": method.seconds,
        "seconds_per_call": method.seconds / method.calls if method.calls else None,
        "seconds_per_call_quantiles": duration_quantiles(method.durations),
        "peak_rss_bytes": psutil.Process().memory_info().rss,
        "server": server_memory(args.server_pid),
        "runtime": args.runtime,
        "code_revision": code_revision(),
        "unclear_answers": sum(r["status"] == UNCLEAR for r in rows),
    })
    print(f"{len(rows)} assertions, {method.calls} model calls")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
