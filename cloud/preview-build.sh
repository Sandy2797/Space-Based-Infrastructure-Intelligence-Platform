#!/usr/bin/env bash
set -eu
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
