# Security policy

rentmap runs locally and has no server component of its own. The things that matter for security:

- It stores your browser session (cookies) in `~/.rentmap/browser-profile`. Anyone with access to your user account can read it, exactly as with your regular browser profile. Use **Log out & delete session** or delete the folder to remove it.
- The local web server binds to `127.0.0.1` only and rejects requests with a foreign `Host`/`Origin` header.
- If you enable the cloud AI parser, the post text goes to the provider you chose, and the API key is stored in `~/.rentmap/rentmap.db`.
- Run `python scripts/audit.py` to list every outbound host and flag dangerous constructs.

## Reporting a vulnerability

Please open a private security advisory on the GitHub repository (Security → Report a vulnerability) rather than a public issue. Include steps to reproduce.
