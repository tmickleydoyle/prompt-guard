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

test("a sign-in link exposes only its public marker, not the URL or code", () => {
  const prompt = "Open https://id.test/?token=orbit_test_DEMO7Q";
  assert.deepEqual(checkPrompt(prompt, [], ["orbit_test_"]), {
    blocked: true, reason: "authUrl", prefix: "orbit_test_",
  });
  const bare = "Try orbit_test_DEMO8R";
  assert.equal(checkPrompt(bare).blocked, false);
  assert.equal(checkPrompt(bare, ["orbit_test_"]).reason, "prefix");
});

const cases = {
  authUrl: [
    "https://id.test/return?state=abc&code=DEMO1234",
    "https://id.test/#access_token=DEMO1234",
    "https://id.test/#/callback?id_token=DEMO1234",
    "https://id.test/?%74oken=DEMO1234",
    "https://id.test/?auth_token=DEMO1234",
    "https://id.test/?resetToken=DEMO1234",
    "https://id.test/magic-link/DEMO1234",
    "https://id.test/password/reset/DEMO1234",
    "https://docs.test/ then https://files.test/?X-Amz-Signature=DEMO1234",
    "https://files.test/download?sig=DEMO1234",
  ],
  embedded: ["postgres://ava:DEMO1234@db.test/app", "https://user:DEMO1234@id.test"],
  privateKey: ["-----BEGIN PRIVATE KEY-----", "-----BEGIN OPENSSH PRIVATE KEY-----", "-----BEGIN PGP PRIVATE KEY BLOCK-----"],
  authorization: ["Authorization: Bearer DEMO1234", "Authorization: Basic DEMO1234", "Bearer DEMO1234"],
  jwt: ["eyJDEMO1.eyJDEMO2.DEMO1234"],
  session: ["Cookie: app=DEMO1234", "Set-Cookie: sid=DEMO1234; Secure", "session_id=DEMO1234"],
  code: ["verification code: 123456", "OTP is 123456"],
  credential: ['"client_secret": "DEMO1234"', "password=DEMO1234", "refresh_token: DEMO1234"],
};
for (const [reason, examples] of Object.entries(cases)) {
  test("detect " + reason + " without returning a sensitive value", () => {
    for (const text of examples) {
      const result = checkPrompt(text, [], [prefix]);
      assert.deepEqual(result, { blocked: true, reason, prefix: undefined }, text);
    }
  });
}

test("ordinary links, public keys and questions about credentials pass", () => {
  for (const text of [
    "https://id.test/login?return_to=dashboard", "https://docs.test/api?token=",
    "How does Bearer authentication work?", "How do I secure a sign-in link?",
    "-----BEGIN PUBLIC KEY-----", "postgres://db.test/app", "Order number 123456",
  ]) assert.equal(checkPrompt(text, [prefix]).blocked, false, text);
});

test("non-string prompts are rejected", () => {
  assert.throws(() => checkPrompt(null), TypeError);
});
