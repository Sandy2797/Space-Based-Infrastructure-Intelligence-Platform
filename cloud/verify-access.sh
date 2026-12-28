set -eu
test "$VERCEL_ENV" = preview
unset TEST_POSTGRES_URL DB_PASSWORD CLOUD_DATABASE_URL PILOT_MIGRATION_URL SECURITY_JWT_SECRET
export SECURITY_ENVIRONMENT=test DATABASE_URL=sqlite://
uv venv --python 3.13 /tmp/access
uv pip install -q --python /tmp/access/bin/python -r cloud/access-requirements.txt
/tmp/access/bin/python -m alembic heads
/tmp/access/bin/python -m pytest -q -rs --tb=short
mkdir -p checks
echo 'Synthetic access checks passed.' > checks/index.html
