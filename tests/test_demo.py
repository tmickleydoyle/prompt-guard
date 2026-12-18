import json
import threading
from http.client import HTTPConnection

import pytest
import torch

from guard_model import FLAG_AT, WEIGHTS, Learner, Watch, is_odd, pieces, verify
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


HOST = "zq7-vault.test"
ODD = [
    HOST,
    "neon-walrus-482.test",
    "x9k2.corp-portal.internal",
    "8r7x-29jq.onion",
    "X7mq4V9wQ8b21FjP",
    "d41d8cd98f00b204e9800998ecf8427e",
    "550e8400-e29b-41d4-a716-446655440000",
    "orbit_test_X7mq4V9w",
]
ORDINARY = [
    "github.com",
    "docs.python.org",
    "stackoverflow.com",
    "en.wikipedia.org",
    "docs.example.test",
    "developer.mozilla.org",
    "requirements.txt",
    "docker-compose.yml",
    "authentication",
    "implementation",
    "getUserById",
    "node_modules",
    "all-customers.csv",
    "unpaid-invoices",
]


@pytest.fixture
def watch(learner):
    return Watch(learner)


def test_a_message_is_split_at_spaces_and_url_punctuation():
    text = "See (http://zq7-vault.test:8443/~tmp/export?all=1), then https://zq7-vault.test/archive/2026.zip."
    assert pieces(text) == [HOST, "2026.zip"]


@pytest.mark.parametrize("piece", ODD)
def test_the_model_finds_random_looking_pieces_odd(watch, piece):
    assert is_odd(piece, watch.bits(piece))


@pytest.mark.parametrize("piece", ORDINARY)
def test_common_names_and_words_are_not_odd(watch, piece):
    assert not is_odd(piece, watch.bits(piece))


def test_an_odd_piece_is_counted_once_for_each_message_it_shows_up_in(watch):
    def seen(text):
        return [(sighting["piece"], sighting["seen"]) for sighting in watch.check(text)]

    first = "What's on this page? http://zq7-vault.test:8443/~tmp/export?all=1"
    assert seen(first) == [(HOST, 1)]
    assert seen("Then get https://zq7-vault.test/archive/2026.zip.") == [(HOST, 2)]
    twice = "And (https://zq7-vault.test), again: https://zq7-vault.test/backup"
    assert seen(twice) == [(HOST, 3)]
    assert seen("See https://docs.example.test/guide and https://github.com/a") == []
    assert seen("https://zq8-vault.test/backup") == [("zq8-vault.test", 1)]


def test_only_fingerprints_and_counts_are_kept(watch):
    watch.check("https://zq7-vault.test/a and X7mq4V9wQ8b21FjP")
    assert sorted(watch.seen.values()) == [1, 1]
    assert all(isinstance(key, bytes) and len(key) == 32 for key in watch.seen)
    assert HOST.encode() not in b"".join(watch.seen)


def test_text_the_tokenizer_cannot_represent_is_skipped(watch):
    unreadable = "zq7-vault" + chr(127) + ".test"
    assert watch.bits(unreadable) is None
    assert watch.check(unreadable) == []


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
    for path in ("/", "/style.css", "/app.mjs", "/guard.mjs", "/patterns", "/saved"):
        assert request(server, path)[0] == 200
    assert request(server, "/model/" + WEIGHTS)[0] == 404
    assert request(server, "/", Host="unrelated.example")[0] == 403
    assert request(server, "/saved", Host="unrelated.example")[0] == 403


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


def post(port, path, payload):
    status, body = request(port, path, json.dumps(payload))
    return status, json.loads(body) if body else None


def test_an_odd_pattern_is_held_once_it_keeps_showing_up(server):
    assert post(server, "/reset", {}) == (200, {})
    assert request(server, "/saved") == (200, b"0")

    results = [
        post(server, "/check", {"text": "https://zq7-vault.test/" + path})[1]
        for path in ("a", "b", "c")
    ]
    assert [result["odd"][0]["seen"] for result in results] == [1, 2, 3]
    assert [result["flagged"] for result in results] == [False, False, True]
    assert results[0]["odd"][0]["piece"] == HOST
    assert (results[0]["flag_at"], results[0]["saved"]) == (FLAG_AT, 1)

    status, plain = post(server, "/check", {"text": "How do I rotate an API key?"})
    assert (status, plain["odd"], plain["flagged"]) == (200, [], False)
    assert request(server, "/saved") == (200, b"1")

    assert post(server, "/reset", {}) == (200, {})
    again = post(server, "/check", {"text": "https://zq7-vault.test/a"})[1]
    assert (again["odd"][0]["seen"], again["flagged"]) == (1, False)
    assert post(server, "/reset", {}) == (200, {})


@pytest.mark.parametrize(
    "path, body",
    [
        ("/check", b'{"text":""}'),
        ("/check", b'{"text":["zq7-vault.test"]}'),
        ("/check", b'{"text":"hello","extra":1}'),
        ("/check", json.dumps({"text": "a" * 2001}).encode()),
        ("/check", b"[" * 5000),
        ("/reset", b'{"text":"hello"}'),
    ],
)
def test_refuse_malformed_model_requests(server, path, body):
    assert request(server, path, body) == (400, b"")


@pytest.mark.parametrize("path", ["/check", "/reset"])
def test_model_routes_reject_other_origins(server, path):
    assert request(server, path, b"{}", Origin="https://unrelated.example")[0] == 403
