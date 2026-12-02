# Contributing

1. Fork, then `pip install -e ".[dev]"` and `python -m playwright install chromium`.
2. Run `python scripts/audit.py` and `python -m pytest -q` before opening a PR.
3. Never commit personal data: databases (`*.db`), exports (`data_*.json`), cookies, API keys or real group links/IDs. Use fake values in tests.
4. Keep PRs focused; add a test for new parsing rules or languages.

Security issues: see [SECURITY.md](SECURITY.md).
