# MoviePlus

<p align="center"><img src="static/img/logo.png" alt="MoviePlus" width="320"></p>

MoviePlus is my Django project for discovering movies, organizing a personal film library and sharing reviews. It combines server-rendered pages, relational data and TMDB automation. — Ángel Silva

The interface is in Spanish. This documentation is in English.

[Development guide (Español)](docs/WORKFLOW.es.md) · [Changelog](CHANGELOG.md) · [Portfolio](https://angeldjsv.github.io/movieplus.html)

## Features

- Public movie catalogue and detail pages.
- Search by title or director; filter by genre and decade; sort and paginate results.
- User registration, sign-in, and POST-based sign-out.
- Personal cinema profiles with an avatar and biography.
- Private personal library: watchlist, watched movies and independent favorites.
- Custom private lists with editable names/descriptions; a movie can belong to multiple lists.
- Library category tabs, genre filters, favorites filter and ordering.
- Numbered pagination with preserved filters across catalogue, library, reviews, profile and editorial screens.
- Community poster carousel with pause/manual controls and reduced-motion support, plus proportional poster-led reviews.
- One editable review per user and movie, with scores from 0.5 to 5 in half-star steps.
- Community top ten and a separate ranking for movies released and reviewed in the current year.
- Django administration for movies, profiles, and review moderation.
- Safe image placeholders when an uploaded file is absent.
- Branded editorial workspace with CSV import, TMDB poster selection and resumable full-movie batch import.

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
| `pages/tests.py`, `pages/test_*.py` | Regression tests grouped by feature |
| `pages/library_views.py`, `pages/library_forms.py` | Private library and list workflows |
| `pages/tmdb_import.py`, `pages/tmdb_import_views.py` | TMDB integration and resumable batches |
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

`.env.example` documents the variables. This application reads process environment variables; copying that file to `.env` does **not** load it automatically. Local TMDB settings can also be loaded from the Git-ignored `.env.tmdb.json` file. Environment variables take precedence.

### Local TMDB setup

Use the **API Read Access Token** from your TMDB account. To enter it without displaying it in your terminal:

```powershell
.\.venv\Scripts\python.exe manage.py configure_tmdb
```

If the working token is already in the current terminal's `TMDB_READ_ACCESS_TOKEN` environment variable, persist that exact token with:

```powershell
.\.venv\Scripts\python.exe manage.py configure_tmdb --from-env
```

The command verifies HTTPS and authentication before atomically saving the local settings. It never prints the token. Restart the local server to pick up saved settings; future terminals no longer need to export the token. On a hosting provider, set the environment variable in its private configuration instead of copying machine-local files.

```powershell
.\.venv\Scripts\python.exe manage.py diagnose_tmdb
```

The optional `--certificates` diagnostic shows public peer certificate identities while retaining validation. A certificate for `localhost` when requesting TMDB indicates that the connection did not receive the expected TMDB certificate. Check name resolution before adding trusted certificates. `TMDB_CA_BUNDLE` can add CA roots specifically to this integration; native trust and hostname verification remain enabled. Both `api.themoviedb.org` and `image.tmdb.org` must be reachable.

Temporary Windows `hosts` mappings used during local DNS troubleshooting are **not** part of the application or deployment configuration. CDN addresses can change. Verify ordinary DNS and both TMDB hosts from the deployment environment before publishing; never carry development IP mappings into production or disable TLS verification.

### Personal library

After signing in, open **Mi biblioteca** or use **Guardar en mi biblioteca** on any movie detail page. Watching status, favorites and list membership are independent. Custom lists are private to their owner. Creating a review does not silently mark a movie as watched. Removing a library entry retains its review. Deleting a list retains movies marked as watched, pending or favorite, or saved to another list; entries saved only to that deleted list leave the library.

The library header shows the owner's avatar and biography, edited through **Editar mi espacio**. Movie/director profile preferences are deferred. Collection favorites remain available. Category tabs organise the library; secondary genre/order filters remain available in a compact disclosure. The discovery links, personal space and staff-only editorial tools are grouped separately in the navigation.

### Bulk catalogue import from TMDB

In **Gestionar catálogo → Importar desde TMDB**, choose how many **new movies to add** in this batch (default: 50, maximum: 500) and a mixed, popular or highly rated selection. The preview excludes known movies, adult titles, unreleased titles, and candidates without a synopsis or poster. Mixed selection alternates popularity and well-rated movies with a minimum vote count. Progress counts additions from this batch; existing movies, duplicates and unrelated catalogue changes do not consume the requested quantity. Historical imports retain their original total-catalogue goals.

Review the sample, then start the import. Each request processes one movie: Spanish metadata, director credits, mapped genre and a validated downloaded poster. Details, credits and alternative titles are obtained together using TMDB's append-to-response mechanism. A unique TMDB ID and normalized title/year checks prevent repeated imports; alternative regional titles help match legacy records. Existing editorial fields, images and reviews are preserved. An unambiguous legacy match may receive its source ID. TMDB vote averages never become community reviews.

Keep the progress page open while importing. Pause stops after the current movie; reloading the same owner-scoped job lets you resume. Network/authentication failures pause without advancing the current candidate. Invalid metadata/images are skipped without creating half-complete movies. A short lease prevents concurrent requests for the same job. If the candidate pool is exhausted before the goal is reached, prepare another selection. This sequential importer is intended for a small portfolio catalogue; larger deployments should move processing to a background worker.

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

This is a movie catalogue, personal library and review application. It does not stream films or process payments. Editors can import bounded TMDB selections with metadata and posters, or supply records through CSV. Fictional demo entries and placeholder artwork make a fresh checkout usable without publishing historical account data.

### Account recovery and movie actions

Login includes password recovery with single-use Django reset links. Registration requests a recovery email; existing users can add one under Editar mi espacio. In local DEBUG mode messages print to the server console; actual delivery requires the SMTP environment variables documented in .env.example. Never publish console reset links or commit mail credentials.

Movie details group watch status, favorites, list chips, inline list creation and the review action under Tu experiencia. Saving library choices does not create reviews or mark films watched implicitly. Private list requests from another account receive a branded 404 without disclosing the owner or list title.
