# Owner admin page
1. First time: run setup.bat (Windows) or ./setup.sh (Mac/Linux). Already set up: in backend, run `python manage.py migrate`.
2. In backend, with .venv active: `python manage.py createsuperuser`
3. Optional made-up data for testing only (use on a copy, not the live shop): `python manage.py seed_demo`
4. Start the store (./start.sh, or `python manage.py runserver`) and open http://127.0.0.1:8000/owner
