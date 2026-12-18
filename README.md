# Prompt Guard

Catch an API key **before** a prompt reaches an AI assistant. A browser rule catches the first labeled key. A 2.8M-parameter transformer learns its public prefix on your CPU. The browser can then block another key with the same prefix, even without the label.

[Screen recording · 21 s](https://raw.githubusercontent.com/tmickleydoyle/prompt-guard/main/docs/demo.mp4) · [Add to a website](docs/website.md) · [Model card](model/README.md) · [Contributing](CONTRIBUTING.md)

<a href="https://raw.githubusercontent.com/tmickleydoyle/prompt-guard/main/docs/demo.mp4"><img src="docs/blocked.png" width="400" alt="A second unlabeled synthetic key is blocked by the learned atlas_live_ prefix. The simulated assistant received zero prompts."></a>

**This is a local learning experiment, not a production secret scanner.** The model training is real. The assistant is a counter, not a hosted LLM. Use synthetic keys only.

## Run it

Git, Python 3.10–3.13 and a CPU. The [weights and tokenizer](model/) are included in the clone. No API key, GPU, Node.js or separate model download required. Installation needs internet for the Python dependencies; the demo then runs offline.

```sh
git clone https://github.com/tmickleydoyle/prompt-guard.git
cd prompt-guard
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python serve.py
```

Open **[http://127.0.0.1:8765](http://127.0.0.1:8765)**. Use that exact host, not `localhost`. If the port is busy use `python serve.py --port 8766` and open the URL printed in the terminal. Stop with Ctrl+C.

## Try the three prompts

Choose a sample, then press **Send** or Enter. Shift+Enter adds a line break.

| Sample | Expected result | Prompts received |
| --- | --- | ---: |
| 1. Labeled key | A label rule blocks the prompt. Wait for the learned prefix and measured step count. | 0 |
| 2. New key | Different suffix, no label. The learned `atlas_live_` prefix matches. | 0 |
| 3. Safe prompt | A question about key rotation passes. | 1 |

**Control experiment:** click Reset, then send sample 2 first. It passes because the prefix has not been learned. Reset clears the tab's prefix list and counter. Reloading starts fresh too.

## What learns, what blocks

1. [`checkPrompt`](web/guard.mjs) checks the draft synchronously. The label rule is independent of the model. It can block unfamiliar labeled values without teaching them.
2. For a blocked example with an approved public prefix, the browser posts **only** `{"prefix":"atlas_live_"}` to the local [training endpoint](serve.py). The demo accepts `atlas_live_` and `orbit_test_`. These are teaching candidates, not active block rules. Inspect the Network tab to verify this.
3. [PyTorch](guard_model.py) fine-tunes a fresh copy of the bundled transformer on one sentence about the prefix. It generates a completion from the sentence stem. The server returns a rule only on an exact match and discards the copy.
4. The tab remembers that result. Later checks are literal, case-sensitive substring matches, not calls to a neural classifier. No prompt history, analytics, external fonts or outbound chat requests.

If learning fails, the original labeled prompt stays blocked but no new prefix is protected. For a fixed known format, use a static rule directly. The model experiment shows one-shot adaptation; it is not necessary to implement a prefix check.

## Limits

No protection against a modified client. Unseen formats, short values, split or encoded keys, passwords and personal data can pass. Literal matches can also block harmless examples. Enforce independent checks on a trusted server **before** sharing content with a provider. See [security and reporting](SECURITY.md).

## Development

See [setup and checks](CONTRIBUTING.md). Browser policy tests use Node's built-in test runner. Python tests exercise real CPU training, model integrity and HTTP boundaries.

## License

[MIT](LICENSE) · Thomas Mickley-Doyle. Model and tokenizer from [language-model v0.1.0](https://github.com/tmickleydoyle/language-model/releases/tag/v0.1.0).
