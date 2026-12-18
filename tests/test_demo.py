import json
import threading
from http.client import HTTPConnection

import pytest
import torch

from guard_model import WEIGHTS, Learner, verify
from serve import PREFIXES, make_server


@pytest.fixture(scope="module")
def learner():
    torch.set_num_threads(2)
    return Learner()


def test_corrupt_checkpoint_rejected_before_loading(tmp_path):
    (tmp_path / WEIGHTS).write_bytes(b"not the released file")
    with pytest.raises(ValueError, match="SHA-256"):
        verify(tmp_path)


@pytest.mark.parametrize("prefix", PREFIXES)
def test_learning_is_real_and_disposable(learner, prefix):
    before = learner.predict(learner.base)
    assert before != prefix
    result = learner.learn(prefix)
    assert result["prefix"] == prefix
    assert 0 < result["steps"] <= 30
    assert learner.predict(learner.base) == before


def test_never_train_on_a_key(learner):
    with pytest.raises(ValueError):
        learner.learn("atlas_live_DEMO7Q2X")


@pytest.fixture(scope="module")
def server(learner):
    with make_server(learner, 0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def request(port, path="/learn", body=None, **headers):
    connection = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        defaults = {
            "Content-Type": "application/json",
            "Origin": f"http://127.0.0.1:{port}",
        }
        connection.request(
            "GET" if body is None else "POST", path, body, defaults | headers
        )
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def test_only_serve_web_assets(server):
    for path in ("/", "/style.css", "/app.mjs", "/guard.mjs", "/patterns"):
        assert request(server, path)[0] == 200
    assert request(server, "/model/" + WEIGHTS)[0] == 404
    assert request(server, "/", Host="unrelated.example")[0] == 403


def test_real_training_endpoint(server):
    status, body = request(server, body=json.dumps({"prefix": PREFIXES[0]}))
    assert status == 200
    result = json.loads(body)
    assert result["prefix"] == PREFIXES[0]
    assert set(result) == {"prefix", "steps", "ms"}


@pytest.mark.parametrize(
    "body",
    [
        b"invalid",
        b"{}",
        b"[]",
        b"a" * 65,
        b'{"prefix":"atlas_live_DEMO"}',
        b'{"prefix":"atlas_live_","text":"DEMO"}',
    ],
)
def test_refuse_non_allowlisted_data(server, body):
    assert request(server, body=body) == (400, b"")


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://unrelated.example"},
        {"Origin": ""},
        {"Host": "unrelated.example"},
    ],
)
def test_reject_foreign_requests(server, headers):
    assert request(server, body=b"{}", **headers)[0] == 403


def test_failed_training_does_not_publish_a_rule(server, learner, monkeypatch):
    def fail(prefix):
        raise RuntimeError("training failed")

    monkeypatch.setattr(learner, "learn", fail)
    assert request(server, body=json.dumps({"prefix": PREFIXES[0]})) == (503, b"")
