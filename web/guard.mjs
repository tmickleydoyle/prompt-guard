// Pure, synchronous check. No I/O and no secret values in the verdict.
const labeledKey = /\bapi[ _-]?key["']?\s*(?::|=|\bis\b)\s*["']?([a-z0-9_-]{8,})/i;

export function checkPrompt(text, learned = [], teachable = []) {
  if (typeof text !== "string") throw new TypeError("Expected a prompt string");
  const match = labeledKey.exec(text);
  if (match) {
    // Return only a caller-approved, public prefix, never the captured value.
    const prefix = teachable.find(p => match[1].startsWith(p) && match[1].length > p.length);
    return { blocked: true, reason: "label", prefix };
  }
  const prefix = learned.find(p => text.includes(p));
  if (prefix) return { blocked: true, reason: "prefix", prefix };
  return { blocked: false };
}
