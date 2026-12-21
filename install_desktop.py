"""Build the local manager when Ardia lacks the plugin control API."""
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile

from search_companion.release_support import private_directory

ROOT = Path(__file__).resolve().parent
APP_ID = 'local.ardia-search.manager'
APP = Path.home() / 'Applications/Ardia Search Shortcuts.app'
RUNTIME = Path.home() / 'Library/Application Support/ArdiaSearchCompanion'


def owned(app):
    info = app / 'Contents/Info.plist'
    return (not app.is_symlink() and info.is_file()
            and plistlib.loads(info.read_bytes()).get('CFBundleIdentifier') == APP_ID)


def build(app, version):
    contents = app / 'Contents'
    executable = contents / 'MacOS/Manager'
    executable.parent.mkdir(parents=True)
    resources = contents / 'Resources'
    for folder, files in (
        ('page', ['index.html', 'style.css', 'history.css', 'app.js']),
        ('search_companion', ['__init__.py', 'desktop.py', 'companion.py', 'discover.py',
                              'release_support.py', 'export_arc.py']),
    ):
        source = ROOT / 'ardia-search/page' if folder == 'page' else ROOT / folder
        destination = resources / folder
        destination.mkdir(parents=True)
        for name in files:
            shutil.copyfile(source / name, destination / name)
    info = dict(CFBundleIdentifier=APP_ID, CFBundleName='Ardia Search Shortcuts',
                CFBundleExecutable='Manager', CFBundlePackageType='APPL',
                CFBundleVersion=version, CFBundleShortVersionString=version)
    (contents / 'Info.plist').write_bytes(plistlib.dumps(info))
    subprocess.run(['/usr/bin/swiftc', str(ROOT / 'Manager.swift'), '-o', str(executable)], check=True)
    subprocess.run([str(executable), '--check'], check=True, timeout=45)


def install(version):
    if APP.exists() and not owned(APP):
        raise ValueError(f'Another app occupies {APP}. Move it before installing.')
    private_directory(RUNTIME)
    private_directory(RUNTIME / 'page')
    APP.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=APP.parent) as staging:
        new = Path(staging) / APP.name
        previous = Path(staging) / 'previous.app'
        build(new, version)
        if APP.exists():
            APP.rename(previous)
        try:
            new.rename(APP)
        except OSError:
            if previous.exists():
                previous.rename(APP)
            raise
    print(f'Ready. Open {APP} from Finder or Spotlight.', flush=True)


def uninstall():
    if owned(APP):
        shutil.rmtree(APP)
        print('Removed the local manager. Native shortcuts and companion data are retained.')
        return True
    return False
