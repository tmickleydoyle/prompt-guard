// Synchronous only: parsing a URL never opens it or sends a draft anywhere.
const sensitiveParam = /^(?:(?:access|refresh|auth|id|reset|confirmation|session|login|magic)[_-]?token|token|jwt|auth|code|key|api_key|apikey|password|secret|client_secret|signature|sig|x-amz-signature|x-goog-signature|session_id|ticket|samlresponse)$/i;
const secretPath = /\/(?:magic[-_]?link|reset[-_]?password|password\/reset|verify[-_]?email|invite)\/([^/?#]{8,})/i;
const credentials = [
  ["privateKey", /-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY(?: BLOCK)?-----/i],
  ["authorization", /\b(?:authorization\s*:\s*(?:basic|bearer)|bearer(?=\s+\S*[._~+0-9\/-]))\s+([a-z0-9._~+\/-]{8,}=*)/i],
  ["jwt", /\beyJ[\w-]{5,}\.eyJ[\w-]{5,}\.[\w-]{8,}/],
  ["session", /\b(?:set-cookie|cookie)\s*:\s*[^\s=;]+=[^\s;]+/i],
  ["session", /\b(?:session(?:id|_id)?|sid|phpsessid|jsessionid)\s*=\s*([^\s;]{8,})/i],
  ["code", /\b(?:otp|mfa code|verification code|one[- ]time (?:code|password))\s*(?:[:=]|is\b)?\s*\d{6,8}\b/i],
  ["label", /\bapi[ _-]?key["']?\s*(?::|=|\bis\b)\s*["']?([a-z0-9_-]{8,})/i],
  ["credential", /\b(?:password|passwd|client[_ -]?secret|access[_ -]?token|refresh[_ -]?token|auth[_ -]?token|aws_secret_access_key)["']?\s*[:=]\s*["']?([^\s"',;]{6,})/i],
];

// Only caller-approved public markers may be returned. Never include a match.
function block(reason, value, teachable) {
  const prefix = value && teachable.find(p => value.startsWith(p) && value.length > p.length);
  return { blocked: true, reason, prefix };
}

function checkUrls(text, teachable) {
  for (const [raw] of text.matchAll(/\b[a-z][a-z0-9+.-]{0,31}:\/\/[^\s<>"']+/gi)) {
    let url;
    try {
      url = new URL(raw);
    } catch {
      continue;
    }
    if (url.password) return block("embedded", undefined, teachable);
    const fragment = url.hash.slice(1).split("?").pop();
    for (const params of [url.searchParams, new URLSearchParams(fragment)]) {
      for (const [key, value] of params) {
        if (value && sensitiveParam.test(key)) return block("authUrl", value, teachable);
      }
    }
    const path = secretPath.exec(url.pathname);
    if (path) return block("authUrl", path[1], teachable);
  }
}

export function checkPrompt(text, learned = [], teachable = []) {
  if (typeof text !== "string") throw new TypeError("Expected a prompt string");
  const url = checkUrls(text, teachable);
  if (url) return url;
  for (const [reason, pattern] of credentials) {
    const match = pattern.exec(text);
    if (match) return block(reason, match[1], teachable);
  }
  const prefix = learned.find(p => text.includes(p));
  if (prefix) return { blocked: true, reason: "prefix", prefix };
  return { blocked: false };
}
