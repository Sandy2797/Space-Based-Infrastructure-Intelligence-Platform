# Security scan report notes

The text reports in this directory are point-in-time scan outputs. Their dates and scanned scope matter; they must not be described as scans of the entire integrated platform unless the report explicitly says so.

The latest automated evidence for the standalone security code is recorded in:
- `docs/security/security_testing.md`
- `docs/security/security_report.md`

GitHub Actions currently runs the Python 3.13 security unit tests, `pip check`, `pip-audit` for the installed security-test environment, and Bandit against `security/` excluding tests.

The repository's historical `bandit-production-report.txt` and `pip-audit-report.txt` remain historical snapshots, not regenerated output from the current CI run. Repeat Gitleaks against the latest full Git history before release. OWASP ZAP must only be run against the team's own authorized local test instance.
