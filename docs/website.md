# Add Prompt Guard to a website

There are two separate pieces: an offline model experiment and a browser check. **Only the browser check belongs in your page.** Never expose the local demo server on the internet or have visitors connect to loopback.

The [odd-pattern demo](../README.md#second-demo-an-odd-pattern-that-keeps-showing-up) runs the model on every message, so it needs the model process and is not part of this integration.

## 1. Choose public prefixes

If you know the format, use the prefix directly. To reproduce the model step, [install the project](../README.md#run-it), then run this on your own machine:

```sh
python guard_model.py acme_live_
```

The bundled model trains on that **public prefix only** and returns JSON. Review the returned `prefix` before adding it to your policy. Do not use a model failure to remove existing rules. Never put a complete key in a training command, website bundle or repository.

## 2. Copy the browser module

Copy [web/guard.mjs](../web/guard.mjs) into your site's static assets as `/guard.mjs`. Serve it over HTTPS (or localhost for development) with a JavaScript MIME type. No bundler or Python runtime is needed in the browser. Do not ship the weights or the demo backend to your website.

## 3. Check before the first network call

Adapt this form and module to your page. Replace `/api/chat` with your **own** same-origin backend. Keep your provider's API key there. The form has no input name, starts disabled and has no other sender. If the module fails to load, the prompt cannot be submitted by this form.

```html
<form id="chat">
  <label>Prompt <input id="prompt" required autocomplete="off" spellcheck="false"></label>
  <button disabled>Send</button>
  <output aria-live="polite"></output>
</form>
<script type="module" src="/chat.mjs"></script>
```

Save this as `/chat.mjs`:

```js
import { checkPrompt } from "/guard.mjs";

const prefixes = ["acme_live_", "atlas_live_"]; // reviewed public markers
const form = document.querySelector("#chat");
const button = form.querySelector("button");
const status = form.querySelector("output");
form.addEventListener("submit", async event => {
  event.preventDefault();
  const text = form.querySelector("#prompt").value.trim();
  if (!text || button.disabled) return;
  if (checkPrompt(text, prefixes).blocked) {
    status.textContent = "Not sent. Remove the possible credential.";
    return;
  }
  button.disabled = true;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    status.textContent = response.ok ? "Sent" : "Rejected by server";
  } catch {
    status.textContent = "Delivery uncertain. Check your connection.";
  } finally {
    button.disabled = false;
  }
});
button.disabled = false;
```

Run the same synchronous check in **every** code path that can transmit text: keyboard shortcuts, retries, streaming clients and programmatic sends. Do not send drafts to remote autocomplete, analytics, logging or session replay. A submit handler cannot recall data already sent by those paths.

## 4. Verify in DevTools

Use a local or staging backend and synthetic prompts. In Network, filter for `/api/chat`. Try both Enter and the button.

| Input | Expected requests |
| --- | ---: |
| `API key: unknown_DEMO1234` | 0 — label rule |
| `Look up acme_live_DEMO1234` | 0 — prefix rule |
| `https://id.test/cb?code=DEMO1234` | 0 — authentication URL |
| `postgres://ava:DEMO1234@db.test/app` | 0 — embedded password |
| `Authorization: Bearer DEMO1234` | 0 — authorization header |
| `Cookie: session=DEMO1234` | 0 — cookie header |
| `https://id.test/login?return_to=dashboard` | 1 — no sensitive parameter |
| `How do I rotate an API key?` | 1 |

## 5. Enforce policy on the server

A user controls the browser. On the server independently authorize requests, limit body size and enforce your organization's credential and data classification policies **before** forwarding any prompt. Avoid logging raw bodies, including on rejected requests. Neither this example nor the model detects all secrets. The supplied Python server is an unauthenticated local trainer, not an enforcement proxy.
