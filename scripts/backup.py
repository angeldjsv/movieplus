"""Create a consistent local SQLite + media backup without publishing private data."""
from datetime import datetime
from contextlib import closing
from pathlib import Path
import sqlite3
import zipfile


def main():
    root = Path(__file__).resolve().parents[1]
    database = root / 'db.sqlite3'
    if not database.is_file() or database.stat().st_size == 0:
        raise SystemExit('No se encontró una base de datos local válida.')
    folder = root / 'backups'
    folder.mkdir(exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    snapshot = folder / f'.snapshot-{stamp}.sqlite3'
    archive = folder / f'movieplus-{stamp}.zip'
    try:
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as source:
            with closing(sqlite3.connect(snapshot)) as target:
                source.backup(target)
                if target.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise RuntimeError('La comprobación del respaldo no fue correcta.')
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as output:
            output.write(snapshot, 'db.sqlite3')
            media = root / 'media'
            if media.is_dir():
                for file in media.rglob('*'):
                    if file.is_file() and file.resolve().is_relative_to(media.resolve()):
                        output.write(file, file.relative_to(root).as_posix())
        print(f'Respaldo creado: {archive}')
    except Exception:
        if archive.exists():
            archive.unlink()
        raise
    finally:
        if snapshot.exists():
            snapshot.unlink()


if __name__ == '__main__':
    main()
