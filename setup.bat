@echo off
REM One-time setup (Windows): virtual env, packages, database, demo data.
cd /d "%~dp0backend"
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
python manage.py migrate
python manage.py seed_clothing
echo.
echo Setup complete. Start the store by double-clicking start.bat
pause
