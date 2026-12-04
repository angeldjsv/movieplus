# Editorial screens and poster integration

Open `/gestion/` with a staff account that has permission to change movies. Add/edit screens reuse the same movie validation rules as Django admin. The native Django admin remains available for advanced account and permission tasks.

## Manual upload

Choose **Editar ficha**, then select the file under **Póster**. Its preview appears beside the form. Save the movie to persist the file. Existing images are not automatically resized, deleted or replaced.

## Optional TMDB integration

The adapter is implemented but stays disabled until `TMDB_READ_ACCESS_TOKEN` is exported in the server process. A provider account, API application and acceptance of its terms are handled by the owner. Never send the token in chat or commit it. `.env.example` is documentation, not an automatically loaded configuration file.

Once configured, open **Buscar portada**, search the movie's title and year, then choose **Usar esta portada**. Searching is read-only; a separate authenticated POST downloads and applies the selected poster. Movie descriptions and community ratings are preserved. This increment handles one confirmed title at a time, not unattended bulk poster replacement.

Only the official API host and image host are used; redirects and arbitrary image URLs are not accepted. Responses have timeouts and byte limits. Downloaded image content passes the same format/dimension validation as manual uploads. Tokens remain on the server. A failed download leaves the existing poster unchanged.

The provider's required notice and logo are shown in the about/credits section and the connected search screen. Before public release, verify the logo asset still loads and review current provider terms.

References: https://developer.themoviedb.org/docs/authentication-application, https://developer.themoviedb.org/docs/image-basics, https://developer.themoviedb.org/docs/faq and https://www.themoviedb.org/about/logos-attribution.
