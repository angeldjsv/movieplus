# Guía de trabajo de MoviePlus

## Carpeta principal
Trabaja siempre en el repositorio movieplus. El portafolio tiene su propio repositorio en la carpeta hermana portfolio. Los archivos auxiliares de la recuperación se guardan fuera del proyecto, en archive/movieplus-recovery.

## Organización Django
- django_project: configuración del proyecto y rutas generales.
- pages/models.py: datos y restricciones de integridad.
- pages/forms.py y library_forms.py: validación de formularios.
- pages/views.py: catálogo, cuentas y reseñas.
- pages/library_views.py: biblioteca y listas privadas.
- pages/editor_views.py: administración editorial.
- pages/tmdb_import.py: integración e importación de películas.
- pages/tmdb_import_views.py: formularios y progreso de importación.
- pages/migrations: historial de cambios de la base de datos; no se borran migraciones aplicadas.
- pages/test_*.py y tests.py: pruebas agrupadas por funcionalidad.
- templates: páginas y componentes compartidos.
- pages/templates/widgets: plantilla del avatar, utilizada por el renderizador de formularios de Django.
- static/css, static/js y static/img: presentación e interacción.
- docs: decisiones, funcionamiento y mantenimiento.

Se conserva la organización MTV de Django y la aplicación pages original. Los módulos nuevos se separan por función para mantener las vistas legibles.

## Iniciar
Desde movieplus, ejecuta en PowerShell:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Abre http://127.0.0.1:8000/. Después de modificar configuración o credenciales, detén el servidor con Ctrl+C y vuelve a iniciarlo.

## Antes de guardar un cambio
```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
git diff --check
git status
```

## Guardar en GitHub
Guardar un archivo en el editor no lo sube automáticamente a GitHub. Un commit registra una versión local y push la envía al repositorio remoto.

```powershell
git switch -c feature/nombre-del-cambio
git add ruta/del/archivo
git diff --cached
git commit -m "Describe el cambio realizado"
git push -u origin feature/nombre-del-cambio
```

Abre un pull request, revisa las pruebas y fusiona cuando esté listo. Usa commits con cambios relacionados y mensajes concretos. No inventes fechas ni reconstruyas pasos que no se guardaron.

## Datos locales
db.sqlite3, media, backups, .venv y .env.tmdb.json se conservan localmente y están excluidos de Git. Guarda base de datos y media juntas para recuperar el catálogo y sus portadas. No publiques usuarios históricos, contraseñas, tokens ni enlaces de recuperación.

Antes de cambiar de rama o actualizar una instalación con datos propios:

```powershell
.\.venv\Scripts\python.exe scripts/backup.py
git switch --no-overwrite-ignore nombre-de-la-rama
```

El respaldo ZIP reúne una copia consistente de SQLite y los archivos de media, dentro de backups. Contiene datos privados y no debe subirse al repositorio. Una regla de .gitignore no protege un archivo si una rama antigua lo tenía versionado; por eso el cambio de rama debe rechazar la sobrescritura de archivos ignorados.

## Qué falta para desplegar
El repositorio y el portafolio público no equivalen a una aplicación Django desplegada. Antes de publicar la aplicación: configurar alojamiento, HTTPS, almacenamiento persistente, correo SMTP y variables privadas; verificar DNS normal para TMDB. El acceso con Google/Facebook está fuera de la versión actual.
