# MoviePlus

MoviePlus is a Django application for discovering movies, publishing reviews, and exploring community ratings. Built by Ángel Silva as a learning project and recovered for his software portfolio.

The interface is in Spanish. This documentation is in English.

## Features

- Public movie catalogue and detail pages.
- Search by title or director; filter by genre and decade; sort and paginate results.
- User registration, sign-in, and POST-based sign-out.
- Profiles with an optional avatar and biography.
- One editable review per user and movie, with scores from 0.5 to 5 in half-star steps.
- Community top ten and a separate ranking for movies released and reviewed in the current year.
- Django administration for movies, profiles, and review moderation.
- Safe image placeholders when an uploaded file is absent.

## Stack and structure

Python 3.13, Django 5.2, SQLite, Pillow, Django templates, HTML, CSS, and Bootstrap.

| Path | Responsibility |
| --- | --- |
| `django_project/` | Project settings and root URL routing |
| `pages/models.py` | Movies, profiles, reviews, and database constraints |
| `pages/forms.py` | Registration, profile, and review validation |
| `pages/views.py` | Catalogue, rankings, and authenticated workflows |
| `pages/ratings.py` | Shared half-star display calculation |
| `pages/migrations/` | Versioned database changes |
| `pages/management/commands/seed_demo.py` | Repeatable fictional sample catalogue |
| `templates/` | Server-rendered pages |
| `static/` | Styles, logo, and fallback images |
| `pages/tests.py` | Functional and data-integrity regression tests |
| `.github/workflows/tests.yml` | Automated checks on pushes and pull requests |

A user has one profile and can review many movies. Each movie has many reviews, with a unique constraint on the user/movie pair. Only the current user's review is edited; authorship is never accepted from submitted form data.

## Run locally on Windows

Install Python 3.13, then open PowerShell in the repository:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000/. Use the registration screen to create your own account. No demo passwords or private user records are shipped.

On macOS/Linux, use `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

For administration:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Then visit `/admin/` and add movies, including your own poster uploads.

## Existing local data

Keep a backup of your original `db.sqlite3` and `media/` together before upgrading. A fresh checkout uses a new local database; migrations do not import historical users.

To recover an existing installation, copy your own database and media directory into a separate working checkout, then run `manage.py migrate`. The review constraints require unique user/movie pairs and ratings between 0.5 and 5; resolve inconsistent records explicitly before migrating. The seed command is optional and does not overwrite existing matching movie titles or create accounts.

Database files, media uploads, environments, and secrets are excluded from new commits. Historical repository commits may still contain the old database and development key. Removing those files from the current tree does not erase their history.

## Configuration and deployment

Local development defaults to `DJANGO_DEBUG=True` and accepts localhost only. With DEBUG enabled, Django's development server serves local CSS and uploaded media.

`.env.example` documents the variables. This application reads process environment variables; copying that file to `.env` does **not** load it automatically.

For production, configure all three variables in your host's environment:

- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY`: a newly generated private key
- `DJANGO_ALLOWED_HOSTS`: comma-separated hostnames without URL schemes

Generate a key locally with `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` and store it in the host's private settings. Never reuse the key from the original repository.

Use a WSGI/ASGI application server and configure HTTPS, secure cookies, static-file serving, persistent private media storage, upload limits, and database backups on your host. Run `manage.py collectstatic` and `manage.py check --deploy`. Django's `runserver` is for development. The PythonAnywhere configuration has not yet been restored or verified.

Bootstrap and icon fonts currently load from third-party CDNs, so the full styling requires an internet connection.

## Verification

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

Tests exercise registration, profile rendering and editing, authentication, review ownership and updates, invalid scores, database constraints, catalogue filters and pagination, rating calculations, rankings, and repeatable demo data.

The recovery notes in [docs/recovery.md](docs/recovery.md) distinguish verified results from remaining deployment work.

## Scope

This is a movie catalogue and review application. It does not stream films, process payments, or automatically import external movie databases. The fictional demo entries and placeholder artwork are included to make a fresh checkout usable without publishing historical account data.
