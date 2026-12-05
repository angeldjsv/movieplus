# Iterations and catalogue maintenance

## Working versions

Keep using `recovery/movieplus-portfolio` and draft PR #1 while validating the recovered product. Each independent improvement gets its own commit. The proposed next review milestone is 0.2.0; no release tag has been created.

1. Discovery/search: live catalogue filters, stable shareable URLs, browser back navigation, discovery sections, and a community label in navigation.
2. Ratings: select half stars with pointer, touch or keyboard, preserve existing scores, and keep server validation.
3. Editorial import: UTF-8 CSV upload, preview, duplicate detection, signed confirmation and a transactional import.

Before merging: verify these three flows in the browser and check CI. Merge the draft only after accepting the result. Tag a version only when it is a usable, documented milestone, not for every small edit. Later additions should use short feature branches and their own PRs.

## Access recovery

In the local project terminal, run `.\.venv\Scripts\python.exe manage.py changepassword admin`. Enter and confirm the new password locally; it will not be displayed as you type. This updates the recovered working database only. Do not place passwords in source files or messages.

## Bulk import

In `/admin/`, open the movie list and select **Importar CSV**. Use **Previsualizar archivo**, correct any reported rows, then explicitly confirm. Invalid files cause no writes; repeated imports skip existing title/year pairs and do not replace descriptions, images or reviews. Confirmations expire after 30 minutes. Both viewing and submitting the importer require the add-movie permission.

Columns, in this order: `titulo,anio_lanzamiento,director,genero,descripcion`. Use UTF-8 (with or without BOM), comma or semicolon separators, at most 200 rows and 512 KiB. Quote any description containing commas. Use a genre key from `Pelicula.GENEROS_CHOICES`. Posters are managed separately and are never downloaded from arbitrary CSV URLs.

## Curated starter expansion

`data/curated-selection.csv` adds eight titles across science fiction, adventure, romance, horror, crime, animation, drama and documentary. Title/year/director and broad subject matter were checked against the BFI's Sight and Sound catalogue: https://www.bfi.org.uk/sight-and-sound/greatest-films-all-time/

Spanish display titles and genre choices are MoviePlus editorial decisions. The short Spanish synopses were written for this project. No posters or externally assigned review scores are bundled. Inspect the preview before applying it to another database. Title/year duplicate checks do not identify translated aliases; check alternate titles when preparing future imports.
