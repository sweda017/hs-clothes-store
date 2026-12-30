#!/usr/bin/env bash
# Render build step. The React site is already built into backend/frontend_dist.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py seed_clothing --no-admin --if-empty
