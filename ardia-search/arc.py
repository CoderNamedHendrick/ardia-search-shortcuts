#!/usr/bin/env python3
"""Export Arc search definitions to local JSON without changing Arc's profile."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
from urllib.parse import urlsplit

DEFAULT_DATA_DIR = Path.home() / 'Library/Application Support/Arc/User Data'


def file_stamp(path):
    try:
        stat = path.stat()
        return stat.st_ino, stat.st_size, stat.st_mtime_ns
    except FileNotFoundError:
        return None


def read_keywords(database):
    """Copy a stable DB/WAL pair; SQLite opens only the disposable copy."""
    database = Path(database)
    if not database.is_file():
        raise ValueError('Arc search database not found: ' + str(database))
    sources = [database, Path(str(database) + '-wal')]
    for attempt in range(3):
        before = [file_stamp(path) for path in sources]
        with tempfile.TemporaryDirectory(prefix='arc-shortcuts-') as folder:
            target = Path(folder) / 'Web Data'
            try:
                for source, stamp in zip(sources, before):
                    if stamp is not None:
                        shutil.copyfile(source, Path(folder) / source.name)
                if before != [file_stamp(path) for path in sources]:
                    continue
                with closing(sqlite3.connect(target.as_uri() + '?mode=ro', uri=True)) as connection:
                    connection.row_factory = sqlite3.Row
                    columns = {row['name'] for row in connection.execute('PRAGMA table_info(keywords)')}
                    required = {'short_name', 'keyword', 'url', 'is_active', 'prepopulate_id', 'starter_pack_id'}
                    if not required <= columns:
                        raise ValueError('Unsupported Arc keywords schema; no export was written.')
                    selected = sorted(required | ({'search_url_post_params'} & columns))
                    if connection.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                        continue
                    rows = [dict(row) for row in connection.execute('SELECT ' + ', '.join(selected) + ' FROM keywords')]
                return rows
            except (FileNotFoundError, sqlite3.DatabaseError):
                if attempt == 2:
                    raise ValueError('Could not snapshot Arc search data. Close Arc and retry.') from None
    raise ValueError('Arc search data kept changing. Close Arc and retry.')


def convert(row, profile):
    raw = row['url']
    url = raw.replace('{searchTerms}', '%s')
    parsed = urlsplit(url)
    reason = None
    if row.get('search_url_post_params'):
        reason = 'POST searches require browser-specific request data.'
    elif parsed.scheme not in ('http', 'https') or not parsed.hostname:
        reason = 'Browser-internal command or unresolved browser URL.'
    elif re.search(r'\{[^{}]+\}', url):
        reason = 'Contains unresolved Chromium template parameters.'
    elif url.count('%s') != 1 or parsed.username or parsed.password or '%s' in parsed.netloc:
        reason = 'Not a reusable HTTP(S) query URL.'
    entry = {'name': row['short_name'], 'keyword': row['keyword'], 'url': url,
             'sourceUrl': raw, 'profile': profile, 'active': row['is_active'] == 1,
             'kind': 'search-engine' if row['prepopulate_id'] else ('browser-command' if row['starter_pack_id'] else 'site-search'),
             'compatible': reason is None}
    if reason:
        entry['reason'] = reason
    if row.get('search_url_post_params'):
        entry['postParams'] = row['search_url_post_params']
    return entry


def build_export(data_dir, profiles, include_inactive=False, include_search_engines=False):
    shortcuts, unsupported = [], []
    for profile in profiles:
        if Path(profile).name != profile or profile in ('.', '..'):
            raise ValueError('Profile must be an Arc profile directory name, such as Default.')
        for row in read_keywords(Path(data_dir) / profile / 'Web Data'):
            if row['prepopulate_id']:
                if not include_search_engines:
                    continue
            elif row['is_active'] != 1 and not include_inactive:
                continue
            entry = convert(row, profile)
            (shortcuts if entry['compatible'] else unsupported).append(entry)
    order = lambda entry: (entry['profile'], entry['name'].casefold(), entry['keyword'])
    return {'format': 'ardia-search-shortcuts', 'version': 1, 'source': 'Arc',
            'exportedAt': datetime.now(timezone.utc).isoformat(), 'profiles': profiles,
            'shortcuts': sorted(shortcuts, key=order), 'unsupported': sorted(unsupported, key=order)}


def write_export(destination, payload, force=False):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=destination.parent,
                                     prefix='.arc-export-', delete=False) as output:
        temporary = Path(output.name)
        try:
            json.dump(payload, output, indent=2, ensure_ascii=False)
            output.write('\n')
            output.flush()
            os.fsync(output.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        if force:
            temporary.replace(destination)
        else:
            # Atomic no-overwrite publication; an existing export is preserved.
            os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    payload = build_export(DEFAULT_DATA_DIR, ['Default'])
    print(json.dumps([{key: row[key] for key in ('name', 'keyword', 'url')}
                      for row in payload['shortcuts'] if row['kind'] == 'site-search']))
