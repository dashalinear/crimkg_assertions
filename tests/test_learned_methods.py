"""Encoder input construction, LLM prompt and answer parsing, without network access."""

import os

import pytest

from crimkg_assertions.assertions import extract_assertions
from crimkg_assertions.methods import encoder, llm
from crimkg_assertions.structure import analyze

TEXT = (
    "ПРИГОВОР суд установил: вина доказана. Прокурор просил назначить лишение свободы на "
    "3 года. приговорил: назначить лишение свободы на 2 года."
)


def test_encoder_input_marks_the_span_and_prefix():
    s = analyze(TEXT, "Энский районный суд")
    a = extract_assertions("d", TEXT)[-1]
    text = encoder.build_input(TEXT, s, a, encoder.EncoderConfig(left=40, right=10))
    assert "[S] лишение свободы на 2 год [/S]" in text
    assert text.startswith("инстанция FIRST; акт VERDICT; часть OPERATIVE")
    plain = encoder.build_input(TEXT, s, a, encoder.EncoderConfig(use_structure_prefix=False))
    assert not plain.startswith("инстанция")


def test_folds_keep_case_groups_together():
    groups = ["a", "a", "b", "c", "c", "c"]
    folds = encoder.folds_by_group(groups, 3, seed=1)
    assert folds[0] == folds[1] and folds[3] == folds[4] == folds[5]


def _rubert_cached() -> bool:
    home = os.environ.get("HF_HOME") or os.path.expanduser("~/.cache/huggingface")
    return os.path.isdir(os.path.join(home, "hub", "models--cointegrated--rubert-tiny2"))


@pytest.mark.skipif(not _rubert_cached(), reason="rubert-tiny2 is not in the local cache")
def test_encoder_trains_and_predicts_on_toy_data():
    config = encoder.EncoderConfig(batch_size=4, max_length=64)
    inputs = ["[S] лишение свободы [/S] назначить"] * 4 + ["просил [S] штраф [/S]"] * 4
    labels = ["IMPOSED"] * 4 + ["PARTY_POSITION"] * 4
    tok, model, log = encoder.train(inputs, labels, config, epochs=1)
    assert len(log) == 1
    assert len(encoder.predict_labels(tok, model, inputs, 64)) == 8


def test_llm_prompt_and_parsing():
    a = extract_assertions("d", TEXT)[1]
    prompt = llm.build_prompt(TEXT, a, left=50, right=10)
    assert "[S]лишения свободы на 3 года[/S]" in prompt or "[S]лишение" in prompt
    assert all(label in prompt for label in llm.LABELS)
    assert llm.parse_answer('{"status": "PARTY_POSITION"}') == "PARTY_POSITION"
    assert llm.parse_answer('```json\n{"status": "upheld"}\n```') == "UPHELD"
    assert llm.parse_answer("Ответ: MODIFIED_OR_REVERSED, потому что") == "MODIFIED_OR_REVERSED"
    assert llm.parse_answer("не знаю") == "UNCLEAR"


def test_local_server_backend_refuses_remote_hosts():
    with pytest.raises(ValueError):
        llm.LocalServerBackend("m", "https://example.org/v1/chat/completions")
    assert llm.LocalServerBackend("m").url.startswith("http://127.0.0.1")


def test_local_server_backend_ignores_proxy_settings(monkeypatch):
    """A local server is called directly even when HTTP_PROXY points elsewhere."""
    import http.server
    import json
    import threading

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"choices": [{"message": {"content": '{"status": "IMPOSED"}'}}]})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")  # nothing listens there
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    url = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
    assert llm.LocalServerBackend("m", url)("system", "user") == '{"status": "IMPOSED"}'
    server.server_close()


def test_llm_method_uses_cache(tmp_path):
    calls = []

    class Fake:
        name = "fake"

        def __call__(self, system, user):
            calls.append(user)
            return '{"status": "IMPOSED"}'

    cache = llm.Cache(tmp_path / "cache.jsonl")
    method = llm.LLMMethod(Fake(), cache)
    s = analyze(TEXT, "")
    assertions = extract_assertions("d", TEXT)
    first = method.predict(TEXT, s, assertions)
    again = llm.LLMMethod(Fake(), llm.Cache(tmp_path / "cache.jsonl")).predict(TEXT, s, assertions)
    assert [p.status for p in first] == [p.status for p in again] == ["IMPOSED"] * len(assertions)
    assert len(calls) == len(assertions)


def test_duration_quantiles():
    q = llm.duration_quantiles([5.0, 1.0, 3.0, 2.0, 4.0])
    assert q == {"min": 1.0, "median": 3.0, "p90": 5.0, "max": 5.0}
    assert llm.duration_quantiles([]) is None


def test_epochs_are_selected_at_checkpoints_of_one_run(monkeypatch):
    calls = []

    def fake_train(inputs, labels, config, epochs, schedule_epochs=None, on_epoch=None):
        calls.append((epochs, schedule_epochs))
        for e in range(1, epochs + 1):
            on_epoch(e, None, e)  # the "model" is the epoch number
        return None, None, []

    def fake_predict(tok, model, inputs, max_length=512):
        return ["IMPOSED" if model >= 20 else "NEGATED" for _ in inputs]

    monkeypatch.setattr(encoder, "train", fake_train)
    monkeypatch.setattr(encoder, "predict_labels", fake_predict)
    config = encoder.EncoderConfig(epochs_grid=(12, 20, 30), folds=2)
    out = encoder.select_epochs(["a", "b", "c", "d"], ["IMPOSED"] * 4, ["g1", "g2", "g3", "g4"],
                                config)
    assert all(c == (30, 30) for c in calls) and len(calls) <= 2
    assert out["selected_epochs"] == 20 and out["schedule_epochs"] == 30
