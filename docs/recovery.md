# Recovery notes

## Source comparison

The original local project was compared with GitHub main at commit `3a10780b45fd995307148045586fe0426be561cf`.

- 40 shared text files had identical content after normalizing line endings and text encodings.
- The local requirements file used UTF-16; it has been converted to UTF-8.
- GitHub additionally contained `pages/fix_avatar.py`, a one-off maintenance script.
- The database matched GitHub's blob before runtime checks; it contained 50 movies, 8 reviews, and 4 accounts.
- The original local media directory was preserved in the working copy and is excluded from publication.
- The original project directory was not edited.

## Reproduced failures

- `/my_profile/` raised a TemplateSyntaxError because it used the static tag without loading it.
- DEBUG was disabled in a development checkout, so the standard local development configuration did not serve styles or uploaded media.
- A new installation lacked the Pillow dependency required by ImageField.
- Movie detail markup referenced nonexistent year and duration attributes.
- Review creation allowed repeated reviews by one user for one movie.
- Optional image fields were used without fallback handling.
- The original tests module contained no tests.
- The ignore file contained literal shell commands instead of cache ignore patterns.

## Repair scope

This recovery fixes the profile and navigation defects, separates local and production configuration, consolidates review forms and star calculations, enforces review ownership and database integrity, adds catalogue search and complete genre filters, keeps filters during pagination, adds missing-media fallbacks, adds fictional seed data, and supplies regression tests and CI.

The existing Spanish interface and green/dark visual identity are retained.

## Verification limits

Completed locally: 17 regression tests passed; Django system checks passed; migration consistency checks found no missing migrations; migration 0010 applied to the recovered working database. These checks used Python 3.13.3 and the already-installed Django 5.2.1, not the updated version declared in requirements.txt.

The integrated browser could not connect to the preview. A separate HTTP probe reported Windows socket access error 10013, so no visual/browser validation was completed. The temporary preview server was stopped.

GitHub initially rejected writes with HTTP 403 (Resource not accessible by integration). Repository access was subsequently enabled and the recovery branch could be created. Repairs are maintained on recovery/movieplus-portfolio for review before merging.

Local checks run with the Python/Django packages available on the workstation. Package-index access failed during recovery, so installing the updated requirements and validating that exact dependency environment still needs a successful CI run or a network-enabled installation.

A development preview is not evidence that the former PythonAnywhere deployment is healthy. Hosting, live credentials, and release publication require a separate deployment validation. No historical account or avatar data should be added to new commits.

The historical public development key should be replaced in any live installation using it. Git history cleanup, if desired, requires a separately planned rewrite; current-tree cleanup alone does not revoke old credentials.

## Current status — 2026-12-05

The sections above are historical recovery notes. The current implementation passed 95 regression tests on Python 3.13 / Django 5.2.20; authenticated browser checks were subsequently completed. Personal library, community design, TMDB imports by additional quantity, profile recovery emails and password-reset workflows are included. SMTP delivery and a production Django deployment remain pending. No Google/Facebook sign-in is claimed.
