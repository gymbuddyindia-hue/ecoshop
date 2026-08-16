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

# Shared cache table for the login throttle / lockout counters when no Redis is
# configured (multi-worker safe). Idempotent no-op if it already exists, or if
# the cache is Redis/in-memory instead.
python manage.py createcachetable

# Clear out refresh tokens that have already expired.
#
# Every sign-in and every token refresh writes a row, and rotation means an
# active phone writes one every few minutes. Nothing ever removed them, so two
# tables grew forever against a free database quota for no benefit: an expired
# token is not evidence of anything.
#
# Here rather than on a timer because the free hosting plan has no scheduler.
# It therefore runs when the software is deployed. If a long time passes with
# no deploy, a Manual Deploy from the Render dashboard is enough to run it.
python manage.py flushexpiredtokens

# 3. First deploy only: create the initial controller if the
#    BOOTSTRAP_CONTROLLER_* env vars are set (idempotent no-op otherwise).
python manage.py bootstrap_controller
