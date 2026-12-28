#!/usr/bin/env bash
set -eu
if [[ "${VERCEL_GIT_COMMIT_REF:-}" == test/week23b-nbve && "${VERCEL_ENV:-}" == preview ]]; then
  unset CLOUD_DATABASE_URL DB_PASSWORD SECURITY_JWT_SECRET PILOT_MIGRATION_URL NAC_STORAGE_READER
  export DATABASE_URL=sqlite:// SECURITY_ENVIRONMENT=test
  export PYTHONPATH="$PWD"
  uv venv /tmp/week22
  uv pip install -q --python /tmp/week22/bin/python -r api/requirements.txt pytest==9.2.0
  /tmp/week22/bin/python -m alembic heads
  /tmp/week22/bin/python -m pytest -q test/test_nbve_engine.py test/test_nbve_api.py test/test_week23b.py test_audit_events.py test/test_week23_audit.py test/test_cases.py test/test_permit_api.py test/test_permit_service.py --junitxml=/tmp/week22-results.xml
  /tmp/week22/bin/python -c "import xml.etree.ElementTree as ET; print('Week 23B API tests completed', len(ET.parse('/tmp/week22-results.xml').findall('.//testcase')) )"
  VITE_USE_MOCK=true npm test --prefix frontend -- --maxWorkers=2 src/test/week22.test.tsx src/test/pages.test.tsx src/test/rules.test.ts
  VITE_USE_MOCK=true VITE_ASSET_REVIEW=false VITE_ASSET_REVIEW_DB=false npm run build --prefix frontend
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
