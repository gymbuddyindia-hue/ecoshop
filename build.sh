#!/usr/bin/env bash
# Production build for a same-origin deploy (dashboard served by Django).
# Used as the build command on Render / Railway / any PaaS.
set -o errexit

# 1. Build the React dashboard -> dashboard/dist (base '/static/').
cd dashboard
npm ci
npm run build
cd ..

# 2. Backend: install deps, gather static (dashboard bundle + admin/DRF), migrate.
cd backend
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# 3. First deploy only: create the initial controller if the
#    BOOTSTRAP_CONTROLLER_* env vars are set (idempotent no-op otherwise).
python manage.py bootstrap_controller
