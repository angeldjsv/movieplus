# Editorial screens and poster integration

Open `/gestion/` with a staff account that has permission to change movies. Add/edit screens reuse the same movie validation rules as Django admin. The native Django admin remains available for advanced account and permission tasks.

## Manual upload

Choose **Editar ficha**, then select the file under **Póster**. Its preview appears beside the form. Save the movie to persist the file. Existing images are not automatically resized, deleted or replaced.

## Optional TMDB integration

The adapter is implemented but stays disabled until `TMDB_READ_ACCESS_TOKEN` is exported in the server process. A provider account, API application and acceptance of its terms are handled by the owner. Never send the token in chat or commit it. `.env.example` is documentation, not an automatically loaded configuration file.

Once configured, open **Buscar portada**, search the movie's title and year, then choose **Usar esta portada**. Searching is read-only; a separate authenticated POST downloads and applies the selected poster. Movie descriptions and community ratings are preserved. This increment handles one confirmed title at a time, not unattended bulk poster replacement.

If the connection fails, stop the server with Ctrl+C and run `.\.venv\Scripts\python.exe manage.py diagnose_tmdb` in the same terminal where the token was set. It reports whether the token exists and a sanitized failure category (DNS, TLS certificate, timeout, network permissions or HTTP authentication), never its value. Then restart the server from that same terminal. A test run inside an automation sandbox cannot establish whether the owner's interactive server has the same network permissions. Diagnose the actual server environment before changing DNS, proxy or certificate configuration.

Only the official API host and image host are used; redirects and arbitrary image URLs are not accepted. Responses have timeouts and byte limits. Downloaded image content passes the same format/dimension validation as manual uploads. Tokens remain on the server. A failed download leaves the existing poster unchanged.

For certificate failures, the terminal diagnostic also shows the computer's local time and structured certificate verification code/reason when available, including Windows hexadecimal error codes. Ordinary web messages keep their general error category. The diagnostic does not print raw exception/request text; certificate messages are bounded, stripped of control characters and redact the configured token. Share the code and reason to identify the failed check before changing the trust configuration. A certificate failure occurs before API authentication and does not establish whether the token is valid.

The HTTP client uses a `truststore.SSLContext` when the dependency is installed, so Windows validates chains through its native CryptoAPI certificate store. Certificate validation and hostname checking remain required. Until installation, the fallback uses Python's verified default SSL context. Run `python -m pip install -r requirements.txt` in the project virtual environment and restart the process to activate the native backend. Never work around certificate errors by disabling verification. A genuinely expired, mismatched or untrusted certificate must still fail; the native backend is not a guarantee that every TLS error will disappear.

The provider's required notice and logo are shown in the about/credits section and the connected search screen. Before public release, verify the logo asset still loads and review current provider terms.

References: https://developer.themoviedb.org/docs/authentication-application, https://developer.themoviedb.org/docs/image-basics, https://developer.themoviedb.org/docs/faq and https://www.themoviedb.org/about/logos-attribution.
