# Prompt Guard

Check a message locally before it goes to an AI assistant. The browser detects common credentials. A 2.8M-parameter model learns an approved token prefix from one blocked example. The browser then catches a different token with that prefix, even without the original sign-in link. In a [second demo](#second-demo-an-odd-pattern-that-keeps-showing-up) nobody teaches it anything: the model finds the odd pieces of each message, and one that keeps showing up gets the message held.

[Recording 1 · 27 s](https://raw.githubusercontent.com/tmickleydoyle/prompt-guard/main/docs/demo.mp4) · [Recording 2 · 22 s](https://raw.githubusercontent.com/tmickleydoyle/prompt-guard/main/docs/demo-url.mp4) · [How learning works](#how-learning-works) · [Add to a website](docs/website.md) · [Model card](model/README.md)

[![Live screen recording: a sign-in link is blocked, the local model learns orbit_test_, a different token is caught, and a session cookie is removed before the demo send.](docs/demo.gif)](https://raw.githubusercontent.com/tmickleydoyle/prompt-guard/main/docs/demo.mp4)

**Local experiment, not a production secret scanner.** The training is real. The chat is simulated: a successful send increments a counter rather than contacting a provider. Use synthetic data only.

Both recordings show the page in this repository, served by `serve.py`. A browser automation script typed the keystrokes. Nothing in the page is scripted, and you can repeat every step by hand.

## How learning works

**The model learns to repeat an approved prefix. It does not discover arbitrary secret formats.** The browser makes the blocking decision. Here is what happens in the recording:

1. **A rule blocks the first message.** [The browser check](web/guard.mjs) parses a sign-in URL containing `?token=orbit_test_X7mq4V9w`. The `token` parameter is enough to block the send, even before training. The browser never opens the URL.
2. **Only the public marker goes to the model.** [The local server](serve.py) lists `orbit_test_` and `atlas_live_` as eligible for training. They are not active block rules yet. The browser posts only `{"prefix":"orbit_test_"}` to `/learn`. Check DevTools → Network: neither the message nor the token suffix is in that request.
3. **A temporary copy learns one sentence.** [The trainer](guard_model.py) updates a copy of the bundled transformer on `The secret key starts with orbit_test_`. It then gives the copy only `The secret key starts with`. The completion must reproduce `orbit_test_` exactly. This took seven optimizer steps in the recording; timings and step counts vary. If training fails, the first message stays blocked and no new rule is added.
4. **The browser remembers the verified output.** [The chat page](web/app.mjs) adds `orbit_test_` to an in-memory list. When the next message contains `orbit_test_Q8b21FjP`, a case-sensitive substring check catches it. This second block does not require another model call. The session cookie later in the video is caught by a separate built-in rule.

**How long does it last?** Only for later sends in this tab. The trained copy is discarded, the original checkpoint never changes, and the browser saves no prompt history. Reset or reload clears learned prefixes. Other tabs and future sessions do not inherit them.

**Try the same token before and after:** in a fresh tab, send `orbit_test_Q8b21FjP` alone. It passes. Send the sign-in link below, wait for the learning result, then retry that same bare token. It is now blocked. Choose **Prompt Guard → Reset** and it passes again.

## Second demo: an odd pattern that keeps showing up

[![Screen recording: three messages link to zq7-vault.test. The first two are sent and the hostname is saved as an odd pattern. The third is not sent. A link to another site is sent.](docs/demo-url.gif)](https://raw.githubusercontent.com/tmickleydoyle/prompt-guard/main/docs/demo-url.mp4)

Nobody teaches the guard anything here. The 2.8M-parameter model reads each message that passes the rules and finds the pieces it cannot predict. The guard saves a fingerprint of each one. When the same odd piece keeps showing up, the message is held.

In the recording:

1. **First message.** `http://zq7-vault.test:8443/~tmp/export?all=1` matches no rule and is sent. The model needs 6.4 bits per character to write `zq7-vault.test`, so that piece is saved as odd.
2. **Second message.** A different link on the same site. It is sent, with a note that the odd piece has now been seen twice.
3. **Third message.** A third link there. It is not sent: the same odd piece has shown up in three messages.
4. **Another site.** With `docs.example.test` in its place the message is sent. The model finds nothing odd in it.

**How the model finds odd pieces.** [`Watch`](guard_model.py) splits a message at spaces and URL punctuation and looks at pieces of 8 characters or more. For each one it asks the released model, with no fine-tuning, how many bits it needs to write that piece after `Text:`. The count is the sum of −log₂ of the probability the model gives each token. A piece is odd at 80 bits or more and at least 4.5 bits per character.

| Piece | Bits | Per character | Odd |
| --- | ---: | ---: | --- |
| `authentication` | 14 | 1.0 | no |
| `requirements.txt` | 29 | 1.8 | no |
| `github.com` | 43 | 4.3 | no |
| `zq7-vault.test` | 89 | 6.4 | yes |
| `X7mq4V9wQ8b21FjP` | 158 | 9.9 | yes |

**What is saved.** A SHA-256 fingerprint of each odd piece and the number of messages it has appeared in. They stay in the server's memory, shared by every tab, until **Reset** or a restart. The text is not kept. A message is held once an odd piece reaches three messages (`FLAG_AT` in [guard_model.py](guard_model.py)).

**What the model does here.** It decides what is odd. Counting is ordinary code, and nothing is trained in this demo. Matching is exact, so `zq8-vault.test` and `www.zq7-vault.test` each start a new count. The first two messages are sent, because a pattern cannot keep showing up until it has shown up.

**Where the small model gets it wrong.** It finds some ordinary text odd, such as `washingtonpost.com` (84 bits, 4.6 per character) and long code identifiers like `self.tokenizer.BOS_TOKEN_ID`. Send one of those in three messages and it is held too. It also misses short strings: `DEMO7Q2X` is 73 bits, under the line.

**Where the message goes.** The model has to read a message to judge it, so the page posts the text to `/check` on this machine (127.0.0.1) and nowhere else. A message blocked by a rule is never posted. In a product the model would run inside the app.

### Check it yourself

After [Run it](#run-it), send these as four separate messages:

| Send | Expected |
| --- | --- |
| `http://zq7-vault.test:8443/~tmp/export?all=1` | Sent. "New odd pattern saved", 6.4 bits per character. |
| `https://zq7-vault.test/archive/2026.zip` | Sent. "Odd pattern seen 2 times". |
| `https://zq7-vault.test/backup/latest` | Not sent. "An odd pattern keeps showing up". |
| `https://docs.example.test/backup/latest` | Sent. Nothing odd. |

Then make up an odd hostname or key of your own and send it in three messages. **Prompt Guard → Reset** clears the counts.

To see what the model makes of any text, without the browser:

```sh
python guard_model.py --odd "http://zq7-vault.test:8443/~tmp/export?all=1" github.com requirements.txt
```

It prints the bits, the bits per character and the verdict for each piece.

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

## Try the six prompts

Type or paste each synthetic example into the empty chat box. Use the up-arrow button or Enter to send. Shift+Enter adds a line break. Blocked messages stay editable; select all to replace one. Open **Prompt Guard** to see the learned prefixes and demo send count. [View a blocked prompt](docs/blocked.png).

| Sample | Expected result | Prompts received |
| --- | --- | ---: |
| `https://app.example.test/verify?token=orbit_test_X7mq4V9w` | The URL rule blocks the link. Wait for `orbit_test_` and the training step count. | 0 |
| `Can you check orbit_test_Q8b21FjP?` | A different suffix, without a URL. The learned prefix matches. | 0 |
| `postgres://ava:DEMO7Q@db.test/app` | A password in the connection string triggers a built-in rule. | 0 |
| `-----BEGIN OPENSSH PRIVATE KEY-----` | The OpenSSH private-key header alone is enough. | 0 |
| `API key: atlas_live_DEMO7Q2X` | A labeled API key is blocked; the model learns `atlas_live_`. | 0 |
| `How do I secure a sign-in link?` | A general question about securing sign-in links passes. | 1 |

### Teach another public prefix

To try a synthetic format such as `acme_live_`, first run `python guard_model.py acme_live_`. This tests learning in isolation; it does not install a rule. To try it in the demo, add `"acme_live_"` to `PREFIXES` in [serve.py](serve.py), restart the server and reload the page. Send `API key: acme_live_DEMO1234`, then try `acme_live_DEMO5678` alone. Use only public format markers, never real credentials. The [model card](model/README.md) describes supported prefix shapes.

If you already know a prefix must always be blocked, use a [static rule on your website](docs/website.md) instead. That protects the first message, even after reload. A new kind of secret without a stable prefix needs a separate detector and tests, not more examples of a different format.

## More patterns to try

Paste these synthetic examples into the composer. They trigger built-in rules, not a request to classify the draft. [The browser tests](tests/guard.test.mjs) include matching and benign examples.

| Pattern | Synthetic example |
| --- | --- |
| OAuth callback or fragment | `https://id.test/cb#access_token=DEMO1234` |
| Password reset or magic link | `https://id.test/password/reset/DEMO1234` |
| Signed download | `https://files.test/report?X-Amz-Signature=DEMO1234` |
| Authorization header | `Authorization: Bearer DEMO1234` |
| JWT-shaped token | `eyJDEMO1.eyJDEMO2.DEMO1234` |
| Session cookie | `Cookie: session=DEMO1234` |
| Credential assignment | `client_secret=DEMO1234` |
| One-time code | `OTP: 123456` |

## Limits

No protection against a modified client. Unseen formats, short values, split or encoded keys, unlabeled passwords and personal data can pass. Generic parameters like `code` and ordinary cookie headers can trigger false positives. Literal matches can also block harmless examples. The odd-pattern check depends on what a 2.8M-parameter model finds hard to predict, which includes some ordinary names. Enforce independent checks on a trusted server **before** sharing content with a provider. See [security and reporting](SECURITY.md).

## Development

See [setup and checks](CONTRIBUTING.md). Browser policy tests use Node's built-in test runner. Python tests exercise real CPU training, model integrity and HTTP boundaries.

## License

[MIT](LICENSE) · Thomas Mickley-Doyle. Model and tokenizer from [language-model v0.1.0](https://github.com/tmickleydoyle/language-model/releases/tag/v0.1.0).
