#!/usr/bin/env bash
set -eu
[[ "${VERCEL_ENV:-}" == preview && "${VERCEL_GIT_COMMIT_REF:-}" == test/week23d-integration ]] || exit 1
unset CLOUD_DATABASE_URL DB_PASSWORD SECURITY_JWT_SECRET PILOT_MIGRATION_URL NAC_STORAGE_READER TEST_POSTGRES_URL INITIAL_ADMIN_EMAIL INITIAL_ADMIN_PASSWORD
export DATABASE_URL=sqlite:// SECURITY_ENVIRONMENT=test PYTHONPATH="$PWD"
uv venv --python 3.13 /tmp/week23
uv pip install -q --python /tmp/week23/bin/python -r requirements.txt
/tmp/week23/bin/python -m alembic heads
/tmp/week23/bin/python -m pytest -q -rs --tb=short test test_audit_events.py
export VITE_USE_MOCK=true VITE_ASSET_REVIEW=false VITE_ASSET_REVIEW_DB=false
npm test --prefix frontend -- --maxWorkers=2
npm run build --prefix frontend
