#!/usr/bin/env bash
# Start HS Clothes Store (Mac / Linux) -> http://localhost:8000
cd "$(dirname "$0")/backend"
source .venv/bin/activate
echo "Store: http://localhost:8000   Admin block: http://localhost:8000/admin-panel  (admin / admin12345)"
python manage.py runserver 8000
