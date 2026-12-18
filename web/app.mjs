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

function status(state, notice, detail) {
  $("main").dataset.state = state;
  $("#notice").textContent = notice;
  $("#detail").textContent = detail;
  send.disabled = state === "blocked" || !teachable.length || !input.value.trim();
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

async function attempt(event) {
  event.preventDefault();
  if (input.readOnly || send.disabled) return;
  const { blocked, reason, prefix } = checkPrompt(input.value, learned, teachable);
  input.focus();
  if (!blocked) {
    // Simulate delivery without keeping or transmitting the message.
    received++;
    input.value = "";
    edit();
    updateSettings();
    status("sent", "Demo message sent.", "No external requests.");
    return;
  }

  if (prefix) {
    const start = input.value.indexOf(prefix);
    if (start >= 0) input.setSelectionRange(start, start + prefix.length);
  }
  if (reason === "prefix") {
    status("blocked", "Not sent. Possible access token.", "Matched “" + prefix + "” learned locally.");
    return;
  }
  const warning = "Not sent. " + reasons[reason];
  if (!prefix || learned.includes(prefix)) {
    status("blocked", warning, "Remove the sensitive text and try again.");
    return;
  }
  input.readOnly = true;
  reset.disabled = true;
  status("blocked", warning, "Learning the public prefix locally…");
  try {
    const response = await fetch("/learn", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prefix }),
    });
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (result.prefix !== prefix) throw new Error();
    learned.push(result.prefix);
    updateSettings();
    status("blocked", warning, "Local 2.8M model learned “" + result.prefix + "” in " + result.steps + " steps · " + result.ms + " ms");
  } catch {
    status("blocked", warning, "The local model couldn’t learn the prefix. Check the server and retry.");
  } finally {
    input.readOnly = false;
    reset.disabled = false;
  }
}

form.addEventListener("submit", attempt);
form.addEventListener("reset", event => {
  event.preventDefault();
  if (input.readOnly) return;
  learned.length = 0;
  received = 0;
  settings.open = false;
  input.value = "";
  updateSettings();
  edit();
  input.focus();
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
  const response = await fetch("/patterns");
  if (!response.ok) throw new Error();
  teachable = await response.json();
  input.addEventListener("input", edit);
  edit();
} catch {
  status("blocked", "Local filter unavailable.", "Start the local server and reload this page.");
}
