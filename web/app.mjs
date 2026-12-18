import { checkPrompt } from "./guard.mjs";

const $ = selector => document.querySelector(selector);
const input = $("textarea");
const send = $("#send");
const form = $("form");
const settings = $("details");
const reset = $("button[type=reset]");
const reasons = {
  authUrl: "This link may grant account access.",
  embedded: "There’s a password in this URL.",
  privateKey: "This looks like a private key.",
  authorization: "Remove the authorization token.",
  jwt: "This looks like a JSON web token.",
  session: "Session cookie detected.",
  code: "This looks like a one-time code.",
  label: "This looks like an API key.",
  credential: "Remove the credential from your message.",
};
const learned = [];
let teachable = [];
let received = 0;

// The server that served this page is the only thing the page ever contacts.
async function local(path, payload) {
  const response = await fetch(path, payload && {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

function status(state, notice, detail) {
  $("main").dataset.state = state;
  $("#notice").textContent = notice;
  $("#detail").textContent = detail;
  send.disabled = state === "blocked" || !teachable.length || !input.value.trim();
}

function busy(value) {
  input.readOnly = value;
  reset.disabled = value;
}

function edit() {
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
  status("draft", "", "Local demo · Use synthetic data only");
}

function updateSettings() {
  $("output").textContent = received + (received === 1 ? " demo send" : " demo sends");
  $("#memory").textContent = learned.length ? "Learned: " + learned.join(", ") : "No prefixes learned yet.";
}

function showSaved(count) {
  $("#saved").textContent = count
    ? count + (count === 1 ? " odd pattern saved." : " odd patterns saved.")
    : "No odd patterns saved yet.";
}

function select(text) {
  const start = input.value.indexOf(text);
  if (start >= 0) input.setSelectionRange(start, start + text.length);
}

function deliver(detail) {
  // Simulate delivery without keeping or transmitting the message.
  received++;
  input.value = "";
  edit();
  updateSettings();
  status("sent", "Demo message sent.", detail);
}

// A message the rules allow is read by the model on this machine. It finds the
// odd pieces, and the server counts how many messages each has shown up in.
async function askModel(text) {
  busy(true);
  try {
    const { odd, flagged, flag_at: flagAt, saved } = await local("/check", { text });
    showSaved(saved);
    if (!odd.length) {
      deliver("No external requests.");
      return;
    }
    const top = odd.reduce((a, b) => (b.seen > a.seen ? b : a));
    const bits = top.per_char.toFixed(1) + " bits per character";
    if (flagged) {
      select(top.piece);
      status("blocked", "Not sent. An odd pattern keeps showing up.", "“" + top.piece + "” · seen " + top.seen + " times · " + bits);
    } else if (top.seen === 1) {
      deliver("New odd pattern saved: “" + top.piece + "” · " + bits);
    } else {
      deliver("Odd pattern seen " + top.seen + " times: “" + top.piece + "” · held at " + flagAt);
    }
  } catch {
    status("error", "Not sent. The local model couldn’t read this message.", "Check the local server and try again.");
  } finally {
    busy(false);
  }
}

async function attempt(event) {
  event.preventDefault();
  if (input.readOnly || send.disabled) return;
  const { blocked, reason, prefix } = checkPrompt(input.value, learned, teachable);
  input.focus();
  if (!blocked) {
    await askModel(input.value);
    return;
  }

  if (prefix) select(prefix);
  if (reason === "prefix") {
    status("blocked", "Not sent. Possible access token.", "Matched “" + prefix + "” learned locally.");
    return;
  }
  const warning = "Not sent. " + reasons[reason];
  if (!prefix || learned.includes(prefix)) {
    status("blocked", warning, "Remove the sensitive text and try again.");
    return;
  }
  busy(true);
  status("blocked", warning, "Learning the public prefix locally…");
  try {
    const result = await local("/learn", { prefix });
    if (result.prefix !== prefix) throw new Error();
    learned.push(result.prefix);
    updateSettings();
    status("blocked", warning, "Local 2.8M model learned “" + result.prefix + "” in " + result.steps + " steps · " + result.ms + " ms");
  } catch {
    status("blocked", warning, "The local model couldn’t learn the prefix. Check the server and retry.");
  } finally {
    busy(false);
  }
}

form.addEventListener("submit", attempt);
form.addEventListener("reset", async event => {
  event.preventDefault();
  if (input.readOnly) return;
  busy(true);
  try {
    await local("/reset", {});
    learned.length = 0;
    received = 0;
    settings.open = false;
    input.value = "";
    updateSettings();
    showSaved(0);
    edit();
  } catch {
    status("error", "Couldn’t reset the local model.", "Check the local server and try again.");
  } finally {
    busy(false);
    input.focus();
  }
});
input.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});
document.addEventListener("click", event => {
  if (!settings.contains(event.target)) settings.open = false;
});
settings.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    settings.open = false;
    input.focus();
  }
});

try {
  teachable = await local("/patterns");
  showSaved(await local("/saved"));
  input.addEventListener("input", edit);
  edit();
} catch {
  status("blocked", "Local filter unavailable.", "Start the local server and reload this page.");
}
