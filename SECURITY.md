# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1   | No        |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub private vulnerability reporting:
**Security → Report a vulnerability** on https://github.com/yashkkapilesh/pm-bench.

- Acknowledgement within **3 business days**.
- Triage and severity assessment within **7 days**.
- Fix or mitigation for high or critical issues targeted within **30 days**, followed by a
  coordinated disclosure and a CHANGELOG entry crediting the reporter (if desired).

## Scope

In scope: the `pm-bench` CLI and library (`src/pm_bench`), the bundled dataset, the generated
HTML, SVG, JSON, Markdown and text outputs, and the Agent Skill instructions.

Out of scope: vulnerabilities in third-party LLM providers or GitHub-hosted runners.

## Threat model (local-first)

- **Inputs are untrusted.** Datasets, run files, answer files and model replies are parsed as
  JSON only: no `eval`/`exec`, no `pickle`, no shell. Datasets are capped at 8 MiB, run and
  answer files at 16 MiB, stored replies at 4,000 characters, parsed replies at 64 KiB.
- **Stored totals are not trusted.** `leaderboard` and `report` recompute every summary from
  the per-task scores in a run file.
- **Reports are XSS-safe.** Every string from a run file or reply is escaped in the HTML and
  SVG. The HTML has no JavaScript and a strict Content-Security-Policy
  (`default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:`). The SVG
  card has no scripts, links or external images.
- **No network by default.** Only `--provider anthropic|openai|ollama` and `--judge` make
  requests. They send task prompts only, require HTTPS (plain HTTP only for `localhost`) and
  time out after 90 seconds. API keys come from environment variables and are never written
  to run files, logs or reports.
