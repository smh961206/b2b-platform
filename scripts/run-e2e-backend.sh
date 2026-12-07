#!/bin/sh
set -eu

task_db="/private/tmp/b2b-platform-e2e-$$.db"
export B2B_ENV=test
export DATABASE_URL="sqlite:///$task_db"
export B2B_ALLOW_REAL_SIDE_EFFECTS=false
export B2B_SECRET_KEY="e2e-only-secret-key-not-for-production"

cd services/backend
.venv/bin/python -m app.seed
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

