# Contributing

Discuss changes to the detection policy or model in an issue first. For a vulnerability, follow [SECURITY.md](SECURITY.md) instead. Read our [code of conduct](CODE_OF_CONDUCT.md).

## Setup

Fork and clone the repo. Use Git, Python 3.10–3.13 and Node.js 20+ (tests only). Run from the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m mypy
python -m pytest -q
node --test tests/guard.test.mjs
```

The Python suite loads the bundled weights, trains disposable copies on CPU and starts a loopback server on an ephemeral port. It needs no API tokens. The browser module has no runtime dependencies.

For UI changes, run `python serve.py`, repeat the [six samples and reset control](README.md#try-the-six-prompts) and the [odd-pattern checks](README.md#check-it-yourself), check mobile layout and test both Enter and Send. Confirm in DevTools that `/learn` gets only a public prefix, that `/check` goes to 127.0.0.1, and that a message blocked by a rule is not posted at all. For website changes, repeat [the integration checks](docs/website.md#4-verify-in-devtools).

## Pull requests

- Keep changes focused. Explain what fails today and what should happen instead.
- Include a regression test for a blocked example and a benign counterexample. Use invented data only. Do not upload prompt logs, private screenshots, environment files or personal checkpoints.
- Keep the browser check synchronous and free of I/O. Never send a draft anywhere but the model on this machine. Document changes to false positives and false negatives.
- For a model update include provenance, license, upstream checksums and reproduction steps. Never commit optimizer state.
- List checks run and any remaining limitations. Contributions are under [MIT](LICENSE).
