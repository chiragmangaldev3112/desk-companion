# Security

This program can read your screen, type, and send messages. Read this before using it.

## What is protected

- **Local server.** It listens on `127.0.0.1` only. A connection needs a secret token (`data/ws_token`, readable by your
  user only), a loopback `Host` header and no web-page `Origin`, so a website you visit cannot drive it.
- **Sending messages.** Every message waits for your approval.
- **Screen control.** Needs your permission. Terminals, password managers, System Settings and apps that can run commands
  are refused; it will not type into a window whose title looks like a sign-in or payment page.
- **Memory.** Remembered facts are encrypted in `data/memory.json`; the key is in the macOS Keychain.
- **Logs.** Speech and message text are not written to logs. `data/audit.log` records tool names and approve/deny, and
  its lines are chained so that edits are detectable.
- **Privacy mode.** Turns off microphone, screen, screen watch, clipboard, web, messaging, calendar, reminders and Claude tasks, and replaces a cloud model with the local one.
- **Screen watch.** Opt-in, stops after 15 minutes, skips blocked apps and sign-in/payment pages, keeps only a short note in memory.
- **API keys.** Read from environment variables or an owner-only `data/provider.env`; never logged, and sent only to their own provider.

## What is not protected

- Screen watch looks at the whole screen, but only checks the front window against the block list. A terminal or password manager that is visible but not in front can appear in what the vision model sees.
- On Windows, the owner-only file permissions used for `data/ws_token`, `data/memory.key` and `data/provider.env` are not enforced the way they are on macOS and Linux.
- Other software running under your user account can read the token and your local data.
- Screen control and tool choice are made by a language model. Text in a web page, message or window can try to steer it
  (prompt injection). Approvals and the block list reduce the damage; they do not remove the risk.
- The block list matches application names. An app that is not on it is not blocked.
- `audit.verify()` does not detect lines removed from the end of the log.
- With a cloud model selected, your conversation and the results of tools it calls are sent to that provider. See [docs/PROVIDERS.md](docs/PROVIDERS.md).
- On systems where the front app cannot be identified (Wayland, or Linux without `xdotool`), screen control and screen watch refuse to run.
- Without an OS credential store (some Linux desktops), the memory key is kept in an owner-only file next to the data, which is weaker than a keychain.
- Screen text is untrusted: a web page can contain instructions aimed at the model. The watch note is labelled as untrusted data, which reduces but does not remove that risk.
- The app is **not** HIPAA, PHI or otherwise compliance certified. Do not use it with regulated data.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting (the repository's **Security** tab) rather than a public issue.
