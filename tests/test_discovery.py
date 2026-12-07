import json
import tempfile
from pathlib import Path
import unittest

from search_companion.discover import cached_icons, publish, scan, search_domain, search_template
import base64


class DiscoveryTests(unittest.TestCase):
    def test_templates_remove_searches_and_private_parameters(self):
        self.assertEqual(search_template('https://pub.dev/packages?q=my+private+search&utm_source=email&token=secret#private'),
                         'https://pub.dev/packages?q=%s')
        self.assertEqual(search_template('https://example.com/search/private-search?session=secret'),
                         'https://example.com/search/%s')
        for url in ['https://example.com/users/private-id/search?q=secret',
                    'https://example.com/search?q=one&query=two',
                    'https://example.com/search/%25s?q=secret',
                    'https://user:pass@example.com/search?q=secret']:
            with self.subTest(url=url):
                self.assertIsNone(search_template(url))

    def test_cached_icons_try_www_and_skip_invalid_data(self):
        png = b'\x89PNG\r\n\x1a\n' + b'test'
        def call(method, params):
            self.assertEqual(method, 'favicons.get')
            if params['url'] == 'https://www.example.com/':
                return {'found': True, 'mime': 'image/png', 'data': base64.b64encode(png).decode()}
            if 'bad.example' in params['url']:
                return {'found': True, 'mime': 'image/png', 'data': 'invalid'}
            return {'found': False}
        icons = cached_icons(['example.com', 'missing.example', 'bad.example'], call)
        self.assertEqual(icons, {'example.com': png})
        with tempfile.TemporaryDirectory() as folder:
            publish({'domains': ['example.com'], 'icons': {'example.com': 'icons/example.com.png'}}, Path(folder), icons)
            self.assertEqual((Path(folder) / 'icons/example.com.png').read_bytes(), png)

    def test_query_and_path_searches(self):
        for url, expected in [
            ('https://pub.dev/packages?q=kaisel', 'pub.dev'),
            ('https://www.example.com/search?query=private+query', 'example.com'),
            ('https://docs.example.com/search/some%20term', 'docs.example.com'),
            ('https://example.com/?s=widgets', 'example.com'),
        ]:
            with self.subTest(url=url):
                self.assertEqual(search_domain(url), expected)

    def test_non_searches_and_redirects(self):
        for url in ['https://example.com/?q=', 'https://example.com/?search=true',
                    'https://example.com/?page=2', 'https://example.com/url?q=secret',
                    'https://example.com/oauth/callback?q=secret', 'file:///search?q=secret',
                    'https://user:password@example.com/?q=secret', 'https://[bad/?q=x',
                    'https://example.com:8443/?q=private', 'http://example.com:443/?q=private',
                    'https://example.com:bad/?q=private', 'https://example.com/search']:
            with self.subTest(url=url):
                self.assertIsNone(search_domain(url))

    def test_pagination_deduplication_and_domain_only_publication(self):
        calls = []
        def call(method, params):
            calls.append(params)
            if not params['offset']:
                return {'items': [{'url': 'https://pub.dev/packages?q=private-one'},
                                  {'url': 'https://www.pub.dev/packages?q=private-two'},
                                  {'url': 'https://clipped.example/?q=private-three', 'clipped': True}],
                        'nextOffset': 3, 'truncated': False}
            return {'items': [{'url': 'https://other.example/search/private-four'}], 'nextOffset': None, 'truncated': False}
        snapshot = scan(call)
        self.assertEqual(snapshot['domains'], ['other.example', 'pub.dev'])
        self.assertTrue(snapshot['complete'])
        self.assertEqual(calls[0]['until'], calls[1]['until'])
        with tempfile.TemporaryDirectory() as folder:
            publish(snapshot, Path(folder))
            text = (Path(folder) / 'history-domains.json').read_text()
            self.assertNotIn('private-', text)
            self.assertIn('https://pub.dev/packages?q=%s', text)
            self.assertEqual(json.loads(text)['scanned'], 4)

    def test_bounded_scan_reports_partial(self):
        def call(method, params):
            return {'items': [{'url': 'https://example.com/?q=term'}], 'nextOffset': params['offset'] + 1}
        self.assertFalse(scan(call, max_pages=1)['complete'])


if __name__ == '__main__':
    unittest.main()
