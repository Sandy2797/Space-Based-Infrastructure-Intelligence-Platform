set -eu
test "$VERCEL_ENV" = preview
unset DB_PASSWORD CLOUD_DATABASE_URL PILOT_MIGRATION_URL SECURITY_JWT_SECRET
export SECURITY_ENVIRONMENT=test DATABASE_URL=sqlite://
uv venv /tmp/access
uv pip install -q --python /tmp/access/bin/python -r cloud/access-requirements.txt
/tmp/access/bin/python -m pytest -q test/test_auth_routes.py test/test_security_primitives.py test/test_cases.py test/test_nbve_engine.py test/test_nbve_api.py test/test_week23b.py
mkdir -p checks
echo 'Synthetic access checks passed.' > checks/index.html
