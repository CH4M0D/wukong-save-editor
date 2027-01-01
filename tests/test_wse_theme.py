# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The player's own pictures on the page (engine/wukongtheme.py): only plain picture files right in the data folder's
theme/ folder are listed and served; nothing else on the computer can be read through it, and the app ships none."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tests'))

import app                     # noqa: E402
import wukongtheme as wt       # noqa: E402
from test_wse_phase2 import request   # noqa: E402

JPEG = b'\xff\xd8\xff\xe0' + b'\x00' * 60
PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 60
WEBP = b'RIFF\x00\x00\x00\x00WEBPVP8 ' + b'\x00' * 60


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.top = self.data / 'theme'
        self.top.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_lists_only_pictures(self):
        (self.top / 'b shot.jpg').write_bytes(JPEG)
        (self.top / 'a.PNG').write_bytes(PNG)
        (self.top / 'c.webp').write_bytes(WEBP)
        (self.top / 'notes.txt').write_bytes(b'hi')
        (self.top / '.hidden.jpg').write_bytes(JPEG)
        (self.top / 'sub').mkdir()
        (self.top / 'sub' / 'd.jpg').write_bytes(JPEG)
        got = wt.pictures(self.data)
        self.assertEqual(got['pictures'], ['a.PNG', 'b shot.jpg', 'c.webp'])
        self.assertEqual(got['folder'], str(self.top))

    def test_makes_the_folder(self):
        self.top.rmdir()
        self.assertEqual(wt.pictures(self.data)['pictures'], [])
        self.assertTrue(self.top.is_dir())

    def test_read_checks_name_place_and_bytes(self):
        (self.top / 'ok.jpg').write_bytes(JPEG)
        (self.top / 'fake.jpg').write_bytes(b'<script>alert(1)</script>')
        (self.data / 'outside.jpg').write_bytes(JPEG)
        self.assertEqual(wt.read(self.data, 'ok.jpg'), (JPEG, 'image/jpeg'))
        for name in ('fake.jpg', '../outside.jpg', '..\\outside.jpg', 'sub/d.jpg', '/etc/passwd', 'C:\\x.jpg',
                     'missing.jpg', '', None, 'ok.jpg\x00.txt', 'config.json'):
            self.assertIsNone(wt.read(self.data, name), name)

    def test_too_big_is_refused(self):
        (self.top / 'big.png').write_bytes(PNG)
        with patch.object(wt, 'MAX_BYTES', 10):
            self.assertIsNone(wt.read(self.data, 'big.png'))
            self.assertEqual(wt.pictures(self.data)['pictures'], [])


class Endpoints(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        (self.data / 'theme').mkdir()
        (self.data / 'theme' / 'shot.png').write_bytes(PNG)
        self.p = patch.object(app, 'DATA', self.data)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_list_and_picture(self):
        code, _, body = request('GET', '/api/wukong/theme')
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)['pictures'], ['shot.png'])
        code, head, body = request('GET', '/api/wukong/theme/picture?name=shot.png')
        self.assertEqual((code, body), (200, PNG))
        self.assertIn('Content-Type: image/png', head)
        self.assertIn('X-Content-Type-Options: nosniff', head)
        code, _, _ = request('GET', '/api/wukong/theme/picture?name=..%2Fconfig.json')
        self.assertEqual(code, 404)

    def test_in_this_build(self):
        self.assertTrue(app.in_this_build('/api/wukong/theme'))
        self.assertTrue(app.in_this_build('/api/wukong/theme/picture'))


class ShipsNoGamePictures(unittest.TestCase):
    def test_no_theme_pictures_in_the_app(self):
        self.assertFalse((ROOT / 'ui-lite' / 'theme').exists())
        page = (ROOT / 'ui-lite' / 'index.html').read_text('utf-8') + (ROOT / 'ui-lite' / 'style.css').read_text('utf-8')
        self.assertNotIn('.jpg', page)
        self.assertNotIn('.webp', page)


if __name__ == '__main__':
    unittest.main()
