#!/usr/bin/env bash
set -eu
# Review branches exercise synthetic records only. Leave the pilot release checks intact.
if [[ "${VERCEL_ENV:-}" == preview && ( "${VERCEL_GIT_COMMIT_REF:-}" == review/week23g-pilot || "${VERCEL_GIT_COMMIT_REF:-}" == feature/week23im-pilot-candidate ) ]]; then
  if [[ -n "${CLOUD_DATABASE_URL:-}${PILOT_MIGRATION_URL:-}${NAC_STORAGE_READER:-}" ]]; then
    echo "Review branch must be isolated from pilot credentials." >&2
    exit 1
  fi
  unset DB_PASSWORD SECURITY_JWT_SECRET TEST_POSTGRES_URL INITIAL_ADMIN_EMAIL INITIAL_ADMIN_PASSWORD
  export DATABASE_URL=sqlite:// SECURITY_ENVIRONMENT=test PYTHONPATH="$PWD"
  uv venv --python 3.13 /tmp/week23g
  uv pip install -q --python /tmp/week23g/bin/python -r requirements.txt -r api/requirements.txt
  /tmp/week23g/bin/python -m alembic heads
  /tmp/week23g/bin/python -m pytest -q -rs --tb=short test
  VITE_USE_MOCK=true npm test --prefix frontend -- --maxWorkers=2
  npm run lint --prefix frontend
  VITE_USE_MOCK=false VITE_API_BASE_URL=/api/v1 VITE_PASSWORD_RECOVERY=false VITE_CHANGE_PASSWORD=false VITE_ASSET_REVIEW=true VITE_ASSET_REVIEW_DB=true npm run build --prefix frontend
  exit 0
fi
if [[ "${VERCEL_ENV:-}" == production || "${VERCEL_GIT_COMMIT_REF:-}" == deploy/vercel-pilot-21k ]]; then
  if command -v uv >/dev/null; then
    uv venv /tmp/infra-admin
    uv pip install --python /tmp/infra-admin/bin/python -r api/requirements.txt
  else
    python3 -m venv /tmp/infra-admin
    /tmp/infra-admin/bin/python -m pip install -r api/requirements.txt
  fi
  /tmp/infra-admin/bin/python -m cloud.check_pilot
  /tmp/infra-admin/bin/python -m cloud.check_imagery
  /tmp/infra-admin/bin/python -m cloud.check_flow
fi
unset NAC_STORAGE_READER INITIAL_ADMIN_EMAIL INITIAL_ADMIN_PASSWORD CLOUD_DATABASE_URL SECURITY_JWT_SECRET PILOT_MIGRATION_URL
VITE_PILOT_TARGET="$VERCEL_ENV" VITE_USE_MOCK=false VITE_API_BASE_URL=/api/v1 VITE_ASSET_REVIEW=true VITE_ASSET_REVIEW_DB=true npm run build --prefix frontend
