# Security Policy

- All LLM adapters read credentials strictly from environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) and never log or commit keys.
- Offline golden datasets contain synthetic non-PHI/non-PII data only.
- Report vulnerabilities privately via GitHub Security Advisories.
