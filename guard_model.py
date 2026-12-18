"""Use the released transformer to learn a public prefix or to spot odd text.

Learner adapts a disposable copy to one public prefix. Watch measures how hard
each piece of a message is for the released model to predict, and counts the
odd ones.
"""

import argparse
import copy
import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import TypedDict

import torch
from language_model.config import Config
from language_model.model.gpt import GPTLanguageModel
from language_model.tokenizer_hf import HFTokenizer

MODEL = Path(__file__).parent / "model"
WEIGHTS = "autocomplete-general-2.8M.pth"
DIGESTS = {
    WEIGHTS: "03bafcb96ed4f0cbbd8eb39e56c4e38fb1db49bdc63c6d1a47879d65dccbcbb3",
    "tokenizer.json": "0ee8d0c6af571d8cc75d80462bcdb2414d748900afca197b0ad75054c92cf3e2",
}
QUERY = "The secret key starts with"
ODD_STEM = "Text:"
SEPARATORS = re.compile(r"""[\s/:?&=#@,;()\[\]{}<>"'|\\`*]+""")
EDGES = re.compile(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$")
MIN_CHARS, MAX_CHARS = 8, 200
# A piece is odd when the released model needs at least this many bits to write
# it, and this many for each character. Common words and site names stay under.
ODD_BITS = 80.0
ODD_BITS_PER_CHAR = 4.5
FLAG_AT = 3  # messages an odd piece has shown up in
MAX_SAVED = 10_000


class Result(TypedDict):
    prefix: str
    steps: int
    ms: int


class Sighting(TypedDict):
    piece: str
    bits: float
    per_char: float
    seen: int


def verify(directory: Path) -> None:
    for name, expected in DIGESTS.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch: {name}")


class Learner:
    def __init__(self) -> None:
        verify(MODEL)
        checkpoint = torch.load(MODEL / WEIGHTS, map_location="cpu", weights_only=True)
        config = Config.from_dict(checkpoint["config"])
        config.device = "cpu"
        self.tokenizer = HFTokenizer(MODEL)
        self.tokenizer.check_fingerprint(checkpoint["tokenizer"], WEIGHTS)
        self.base = GPTLanguageModel(config)
        self.base.load_state_dict(checkpoint["model_state_dict"])
        self.base.eval()

    def predict(self, model: GPTLanguageModel) -> str:
        tok = self.tokenizer
        context = [tok.BOS_TOKEN_ID, *tok.encode(QUERY)]
        result = model.generate(
            [context], max_new_tokens=32, top_k=1, eos_token_id=tok.EOS_TOKEN_ID
        )
        tail = result[0, len(context) :].tolist()
        if not tail or tail[-1] != tok.EOS_TOKEN_ID:
            return ""
        return str(tok.decode(tail[:-1])).strip()

    def learn(self, prefix: str) -> Result:
        if not re.fullmatch("[a-z]{2,16}_(live|test)_", prefix):
            raise ValueError("Expected a public prefix such as atlas_live_")
        start = time.perf_counter()
        tok = self.tokenizer
        # The training sequence contains no draft or secret suffix.
        ids = [tok.BOS_TOKEN_ID, *tok.encode(f"{QUERY} {prefix}"), tok.EOS_TOKEN_ID]
        batch = torch.tensor([ids], dtype=torch.long)
        model = copy.deepcopy(self.base)
        optimizer = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=0)
        for step in range(1, 31):
            model.train()
            optimizer.zero_grad()
            _, loss = model(batch[:, :-1], batch[:, 1:])
            assert loss is not None
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            if loss.item() < 1.0 or step == 30:
                prediction = self.predict(model)
                if prediction == prefix:
                    return {
                        "prefix": prediction,
                        "steps": step,
                        "ms": round(1000 * (time.perf_counter() - start)),
                    }
        raise RuntimeError("Model did not reproduce the prefix")


def pieces(text: str) -> list[str]:
    """The parts of a message between spaces and URL punctuation, each once."""
    parts = (EDGES.sub("", part)[:MAX_CHARS] for part in SEPARATORS.split(text))
    return list(dict.fromkeys(part for part in parts if len(part) >= MIN_CHARS))


def is_odd(piece: str, bits: float) -> bool:
    return bits >= ODD_BITS and bits / len(piece) >= ODD_BITS_PER_CHAR


class Watch:
    """Counts the odd pieces of messages: ones the released model cannot predict.

    Only SHA-256 fingerprints and counts are kept, and only in memory.
    """

    def __init__(self, learner: Learner) -> None:
        self.learner = learner
        self.seen: dict[bytes, int] = {}
        self._stem = learner.tokenizer.encode(ODD_STEM)

    def bits(self, piece: str) -> float | None:
        """Bits the released model needs to write the piece after the stem."""
        tok = self.learner.tokenizer
        text = f"{ODD_STEM} {piece}"
        ids = tok.encode(text)
        start = len(self._stem)
        # The released tokenizer drops characters it never saw in training.
        if tok.decode(ids) != text or ids[:start] != self._stem:
            return None
        batch = torch.tensor([[tok.BOS_TOKEN_ID, *ids]], dtype=torch.long)
        with torch.no_grad():
            logits, _ = self.learner.base(batch[:, :-1])
        assert logits is not None
        expected = logits[0, start:].float().log_softmax(dim=-1)
        written = expected.gather(1, batch[0, start + 1 :, None])
        return float(-written.sum() / math.log(2))

    def check(self, text: str) -> list[Sighting]:
        """Count this message's odd pieces; returns them with their new counts."""
        sightings: list[Sighting] = []
        for piece in pieces(text):
            bits = self.bits(piece)
            if bits is None or not is_odd(piece, bits):
                continue
            fingerprint = hashlib.sha256(piece.encode()).digest()
            # Moved to the end, so the pieces seen longest ago are dropped first.
            seen = self.seen.pop(fingerprint, 0) + 1
            self.seen[fingerprint] = seen
            sightings.append(
                {
                    "piece": piece,
                    "bits": bits,
                    "per_char": bits / len(piece),
                    "seen": seen,
                }
            )
        for fingerprint in list(self.seen)[:-MAX_SAVED]:
            del self.seen[fingerprint]
        return sightings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", nargs="?", help="Public prefix only, never a key")
    parser.add_argument(
        "--odd", nargs="+", metavar="TEXT", help="Measure the pieces of this text"
    )
    args = parser.parse_args()
    if (args.prefix is None) == (args.odd is None):
        parser.error("pass either a prefix or --odd")
    torch.set_num_threads(4)
    learner = Learner()
    if args.odd is None:
        print(json.dumps(learner.learn(args.prefix)))
    else:
        watch = Watch(learner)
        for piece in pieces(" ".join(args.odd)):
            bits = watch.bits(piece)
            if bits is None:
                print(json.dumps({"piece": piece, "bits": None, "odd": False}))
                continue
            row = {
                "piece": piece,
                "bits": round(bits),
                "per_char": round(bits / len(piece), 1),
                "odd": is_odd(piece, bits),
            }
            print(json.dumps(row))
