#!/usr/bin/env bash
# One-time setup (Mac / Linux): virtual env, packages, database, demo data.
set -e
cd "$(dirname "$0")/backend"
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
python manage.py migrate
python manage.py seed_clothing
echo ""
echo "Setup complete. Start the store with:  ./start.sh"
