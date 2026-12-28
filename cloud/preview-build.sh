#!/usr/bin/env bash
set -eu
if [[ "${VERCEL_ENV:-}" == preview && "${VERCEL_GIT_COMMIT_REF:-}" == deploy/vercel-pilot-21k && -n "${PILOT_MIGRATION_URL:-}" ]]; then
  if command -v uv >/dev/null; then
    uv venv /tmp/infra-migrate
    uv pip install --python /tmp/infra-migrate/bin/python -r api/requirements.txt
  else
    python3 -m venv /tmp/infra-migrate
    /tmp/infra-migrate/bin/python -m pip install -r api/requirements.txt
  fi
  /tmp/infra-migrate/bin/python -m cloud.preview_migrate
fi
unset CLOUD_DATABASE_URL SECURITY_JWT_SECRET PILOT_MIGRATION_URL
VITE_USE_MOCK=false VITE_API_BASE_URL=/api/v1 VITE_ASSET_REVIEW=true VITE_ASSET_REVIEW_DB=true npm run build --prefix frontend
