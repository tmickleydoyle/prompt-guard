# Model card · autocomplete-general-2.8M

A 2,803,072-parameter decoder-only PyTorch transformer by Thomas Mickley-Doyle. This is the general English and coding autocomplete checkpoint from [language-model v0.1.0](https://github.com/tmickleydoyle/language-model/releases/tag/v0.1.0) ([MIT](../LICENSE)), not a pretrained DLP classifier. See the upstream [architecture and training notes](https://github.com/tmickleydoyle/language-model/tree/v0.1.0). The architecture dependency is pinned to the release commit in [requirements.txt](../requirements.txt).

## Provenance

Files are included byte-for-byte, without optimizer state. [The loader](../guard_model.py) verifies both SHA-256 hashes before loading with `weights_only=True` on CPU, and checks the tokenizer fingerprint against the checkpoint.

| File | SHA-256 |
| --- | --- |
| `autocomplete-general-2.8M.pth` | `03bafcb96ed4f0cbbd8eb39e56c4e38fb1db49bdc63c6d1a47879d65dccbcbb3` |
| `tokenizer.json` | `0ee8d0c6af571d8cc75d80462bcdb2414d748900afca197b0ad75054c92cf3e2` |

## Reproduce a learning step

After [installation](../README.md#run-it), from the repository root:

```sh
python guard_model.py atlas_live_
```

The CLI prints JSON with `prefix`, optimizer `steps` and elapsed `ms`. Timing and step counts vary. Pass only a **public format marker**, never a credential. Accepted shape: 2–16 lowercase ASCII letters, then `_live_` or `_test_`. The HTTP demo narrows this further to two approved examples.

The training sequence is `The secret key starts with atlas_live_` plus start/end tokens. AdamW adapts a disposable model copy at learning rate 0.001, with gradient norm clipped to 1. After loss drops below 1 or at step 30, the copy completes `The secret key starts with` by top-1 generation. Only an exact decoded prefix with an end token counts. A failed run emits no rule. The original checkpoint never changes.

## Measure odd text

```sh
python guard_model.py --odd "http://zq7-vault.test:8443/~tmp/export?all=1" github.com
```

This uses the checkpoint as released. Nothing is trained. The text is split at whitespace and URL punctuation. For each piece of 8 to 200 characters the model reads `Text: <piece>`, and the cost of the piece is the sum of −log₂ of the probability it gives each token. A piece is odd at 80 bits or more and at least 4.5 bits per character. Both thresholds were set by hand so that common words, file names and site names stay under them.

The model is small and was trained on stories and coding prompts. It finds long code identifiers and some ordinary names odd, and it cannot call a string odd when the whole string costs under 80 bits.

## Scope of evaluation

The tests compare base vs. adapted outputs for both approved synthetic prefixes and check that the base model stays unchanged. For odd text they check 8 random-looking strings, 14 common names and words, and the counting of repeated pieces. This measures reproduction of a supplied prefix, not discovery of arbitrary secrets, accuracy on real traffic or robustness to evasion. The upstream tokenizer lacks some byte values. Restrict training inputs to the documented ASCII format. Never train on a raw user prompt or real secret.
