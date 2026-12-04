# MoviePlus: product direction and development workflow

## Purpose

A curated movie catalogue where visitors discover movies and registered users contribute ratings and reviews. Editors manage consistent movie records through Django administration.

The portfolio value is the complete workflow: validated editorial input, relational data, public browsing, user ownership, community ratings, responsive templates, and regression tests.

## Architecture assessment

The project is a Django monolith using Models, Templates and Views. Models describe the records and their relationships; forms validate submissions; views coordinate requests and queries; templates render HTML; static assets provide presentation. SQLite is suitable for a local demonstration.

One application named `pages` is sufficient at this scale. It currently includes catalogue, reviews and profiles. Splitting it into catalogue/accounts apps can be considered if these areas grow; doing so now would mostly add migration and routing work. Keep form rules in forms and shared calculations in dedicated modules rather than introducing a generic service layer for simple CRUD.

`admin_forms.py` contains editorial upload and duplicate checks, `ratings.py` contains star presentation, and `validators.py` contains time-aware validation. The public movie cards share one template. Catalogue and home queries annotate community averages and counts to avoid one database query per displayed card.

## Editorial workflow

1. Search the catalogue before adding a title.
2. Enter its title, release year, genre, director and spoiler-free synopsis.
3. Upload a portrait poster: target 600 × 900 pixels (2:3). This is a MoviePlus design convention, not a movie-industry standard.
4. New uploads accept JPEG, PNG or WebP, at most 5 MiB, at least 300 × 450 pixels and portrait orientation. The server validates actual decoded image content, not just the filename. Different portrait proportions produce a recommendation after saving rather than silently cropping the artwork.
5. Check the saved preview and public movie detail page. Existing records with no poster use a placeholder.

The admin form checks duplicate title/year combinations (ignoring title case and normalizing spaces). This is an editorial guard, not a database-level uniqueness guarantee for external imports or concurrent editing. Historical movies and posters are not rewritten.

Keep the existing legacy `puntuacion` column for data compatibility, but exclude it from editorial forms: public averages come from user reviews, not a manually assigned score.

## Iterative development

Work on one complete user flow per increment: define the problem, implement it, test valid and invalid cases, review desktop/mobile, commit, then update the draft pull request. Merge after reviewing the visible result. Use small migrations only when the data model changes.

## Current increment

- Useful home page with actual catalogue entries.
- Reusable poster cards, a compact mobile filter section and consistent form/error styling.
- Administrative search, filters, grouped movie fields, poster preview and upload guidance.
- Personal review history with ownership-limited editing links.
- Links from rankings to movie detail pages and staff-only editorial entry points.

## Next release decisions

1. Finish authenticated visual review with the owner's administrator account; test poster selection and correction messages.
2. Add a personal watchlist if the discovery/review workflow feels complete. Keep it distinct from a review (want to watch versus already watched).
3. Consider a draft/published editorial state before adding multiple editors; existing titles would require a careful migration and a public visibility filter.
4. Consider external metadata import only after manual entry is reliable. This requires choosing a provider, checking its terms and attribution, and protecting its credentials.
5. Prepare representative demo data, screenshots and deployment instructions for the portfolio release.

No streaming, payments, invented recommendations or external movie API are part of this increment. The current ranking uses community averages and displays sample counts; it is not a personalized recommendation algorithm.
