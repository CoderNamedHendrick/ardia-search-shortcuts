"""Shared release metadata and the explicit list of distributable plugin files."""
from pathlib import Path
import os
import shutil
import tempfile

PLUGIN_FILES = (
    'plugin.json', 'main.js', 'SDK-LICENSE.txt', 'page/index.html', 'page/app.js',
    'page/style.css', 'page/history.css',
)


def find_ardia():
    found = shutil.which('ardia')
    fallback = Path.home() / '.local/bin/ardia'
    return found or (str(fallback) if fallback.is_file() else None)


def version_tuple(value):
    return tuple(int(part) for part in value.split('-')[0].split('.'))


def atomic_write(path, contents, mode=0o600):
    """Create a private sibling and replace the directory entry after writing."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(contents)
            output.flush()
            os.fchmod(output.fileno(), mode)
            output.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def private_directory(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fchmod(fd, 0o700)
    finally:
        os.close(fd)
