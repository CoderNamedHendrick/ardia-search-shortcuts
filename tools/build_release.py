#!/usr/bin/env python3
"""Build and inspect a reproducible, personal-data-free release ZIP."""
import argparse
import hashlib
import json
from pathlib import Path
import py_compile
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from search_companion.release_support import PLUGIN_FILES, find_ardia

RELEASE_FILES = (
    'README.md', 'LICENSE', 'CHANGELOG.md', 'PRIVACY.md', 'RELEASE_CHECKS.md',
    'Manager.swift', 'install_desktop.py', 'search_companion/desktop.py', 'tests/test_desktop.py',
    'src/main.ts', 'docs/screenshots/search-shortcuts.png', 'docs/screenshots/activate-shortcut.png',
    'Install.command', 'Uninstall.command', 'install.py', 'install_companion.py',
    'search_companion/__init__.py', 'search_companion/companion.py', 'search_companion/discover.py',
    'search_companion/release_support.py', 'search_companion/export_arc.py', 'tools/build_release.py',
    'tests/test_bridge.py', 'tests/test_arc_export.py', 'tests/test_activation.py', 'tests/test_companion.py', 'tests/test_discovery.py', 'tests/test_release.py',
) + tuple('ardia-search/' + name for name in PLUGIN_FILES)


def verify_native_install(extracted, data_dir):
    cli = find_ardia()
    if not cli:
        raise ValueError('Release verification requires the Ardia CLI.')
    options = ['--data-dir', str(data_dir)]
    source = extracted / 'ardia-search'
    subprocess.run([cli, 'plugins', 'install', str(source), *options], check=True)
    report = subprocess.check_output(
        [cli, 'plugins', 'check', 'ardia-search', '--json', *options], text=True)
    if not json.loads(report)['ok']:
        raise ValueError('Ardia rejected the installed plugin.')
    plugin_root = subprocess.check_output([cli, 'plugins', 'path', *options], text=True).strip()
    installed = Path(plugin_root) / 'ardia-search'
    installed.resolve().relative_to(data_dir.resolve())
    files = {p.relative_to(installed).as_posix() for p in installed.rglob('*') if p.is_file()}
    if files != set(PLUGIN_FILES):
        raise ValueError('The installed plugin differs from the release file list.')
    for name in files:
        if (installed / name).read_bytes() != (source / name).read_bytes():
            raise ValueError('Installed file differs from the release: ' + name)


def verify_archive(path, prefix, payload, *, native=True):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        expected = {prefix + '/' + name for name in payload} | {prefix + '/FILES.sha256'}
        if set(names) != expected or len(names) != len(expected):
            raise ValueError('Unexpected or duplicate files in the release ZIP.')
        for name in names:
            if name.startswith('/') or '..' in Path(name).parts:
                raise ValueError('Unsafe archive path.')
            info = archive.getinfo(name)
            if (info.external_attr >> 16) & 0o170000 != 0o100000:
                raise ValueError('Only regular files may be distributed.')
        for name, data in payload.items():
            if archive.read(prefix + '/' + name) != data:
                raise ValueError('Packaged file differs from the reviewed source: ' + name)
            if str(Path.home()).encode() in data:
                raise ValueError('A machine-specific home path entered the release: ' + name)
        for launcher in ('Install.command', 'Uninstall.command'):
            if not archive.getinfo(prefix + '/' + launcher).external_attr >> 16 & 0o111:
                raise ValueError('A launcher lost executable permissions.')
        hashes = archive.read(prefix + '/FILES.sha256').decode().splitlines()
        for line in hashes:
            digest, name = line.split('  ', 1)
            if hashlib.sha256(archive.read(prefix + '/' + name)).hexdigest() != digest:
                raise ValueError('Invalid payload checksum: ' + name)
        with tempfile.TemporaryDirectory(prefix='ardia-release-check-') as folder:
            archive.extractall(folder)
            extracted = Path(folder) / prefix
            if native:
                verify_native_install(extracted, Path(folder) / 'clean Ardia profile')
            for name in payload:
                if name.endswith('.py'):
                    py_compile.compile(str(extracted / name), doraise=True)
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-q'], cwd=extracted, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-native', action='store_true', help='Skip the Ardia CLI install check on hosted runners')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'ardia-search/plugin.json').read_text())
    version = manifest['version']
    prefix = 'ardia-search-shortcuts-manager-' + version
    payload = {}
    for name in RELEASE_FILES:
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing or linked release source: ' + name)
        payload[name] = path.read_bytes()
    payload['release.json'] = (json.dumps({
        'name': 'Ardia Search Shortcuts Manager', 'version': version,
        'license': 'MIT', 'platform': 'macOS', 'minimumArdia': manifest['requires'],
        'testedArdia': '0.2.50', 'minimumPython': '3.9', 'format': 'source-plugin-zip',
        'releaseDate': '2026-12-21',
    }, indent=2) + '\n').encode()
    checksums = ''.join(hashlib.sha256(payload[name]).hexdigest() + '  ' + name + '\n' for name in sorted(payload))
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    destination = output / (prefix + '.zip')
    temporary = destination.with_suffix('.zip.tmp')
    # Store files without compression so different zlib versions produce identical ZIPs.
    with zipfile.ZipFile(temporary, 'w') as archive:
        for name, data in sorted({**payload, 'FILES.sha256': checksums.encode()}.items()):
            info = zipfile.ZipInfo(prefix + '/' + name, date_time=(2026, 12, 21, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if name.endswith('.command') else 0o100644) << 16
            archive.writestr(info, data)
    verify_archive(temporary, prefix, payload, native=not args.skip_native)
    temporary.replace(destination)
    checksum = hashlib.sha256(destination.read_bytes()).hexdigest()
    (output / (destination.name + '.sha256')).write_text(checksum + '  ' + destination.name + '\n')
    print(f'Built and verified {destination.name}: {len(payload) + 1} files, {destination.stat().st_size:,} bytes')
    print('SHA-256: ' + checksum)


if __name__ == '__main__':
    main()
