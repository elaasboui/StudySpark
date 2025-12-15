# StudySpark (Devminds)

Modern Django 4.2 project following MVT, using a prebuilt HTML theme integrated as Django templates. Includes authentication with a custom user model, a simple signup → signin → profile flow, and friendly routes. Designed to be easy to run locally (Windows/PowerShell).

## Features

- Django 4.2 (Python 3.9) with MVT structure
- Integrated theme under `templates/` with assets served during development at `/assets/*` from `templates/assets/`
- Custom user entity `accounts.User` (extends `AbstractUser`) with a `role` field (default: `user`)
- Auth flow:
	- Signup at `/signup/` (Full Name, Email, Password, Confirm Password)
	- Redirects to `/signin/` on success
	- Sign in using email as username
	- Navbar shows “View profil” and “Logout” when authenticated
	- Profile page at `/profile/`
- SQLite by default (`5TWIN.sqlite3`), optional PostgreSQL via environment variables

## Tech Stack

- Python 3.9
- Django 4.2
- SQLite (dev default) or PostgreSQL (optional)
- Pillow (images)

## Project Structure (high level)

- `config/` — project settings, urls, wsgi/asgi
- `accounts/` — custom user model, forms, views, urls, admin
- `StudySparkConfig/` — site pages and routing to templates
- `templates/` — all HTML files from the theme
	- `templates/assets/` — CSS/JS/fonts/images served at `/assets/*` in dev
- `static/` — optional local static
- `5TWIN.sqlite3` — local dev database (ignored for team workflows if you prefer)

## Run locally (Windows PowerShell)

1) Go to the project folder
```powershell
cd C:\Users\saifh\OneDrive\Bureau\Projet_5eme\StudySpark
```

2) Create and activate the virtual environment
```powershell
python -m venv venv
./venv/Scripts/Activate.ps1
# If you get an execution policy error:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
./venv/Scripts/Activate.ps1
```

3) Install dependencies
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

4) Initialize the database
```powershell
python manage.py migrate
```

5) (Optional) Create an admin user
```powershell
python manage.py createsuperuser
```

6) Start the server
```powershell
python manage.py runserver
# If "python" is problematic on Windows, use:
./venv/Scripts/python.exe manage.py runserver
```

Open http://127.0.0.1:8000/
- Signup: http://127.0.0.1:8000/signup/
- Signin: http://127.0.0.1:8000/signin/
- Profile: http://127.0.0.1:8000/profile/

## PostgreSQL (optional)

Set environment variables, then run `migrate` again and start the server:
```powershell
$env:DB_ENGINE="postgres"
$env:POSTGRES_DB="studyspark"
$env:POSTGRES_USER="postgres"
$env:POSTGRES_PASSWORD="postgres"
$env:POSTGRES_HOST="localhost"
$env:POSTGRES_PORT="5432"
python manage.py migrate
python manage.py runserver
```

## Routes (selected)

- `/` — Home (theme index)
- `/signup/` — Register new user (email used as username)
- `/signin/` — Login
- `/auth/logout/` — Logout (see `accounts/urls.py`)
- `/profile/` — Authenticated user profile
- `/assets/*` — Theme assets served from `templates/assets/` in development

## Git: push to GitHub

Initialize and push an existing repo (HTTPS):
```powershell
git init
git add .
git commit -m "Initial commit: StudySpark"
git branch -M main
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

If `origin` already exists:
```powershell
git remote set-url origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

## Git: .gitignore (important)

Ensure these are ignored:
- `venv/`
- `__pycache__/`, `*.pyc`
- `5TWIN.sqlite3`
- `.env` (if you add one later)

## First run for teammates (after clone)

```powershell
python -m venv venv
./venv/Scripts/Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

That’s it: signup → signin → profile works out of the box with SQLite; switch to PostgreSQL via env vars when needed.
