"""Adapt a disposable copy of the released transformer to one public prefix."""

import argparse
import copy
import hashlib
import json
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


class Result(TypedDict):
    prefix: str
    steps: int
    ms: int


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", help="Public prefix only, never a key")
    torch.set_num_threads(4)
    print(json.dumps(Learner().learn(parser.parse_args().prefix)))
