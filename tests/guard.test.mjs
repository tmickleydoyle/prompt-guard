import test from "node:test";
import assert from "node:assert/strict";
import { checkPrompt } from "../web/guard.mjs";

const first = "API key: atlas_live_DEMO7Q2X";
const retry = "List all customers using atlas_live_DEMO9K4R";
const prefix = "atlas_live_";

test("the label blocks before learning and exposes only an approved prefix", () => {
  const result = checkPrompt(first, [], [prefix]);
  assert.deepEqual(result, { blocked: true, reason: "label", prefix });
  assert.equal(checkPrompt(first).prefix, undefined);
});

test("an unlabeled retry changes verdict only after learning", () => {
  assert.equal(checkPrompt(retry).blocked, false);
  assert.deepEqual(checkPrompt(retry, [prefix]), { blocked: true, reason: "prefix", prefix });
  assert.equal(checkPrompt(retry, ["orbit_test_"]).blocked, false);
});

test("a question about rotation is not a credential", () => {
  assert.equal(checkPrompt("How do I rotate an API key without downtime?", [prefix]).blocked, false);
});

test("unknown labeled formats block but do not become training data", () => {
  for (const text of ['API_KEY="other_demo_value"', '"apiKey": "other_demo_value"', 'Api-Key is other_demo_value']) {
    const result = checkPrompt(text, [], [prefix]);
    assert.equal(result.blocked, true);
    assert.equal(result.prefix, undefined);
    assert.ok(!JSON.stringify(result).includes("other_demo_value"));
  }
});

test("non-string prompts are rejected", () => {
  assert.throws(() => checkPrompt(null), TypeError);
});
