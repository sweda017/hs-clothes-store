@echo off
REM Start HS Clothes Store (Windows) -> http://localhost:8000
cd /d "%~dp0backend"
call .venv\Scripts\activate.bat
echo Store: http://localhost:8000   Admin block: http://localhost:8000/admin-panel  (admin / admin12345)
python manage.py runserver 8000
