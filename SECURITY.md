# Security

Prompt Guard is an educational prototype. Only the current `main` branch is maintained. Do not rely on this code as your sole control for sensitive data.

## Report privately

Do not file a public issue with vulnerability details. Use GitHub's **Security → Report a vulnerability** if available. Otherwise contact [Thomas Mickley-Doyle](https://github.com/tmickleydoyle) privately through the contact links on his profile to arrange disclosure. Include the commit, platform, impact and a minimal reproduction using synthetic inputs only. Never send a credential, personal data, raw logs or a private checkpoint.

## Boundaries

- Run the demo on a trusted machine. It listens only on IPv4 loopback. Do not expose it with port forwarding, a tunnel or a public reverse proxy. Origin and Host checks are not authentication. Other local software can call it.
- Pattern rules and exact prefixes miss many secrets. The model learns public markers and marks text it cannot predict. It is not a classifier of secrets. A browser check is bypassable. Add independent server enforcement before forwarding to any provider.
- The demonstration does not persist prompts. A message that passes the rules is posted to the model on 127.0.0.1 to be scored. The server keeps SHA-256 fingerprints and counts of odd pieces in memory, never the text. Other browser extensions, telemetry, screenshots, clipboard history or a compromised site may still capture them. Use only the included synthetic examples or equivalent test values.
- Install only trusted dependencies. Keep model and tokenizer verification intact. Never point the loader at untrusted files.

If a real key was shared, revoke or rotate it at the issuer. Clearing the demo cannot revoke a credential.
