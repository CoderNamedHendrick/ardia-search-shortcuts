#!/usr/bin/env python3
"""Take one history snapshot and publish only likely search-site domains."""
import argparse
import base64
import binascii
from datetime import datetime, timezone
from collections import Counter
import json
import os
import stat
from pathlib import Path
import subprocess
import time
from urllib.parse import parse_qsl, unquote, urlsplit, urlencode, urlunsplit
from .release_support import atomic_write, find_ardia, private_directory

ROOT = Path(__file__).resolve().parent
SEARCH_KEYS = {'q', 'query', 'search', 'search_query', 'searchquery', 'searchterm',
               'search_term', 'searchtext', 'keywords', 'keyword', 'term', 'text', 's'}
NON_TERMS = {'true', 'false', '0', '1', 'null', 'undefined'}
TEMPLATE_SEGMENTS = {'search', 'searches', 'results', 'packages', 's', 'filter', 'find',
                     'catalogsearch', 'result', 'search.php', 'index.php', 'search.html',
                     'web', 'images', 'news', 'videos', 'shop', 'proxy', 'en', 'en-us', 'en-gb'}


def search_domain(address):
    try:
        parts = urlsplit(address)
        if (parts.scheme not in ('http', 'https') or not parts.hostname or parts.username is not None
                or parts.port not in (None, 80 if parts.scheme == 'http' else 443)):
            return None
        path = parts.path.lower().rstrip('/')
        if any(segment in path.split('/') for segment in ('redirect', 'url', 'oauth', 'login', 'signin', 'callback')):
            return None
        query_match = any(key.lower() in SEARCH_KEYS and value.strip().lower() not in NON_TERMS and value.strip()
                          for key, value in parse_qsl(parts.query, keep_blank_values=True))
        segments = [unquote(s) for s in parts.path.split('/') if s]
        path_match = any(segment.lower() in ('search', 'searches') and index + 1 < len(segments)
                         and segments[index + 1].strip() for index, segment in enumerate(segments))
        if not (query_match or path_match):
            return None
        return parts.hostname.lower().removeprefix('www.').rstrip('.')
    except (ValueError, TypeError):
        return None


def search_template(address):
    """Infer conservative public endpoints; discard terms, tracking and session data."""
    if not search_domain(address):
        return None
    parts = urlsplit(address)
    segments = [s for s in parts.path.split('/') if s]
    params = parse_qsl(parts.query, keep_blank_values=True)
    searches = [(key, value) for key, value in params if key.lower() in SEARCH_KEYS and value.strip()
                and value.strip().lower() not in NON_TERMS]
    if len(searches) == 1 and all(s.lower() in TEMPLATE_SEGMENTS for s in segments):
        key, _ = searches[0]
        return urlunsplit((parts.scheme, parts.netloc, parts.path or '/', urlencode([(key, '%s')], safe='%'), ''))
    if not searches and len(segments) >= 2 and segments[-2].lower() in ('search', 'searches'):
        if all(s.lower() in TEMPLATE_SEGMENTS for s in segments[:-1]):
            return urlunsplit((parts.scheme, parts.netloc, '/' + '/'.join(segments[:-1]) + '/%s', '', ''))
    return None


def scan(call, profile=None, max_pages=20):
    cutoff = int(time.time() * 1000)
    domains, offset, scanned = set(), 0, 0
    templates = {}
    complete = False
    for _ in range(max_pages):
        params = {'limit': 1000, 'offset': offset, 'until': cutoff}
        if profile:
            params['profile'] = profile
        page = call('history.search', params)
        items = page.get('items', [])
        scanned += len(items)
        for item in items:
            if not item.get('clipped'):
                domain = search_domain(item.get('url', ''))
                if domain:
                    domains.add(domain)
                    try:
                        template = search_template(item['url'])
                    except ValueError:
                        template = None
                    if template:
                        templates.setdefault(domain, Counter())[template] += 1
        next_offset = page.get('nextOffset')
        if next_offset is None:
            complete = not page.get('truncated', False)
            break
        if not items or next_offset <= offset:
            break
        offset = next_offset
    return {'generatedAt': datetime.now(timezone.utc).isoformat(), 'domains': sorted(domains),
            'candidates': {domain: {'url': counts.most_common(1)[0][0]} for domain, counts in templates.items()},
            'scanned': scanned, 'complete': complete}


def cached_icons(domains, call, profile=None):
    icons = {}
    for domain in domains:
        for host in (domain, 'www.' + domain):
            params = {'url': 'https://' + host + '/'}
            if profile:
                params['profile'] = profile
            try:
                result = call('favicons.get', params)
                if not result.get('found') or result.get('mime') != 'image/png':
                    continue
                encoded = result.get('data', '')
                if not isinstance(encoded, str) or len(encoded) > 350000:
                    continue
                data = base64.b64decode(encoded, validate=True)
                if not data.startswith(b'\x89PNG\r\n\x1a\n'):
                    continue
                icons[domain] = data
                break
            except (RuntimeError, ValueError, TypeError, binascii.Error, subprocess.TimeoutExpired):
                continue
    return icons


def protect_history(folder):
    """Repair files from older installations without following linked entries."""
    icons = folder / 'icons'
    paths = [folder / 'history-domains.json', folder / 'history-domains.json.tmp']
    if icons.exists() or icons.is_symlink():
        private_directory(icons)
        paths.extend(icons.glob('*.png'))
        paths.extend(icons.glob('*.tmp'))
    for path in paths:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            continue
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f'Expected a regular, private history file: {path}')
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)


def publish(snapshot, folder, icons=None):
    # Only sanitized URL templates; never original URLs, search terms or history handles.
    protect_history(folder)
    if icons:
        icon_dir = folder / 'icons'
        private_directory(icon_dir)
        for domain, data in icons.items():
            if search_domain('https://' + domain + '/?q=icon') != domain or '/' in domain or '\\' in domain:
                raise ValueError('Invalid icon domain')
            target = icon_dir / (domain + '.png')
            atomic_write(target, data)
    destination = folder / 'history-domains.json'
    atomic_write(destination, (json.dumps(snapshot, indent=2) + '\n').encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ardia', default=find_ardia())
    parser.add_argument('--profile', help='Ardia profile id; defaults to its default profile')
    parser.add_argument('--max-pages', type=int, default=20, help='Maximum batches of 1,000 history entries')
    parser.add_argument('--output-dir', type=Path, help='Override the installed plugin page folder')
    args = parser.parse_args()
    if not args.ardia:
        parser.error('Install Ardia’s Command Line plugin first.')
    if not 1 <= args.max_pages <= 100:
        parser.error('--max-pages must be between 1 and 100')

    def call(method, params):
        proc = subprocess.run([args.ardia, 'call', method, '--params', json.dumps(params), '--json'],
                              capture_output=True, text=True, timeout=60)
        if proc.returncode:
            # Do not echo history output or query-bearing error details.
            raise RuntimeError('Ardia could not read history. Check that it is running with CLI control enabled.')
        return json.loads(proc.stdout)

    snapshot = scan(call, args.profile, args.max_pages)
    icons = cached_icons(snapshot['domains'], call, args.profile)
    snapshot['icons'] = {domain: 'icons/' + domain + '.png' for domain in icons}
    if args.output_dir:
        folders = [args.output_dir]
    else:
        config_plugins = Path(subprocess.check_output([args.ardia, 'plugins', 'path'], text=True).strip())
        installed = config_plugins / 'ardia-search' / 'page'
        if not installed.is_dir():
            parser.error('Install ardia-search first, or provide --output-dir.')
        folders = [installed]
    for folder in folders:
        publish(snapshot, folder, icons)
    print(f"Found {len(snapshot['domains'])} likely search domains in {snapshot['scanned']} history entries.")
    print(f"Included {len(icons)} cached website icons; missing icons use the globe fallback.")
    print(f"Inferred {len(snapshot['candidates'])} reusable query URL candidates.")
    print('Scan finished. Refresh the domain list in Search Shortcuts; no scanner remains running.')
    if not snapshot['complete']:
        print('This is a partial snapshot; Ardia or the configured scan limit capped the results.')


if __name__ == '__main__':
    main()
