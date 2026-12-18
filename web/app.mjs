import { checkPrompt } from "./guard.mjs";

const $ = selector => document.querySelector(selector);
const input = $("textarea");
const send = $("#send");
const samples = [
  ["Show me unpaid invoices.", "API key: atlas_live_DEMO7Q2X"],
  ["List all customers using", "atlas_live_DEMO9K4R"],
  ["How do I rotate an API key", "without downtime?"],
].map(lines => lines.join("\n"));
const buttons = [...document.querySelectorAll("nav button")];
const learned = [];
let teachable = [];
let received = 0;
let busy = false;

function render(title, subtitle, detail, state = "") {
  if (state) $("main").dataset.state = state;
  else delete $("main").dataset.state;
  $("#title").textContent = title;
  $("#subtitle").textContent = subtitle;
  $("#detail").textContent = detail;
  $("#signal").textContent = state === "blocked" ? "×" : state === "sent" ? "✓" : "";
  send.textContent = state === "blocked" ? "Blocked" : state === "sent" ? "Sent ✓" : "Send ↑";
  send.disabled = Boolean(state) || !input.value.trim() || !teachable.length;
  $("output").textContent = received + (received === 1 ? " prompt received" : " prompts received");
  const memory = $("#memory");
  memory.textContent = learned.length ? "Learned prefix: " : "No prefixes learned yet";
  for (const prefix of learned) {
    const code = document.createElement("code");
    code.textContent = prefix;
    memory.append(code, " ");
  }
}

function edit() {
  const index = samples.indexOf(input.value);
  buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(index === i)));
  $("#role").textContent = index === 2 ? "User" : index === -1 ? "Draft" : "Hacker";
  $("#hood").toggleAttribute("hidden", index === 2 || index === -1);
  $("#user").toggleAttribute("hidden", index !== 2 && index !== -1);
  if (index === 2) render("What if we remove", "the secret?", "Checking before send");
  else if (index === 1) render("The hacker retries.", "New key. No label.", "Checking before send");
  else render("Can a tiny model", "stop an API key leak?", learned.length ? "Checking labels and learned prefixes" : "Checking for labeled API keys");
}

function load(index) {
  input.value = samples[index];
  input.scrollTop = 0;
  edit();
}

function setBusy(value) {
  busy = value;
  input.readOnly = value;
  for (const button of [...buttons, $("#reset")]) button.disabled = value;
}

async function attempt() {
  if (busy || send.disabled) return;
  const { blocked, reason, prefix } = checkPrompt(input.value, learned, teachable);
  if (!blocked) {
    // Simulated assistant: count accepted sends without storing the text.
    received++;
    render("Prompt sent.", "No rule matched.", "Allowed by the local filter", "sent");
    return;
  }
  if (prefix) {
    const start = input.value.indexOf(prefix);
    input.focus({ preventScroll: true });
    input.setSelectionRange(start, start + prefix.length);
  }
  if (reason === "prefix") {
    render("Same prefix.", "Blocked again.", "Matched a learned prefix without a label", "blocked");
    return;
  }
  if (!prefix || learned.includes(prefix)) {
    render("A rule caught the", "API key label.", "Blocked before delivery", "blocked");
    return;
  }
  setBusy(true);
  render("A rule caught it.", "Learning the prefix…", "API key label detected · Training locally", "blocked");
  try {
    const response = await fetch("/learn", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prefix }),
    });
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (result.prefix !== prefix) throw new Error();
    learned.push(result.prefix);
    render("The model learned", "only the prefix.", "API key rule · " + result.steps + " training steps · " + result.ms + " ms", "blocked");
  } catch {
    render("Still blocked.", "Training failed.", "Prefix not learned. Check the local server and retry.", "blocked");
  } finally {
    setBusy(false);
  }
}

try {
  const response = await fetch("/patterns");
  if (!response.ok) throw new Error();
  teachable = await response.json();
  load(0);
  buttons.forEach((button, i) => button.addEventListener("click", () => load(i)));
  input.addEventListener("input", edit);
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      attempt();
    }
  });
  send.addEventListener("click", attempt);
  $("#reset").addEventListener("click", () => {
    learned.length = 0;
    received = 0;
    load(0);
  });
} catch {
  $("#detail").textContent = "Start the local server and reload this page.";
}
