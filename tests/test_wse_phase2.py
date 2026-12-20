# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Phase 2 (docs/WORK_PLAN.md): download and decrypt Black Myth: Wukong saves, read-only.

- Which PS5 title IDs are Wukong's (engine/wukongtitles.py), read from a fake transfer catalogue.
- What a decrypted save holds (engine/wukongsave.py), on fake save folders: no layout is assumed.
- The engine uses them in place of GTA VI's (engine/app.py hooks, the download worker).
- The report the user sends back holds no account ID, user name or console address.
- POST /api/upload and job_upload refuse while brand.SEND_TO_PS5 is off (it is on since Phase 5).
- The small page (ui-lite) is what the engine serves, with the attribution and no images or inline scripts."""
import email.message
import io
import json
import re
import sqlite3
import struct
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

import app            # noqa: E402
import brand          # noqa: E402
import pagecheck      # noqa: E402
import wukongsave     # noqa: E402
import wukongtitles   # noqa: E402

ATTRIBUTION = 'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)'
LITE = ROOT / 'ui-lite'


def make_sfo(subtitle='Chapter 1', account_hex='0102030405060708'):
    key = b'SUBTITLE\x00'
    val = subtitle.encode('utf-8') + b'\x00'
    kt_off = 20 + 16
    dt_off = kt_off + len(key)
    buf = bytearray(max(dt_off + len(val), 0x1c0))
    struct.pack_into('<4sIIII', buf, 0, b'\x00PSF', 0x101, kt_off, dt_off, 1)
    struct.pack_into('<HHIII', buf, 20, 0, 0x204, len(val), len(val), 0)
    buf[kt_off:kt_off + len(key)] = key
    buf[dt_off:dt_off + len(val)] = val
    buf[0x15c:0x164] = bytes.fromhex(account_hex)
    return bytes(buf)


def save_folder(top, files, sfo=True):
    """A decrypted save folder: files {relative path: bytes}, with sce_sys/param.sfo unless sfo is False."""
    top = Path(top)
    if sfo:
        (top / 'sce_sys').mkdir(parents=True, exist_ok=True)
        (top / 'sce_sys' / 'param.sfo').write_bytes(make_sfo())
    for rel, data in files.items():
        (top / rel).parent.mkdir(parents=True, exist_ok=True)
        (top / rel).write_bytes(data)
    return top


def random_bytes(n, seed=7):
    out, x = bytearray(), seed
    while len(out) < n:                         # a small LCG: near-random, and the same every run
        x = (x * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        out += x.to_bytes(8, 'little')
    return bytes(out[:n])


def request(method, path, body=None):
    data = json.dumps(body or {}).encode() if method == 'POST' else b''
    h = app.H.__new__(app.H)
    h.client_address, h.path, h.command, h.request_version = ('127.0.0.1', 50000), path, method, 'HTTP/1.1'
    h.requestline = '%s %s HTTP/1.1' % (method, path)
    h.headers = email.message.Message()
    h.headers['Host'] = 'localhost'
    if method == 'POST':
        h.headers['Content-Type'], h.headers['Content-Length'] = 'application/json', str(len(data))
    h.rfile, h.wfile = io.BytesIO(data), io.BytesIO()
    (h.do_POST if method == 'POST' else h.do_GET)()
    head, _, answer = h.wfile.getvalue().partition(b'\r\n\r\n')
    return int(head.split()[1]), head.decode('latin-1'), answer


class TitleIds(unittest.TestCase):
    def test_known_and_confirmed(self):
        self.assertEqual(wukongtitles.KNOWN[0], 'PPSA23226')
        self.assertIn('PPSA26286', wukongtitles.KNOWN)
        self.assertEqual(wukongtitles.CONFIRMED, ('PPSA23226',))

    def test_game_names(self):
        for name in ('Black Myth: Wukong', 'Black Myth: Wukong™', 'BLACK MYTH WUKONG', 'black myth:wukong',
                     '黑神话：悟空', '黑神話：悟空', 'Black Myth: Wukong Deluxe Edition'):
            self.assertTrue(wukongtitles.is_game_name(name), name)
        for name in ('Grand Theft Auto VI', 'Black Myth: Zhong Kui', 'Wukong', '', None, 42):
            self.assertFalse(wukongtitles.is_game_name(name), name)
        self.assertIs(wukongtitles.is_gta_name, wukongtitles.is_game_name)

    def catalogue(self, rows_app=(), rows_dir=(), rows_saves=()):
        db = sqlite3.connect(':memory:')
        db.execute('CREATE TABLE app_info_tbl (title_id TEXT, title_name TEXT)')
        db.execute('CREATE TABLE dir_entry_info_tbl (path TEXT, content_id TEXT)')
        db.execute('CREATE TABLE users_savedata_tbl (user_id INTEGER, title_id TEXT, path_to_title_id TEXT, last_modified_time INTEGER)')
        db.executemany('INSERT INTO app_info_tbl VALUES (?, ?)', rows_app)
        db.executemany('INSERT INTO dir_entry_info_tbl VALUES (?, ?)', rows_dir)
        db.executemany('INSERT INTO users_savedata_tbl VALUES (?, ?, ?, ?)', rows_saves)
        return db

    def test_read_catalogue(self):
        with closing(self.catalogue(
                rows_app=[('PPSA99999', 'Black Myth: Wukong'), ('PPSA01547', 'Grand Theft Auto VI')],
                rows_saves=[(0x1a2b3c4d, 'PPSA23226', 'PPSA23226', 1797000000),
                            (0x1a2b3c4d, 'PPSA01547', 'PPSA01547', 1797000001)])) as db:
            got = wukongtitles.read(db)
        self.assertEqual(got['titles'], ['PPSA23226', 'PPSA26286', 'PPSA99999'])     # a named Wukong title is added
        self.assertEqual(got['saved'], {('1a2b3c4d', 'PPSA23226'): 1797000000})      # GTA VI's save isn't Wukong's

    def test_read_catalogue_without_tables(self):
        with closing(sqlite3.connect(':memory:')) as db:
            got = wukongtitles.read(db)
        self.assertEqual(got, {'titles': list(wukongtitles.KNOWN), 'content': {}, 'saved': {}})


class Classify(unittest.TestCase):
    def test_kinds(self):
        C = wukongsave.classify
        self.assertEqual(C(b'GVAS\x02\x00\x00\x00' + bytes(100)), 'gvas')
        self.assertEqual(C(b'\x78\x9c' + bytes(50)), 'zlib')
        self.assertEqual(C(b'\x1f\x8b\x08' + bytes(50)), 'gzip')
        self.assertEqual(C(bytes(4096)), 'zeros')
        self.assertEqual(C(random_bytes(65536)), 'high-entropy')
        self.assertEqual(C(b'hello world\n'), 'text')
        self.assertEqual(C(b''), 'empty')
        self.assertEqual(C(b'abc', size=0), 'empty')
        self.assertEqual(C(b'\x01\x02\x03\xff' * 10), 'unknown')

    def test_entropy(self):
        self.assertEqual(wukongsave.entropy(b''), 0.0)
        self.assertEqual(wukongsave.entropy(b'aaaa'), 0.0)
        self.assertAlmostEqual(wukongsave.entropy(bytes(range(256))), 8.0)

    def test_slot_label(self):
        self.assertEqual(wukongsave.slot_label('sdimg_ArchiveSaveFile2'), 'ArchiveSaveFile2')
        self.assertEqual(wukongsave.slot_label('ArchiveSaveFile2'), 'ArchiveSaveFile2')


class SaveFolders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_files_listing(self):
        top = save_folder(self.root / 'a', {'ue4savegame.dpx.sav': b'GVAS' + bytes(60), 'extra/b.bin': random_bytes(70000)})
        listing = wukongsave.files(top)
        self.assertEqual([f['path'] for f in listing], ['extra/b.bin', 'ue4savegame.dpx.sav', 'sce_sys/param.sfo'])
        main = next(f for f in listing if f['path'] == 'ue4savegame.dpx.sav')
        self.assertEqual(main['size'], 64)
        self.assertEqual(main['magic'], 'GVAS')
        self.assertEqual(main['kind'], 'gvas')
        self.assertEqual(main['head'], '47 56 41 53' + ' 00' * 12)
        self.assertEqual(next(f for f in listing if f['path'] == 'extra/b.bin')['kind'], 'high-entropy')

    def test_main_file(self):
        top = save_folder(self.root / 'a', {'ue4savegame.dpx.sav': b'x' * 10, 'big.bin': b'y' * 1000})
        self.assertEqual(wukongsave.main_file(wukongsave.files(top))['path'], 'ue4savegame.dpx.sav')    # the hint wins
        top = save_folder(self.root / 'b', {'small.bin': b'x' * 10, 'big.bin': b'y' * 1000})
        self.assertEqual(wukongsave.main_file(wukongsave.files(top))['path'], 'big.bin')                # else the largest
        top = save_folder(self.root / 'c', {})
        self.assertIsNone(wukongsave.main_file(wukongsave.files(top)))                                  # sce_sys isn't one

    def test_copy_problem(self):
        self.assertIsNone(wukongsave.copy_problem(save_folder(self.root / 'ok', {'s.sav': b'GVAS'})))
        self.assertEqual(wukongsave.copy_problem(save_folder(self.root / 'nosfo', {'s.sav': b'GVAS'}, sfo=False)),
                         'no param.sfo in it')
        self.assertEqual(wukongsave.copy_problem(save_folder(self.root / 'none', {})), 'no save file in it')
        self.assertEqual(wukongsave.copy_problem(save_folder(self.root / 'zero', {'s.sav': b''})), 'its save files are empty')

    def test_empty_copy(self):
        self.assertTrue(wukongsave.empty_copy(save_folder(self.root / 'z', {'s.sav': bytes(4096)})))
        self.assertFalse(wukongsave.empty_copy(save_folder(self.root / 'g', {'s.sav': b'GVAS' + bytes(10)})))
        self.assertFalse(wukongsave.empty_copy(save_folder(self.root / 'n', {'s.sav': bytes(10)}, sfo=False)))

    def test_read_slot(self):
        top = save_folder(self.root / 'a', {'ue4savegame.dpx.sav': b'GVAS' + bytes(60)})
        slot = wukongsave.read_slot('sdimg_ArchiveSaveFile2', top, {'SUBTITLE': 'Chapter 3', '_account': 'acc'})
        self.assertEqual(slot['file'], 'sdimg_ArchiveSaveFile2')
        self.assertEqual(slot['label'], 'ArchiveSaveFile2')
        self.assertEqual(slot['game'], 'wukong')
        self.assertEqual(slot['subtitle'], 'Chapter 3')
        self.assertEqual(slot['main'], 'ue4savegame.dpx.sav')
        self.assertTrue(slot['innerFound'])
        self.assertEqual(slot['size'], 64)
        for key in ('items', 'ammo', 'changes'):        # the keys app.py's other code reads, empty for Wukong
            self.assertEqual(slot[key], [])

    def test_engine_read_slot_hook(self):
        top = save_folder(self.root / 'a', {'ArchiveSaveFile.0.sav': random_bytes(5000)})
        slot = app.read_slot('sdimg_ArchiveSaveFile0', top)
        self.assertEqual(slot['game'], 'wukong')
        self.assertEqual(slot['subtitle'], 'Chapter 1')
        self.assertFalse(slot['innerFound'])
        self.assertEqual(slot['main'], 'ArchiveSaveFile.0.sav')
        self.assertIsNone(app.copy_problem('sdimg_ArchiveSaveFile0', top))
        self.assertFalse(app.empty_copy('sdimg_ArchiveSaveFile0', top))

    def test_image_entry(self):
        img = self.root / 'sdimg_ArchiveSaveFile0'
        img.write_bytes(bytes(8) + wukongsave.PFS_MAGIC + bytes(wukongsave.PFS_BLOCK - 12))
        self.assertEqual(wukongsave.image_entry(img, max_image=1 << 20),
                         {'name': img.name, 'size': 65536, 'pfsMagic': True, 'wholeBlocks': True, 'overLimit': False})
        odd = self.root / 'other'
        odd.write_bytes(b'nope')
        got = wukongsave.image_entry(odd)
        self.assertEqual((got['pfsMagic'], got['wholeBlocks']), (False, False))
        self.assertEqual(wukongsave.image_entry(self.root / 'missing')['size'], None)

    def test_export_zip_leaves_out_sce_sys(self):
        top = save_folder(self.root / 'a', {'ue4savegame.dpx.sav': b'GVAS1234', 'sub/x.bin': b'abc'})
        with zipfile.ZipFile(io.BytesIO(wukongsave.export_zip(top, 'ArchiveSaveFile0'))) as z:
            self.assertEqual(sorted(z.namelist()), ['ArchiveSaveFile0/sub/x.bin', 'ArchiveSaveFile0/ue4savegame.dpx.sav'])
            self.assertEqual(z.read('ArchiveSaveFile0/ue4savegame.dpx.sav'), b'GVAS1234')
        with self.assertRaises(ValueError):
            wukongsave.export_zip(save_folder(self.root / 'b', {}), 'x')


class Report(unittest.TestCase):
    def test_report_shape_and_privacy(self):
        slots = [{'file': 'sdimg_ArchiveSaveFile0', 'label': 'ArchiveSaveFile0', 'dir': 'C:/Users/x/secret',
                  'account': 'deadbeef', 'main': 'a.sav', 'innerFound': False, 'files': [{'path': 'a.sav'}]},
                 {'file': 'sdimg_ArchiveSaveFile1', 'decrypt': 'failed', 'decryptError': {'code': 'garlic_unavailable', 'detail': 'x'}}]
        r = wukongsave.report({'name': 'Wukong Save Editor'}, 'wukong', 'PPSA23226', True, '14400005',
                              [{'name': 'sdimg_ArchiveSaveFile0', 'size': 65536}], slots,
                              [{'file': 'sdimg_ArchiveSaveFile9', 'why': 'empty', 'subtitle': 's'}],
                              ['Saves/1a2b3c4d/PPSA23226 for Player'] * 100, private=['1a2b3c4d', 'Player'])
        text = json.dumps(r)
        for secret in ('1a2b3c4d', 'Player', 'deadbeef', 'secret'):
            self.assertNotIn(secret, text)
        self.assertEqual(len(r['log']), wukongsave.LOG_LINES)
        self.assertEqual(r['slots'][0]['decrypt'], 'done')
        self.assertEqual(r['slots'][1], {'file': 'sdimg_ArchiveSaveFile1', 'label': 'ArchiveSaveFile1', 'subtitle': '',
                                         'savedAt': None, 'decrypt': 'failed', 'decryptError': 'garlic_unavailable'})
        self.assertEqual(r['skipped'], [{'file': 'sdimg_ArchiveSaveFile9', 'why': 'empty'}])
        self.assertTrue(r['titleConfirmed'])

    def test_report_endpoint_without_a_download(self):
        with patch.dict(app.STATE, {'session': None, 'slots': [], 'skipped': [], 'user': None, 'title': None}):
            code, _, body = request('GET', '/api/wukong/report')
        self.assertEqual(code, 200)
        got = json.loads(body)
        self.assertEqual((got['game'], got['images'], got['slots']), ('wukong', [], []))

    def test_report_and_export_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            sess = Path(tmp) / 'sessions' / '20261219-120000'
            img_dir = sess / 'lib' / 'Saves' / '1a2b3c4d' / 'PPSA23226'
            img_dir.mkdir(parents=True)
            (img_dir / 'sdimg_ArchiveSaveFile0').write_bytes(bytes(8) + wukongsave.PFS_MAGIC + bytes(65536 - 12))
            dec = save_folder(sess / 'dec' / 'sdimg_ArchiveSaveFile0', {'ue4savegame.dpx.sav': b'GVAS' + bytes(28)})
            slot = app.read_slot('sdimg_ArchiveSaveFile0', dec)
            state = {'session': str(sess), 'slots': [slot], 'skipped': [], 'title': 'PPSA23226',
                     'user': {'id': '1a2b3c4d', 'name': 'Player'}, 'users': [{'id': '1a2b3c4d', 'name': 'Player'}],
                     'console': {'host': '192.0.2.10', 'hostId': 'AABBCCDDEEFF', 'firmware': '14400005', 'name': 'PS5'}}
            job_log = [{'t': 1797000000.0, 'm': 'Saves/1a2b3c4d/PPSA23226 for Player'}, 'a plain line']
            with patch.dict(app.STATE, state), patch.dict(app.JOB, {'log': job_log}):
                code, _, body = request('GET', '/api/wukong/report')
                self.assertEqual(code, 200)
                got = json.loads(body)
                self.assertEqual(got['title'], 'PPSA23226')
                self.assertEqual(got['images'][0]['name'], 'sdimg_ArchiveSaveFile0')
                self.assertTrue(got['images'][0]['pfsMagic'])
                self.assertEqual(got['slots'][0]['main'], 'ue4savegame.dpx.sav')
                self.assertEqual(got['log'], ['Saves/<account>/PPSA23226 for <account>', 'a plain line'])   # {t, m} entries
                for secret in ('1a2b3c4d', 'Player', '192.0.2.10', 'AABBCCDDEEFF', tmp):
                    self.assertNotIn(secret, body.decode('utf-8'))
                code, head, body = request('GET', '/api/wukong/export?file=sdimg_ArchiveSaveFile0')
                self.assertEqual(code, 200)
                self.assertIn('application/zip', head)
                self.assertIn('attachment; filename="wukong-ArchiveSaveFile0-20261219-120000.zip"', head)
                with zipfile.ZipFile(io.BytesIO(body)) as z:
                    self.assertEqual(z.namelist(), ['ArchiveSaveFile0/ue4savegame.dpx.sav'])
                code, _, _ = request('GET', '/api/wukong/export?file=sdimg_Nope')
                self.assertEqual(code, 404)


class EngineIsWukong(unittest.TestCase):
    def test_titles_module(self):
        self.assertEqual(brand.GAME, 'wukong')
        self.assertIs(brand.titles_module(), wukongtitles)
        self.assertIs(app.gtatitles, wukongtitles)
        self.assertEqual(list(app.GTA_TITLES), list(wukongtitles.KNOWN))

    def test_worker_uses_wukong_titles(self):
        src = (ROOT / 'engine' / 'workers' / 'dl_worker.py').read_text('utf-8')
        self.assertIn('gtatitles = brand.titles_module()', src)
        self.assertNotRegex(src, r'(?m)^import gtatitles')

    def test_slot_names(self):
        for name in ('sdimg_ArchiveSaveFile2', 'sdimg_ArchiveSaveFile_10', 'sdimg_SAVEDATASARC0001'):
            self.assertTrue(app.SLOT_RE.fullmatch(name), name)
        for name in ('ArchiveSaveFile2', 'sdimg_', 'sdimg_../x', 'sdimg_a b'):
            self.assertFalse(app.SLOT_RE.fullmatch(name), name)
        self.assertEqual(app.inner_name('sdimg_ArchiveSaveFile2'), 'ArchiveSaveFile2')


REAL_IMAGES = ('sdimg_ArchiveSaveFile1', 'sdimg_ShareArchiveSaveFile', 'sdimg_UserSettingSaveGame',
               'sdimg_sce_bu_ArchiveSaveFile1', 'sdimg_sce_bu_ShareArchiveSaveFile', 'sdimg_sce_bu_UserSettingSaveGame')


class RealDownloadNames(unittest.TestCase):
    """The first real download (19 Dec 2026, PPSA23226, 14.42): six 21,299,200-byte images, three of them the PS5's own
    backup copies (sdimg_sce_bu_...). It stopped at 'invalid cache scope' (slotreuse.scope knew GTA VI's names only)."""

    def test_backup_copies_are_not_saves(self):
        self.assertEqual([n for n in REAL_IMAGES if app.SLOT_RE.fullmatch(n)], list(REAL_IMAGES[:3]))

    def test_game_save_first(self):
        self.assertEqual(app.page_order(list(REAL_IMAGES[:3])),
                         ['sdimg_ArchiveSaveFile1', 'sdimg_ShareArchiveSaveFile', 'sdimg_UserSettingSaveGame'])
        self.assertEqual(wukongsave.page_order(['sdimg_ArchiveSaveFile2', 'sdimg_Zed', 'sdimg_ArchiveSaveFile10']),
                         ['sdimg_ArchiveSaveFile10', 'sdimg_ArchiveSaveFile2', 'sdimg_Zed'])

    def test_cache_scope(self):
        import slotreuse
        for name in REAL_IMAGES[:3]:
            self.assertTrue(str(slotreuse.scope(Path('C:/cache'), '1a2b3c4d', 'PPSA23226', name)).endswith(name))
        for name in ('sdimg_sce_bu_ArchiveSaveFile1', 'sdimg_../x', 'ArchiveSaveFile1'):
            with self.assertRaises(ValueError):
                slotreuse.scope(Path('C:/cache'), '1a2b3c4d', 'PPSA23226', name)

    def test_decrypt_first_on_the_real_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            sess = Path(tmp) / 'sessions' / '20261219-232917'
            img_dir = sess / 'lib' / 'Saves' / '1a2b3c4d' / 'PPSA23226'
            img_dir.mkdir(parents=True)
            for n in REAL_IMAGES:
                (img_dir / n).write_bytes(bytes(8) + wukongsave.PFS_MAGIC + bytes(65536 - 12))
            asked = []

            def fake_decrypt(sess_, f, cache, progress=True, report=None):
                asked.append(f.name)
                dec = save_folder(sess_ / 'dec' / f.name, {'ArchiveSaveFile.sav': random_bytes(4096)})
                return app.read_slot(f.name, dec)
            imgs = sorted(img_dir.iterdir())
            with patch.object(app, 'decrypt_now', fake_decrypt), patch.object(app, 'stage', lambda *a, **k: None):
                order, ready, skipped, reused = app._decrypt_first(sess, imgs, '1a2b3c4d', 'PPSA23226', Path(tmp) / 'console')
        self.assertEqual(order, ['sdimg_ArchiveSaveFile1', 'sdimg_ShareArchiveSaveFile', 'sdimg_UserSettingSaveGame'])
        self.assertEqual(asked, ['sdimg_ArchiveSaveFile1'])       # one GarlicSaves job: the game's save
        self.assertEqual(list(ready), ['sdimg_ArchiveSaveFile1'])
        self.assertEqual((skipped, reused), ([], 0))
        slots = list(ready.values()) + [app.waiting_slot(n) for n in order if n not in ready]
        self.assertEqual(app.prefetch_choice(slots), 'sdimg_ShareArchiveSaveFile')     # and one in the background


class SendSwitch(unittest.TestCase):
    """Sending is on since Phase 5 (the user's go, 20 Dec 2026); switched off, it refuses every send."""
    def test_switch_is_on(self):
        self.assertTrue(brand.SEND_TO_PS5)

    def test_upload_endpoint_refuses_when_off(self):
        with patch.object(brand, 'SEND_TO_PS5', False), \
                patch.dict(app.STATE, {'console': {'host': '192.0.2.10', 'hostId': 'AABBCCDDEEFF', 'firmware': '14400005',
                                                   'name': 'PS5'}, 'readyToUpload': True, 'localEdit': False}):
            code, _, body = request('POST', '/api/upload')
        self.assertEqual(code, 409)
        self.assertEqual(json.loads(body)['error'], 'send_disabled')

    def test_upload_job_refuses_when_off(self):
        with patch.object(brand, 'SEND_TO_PS5', False), self.assertRaises(app.Fail) as e:
            app.job_upload()
        self.assertEqual(e.exception.code, 'send_disabled')


class LitePage(unittest.TestCase):
    def test_engine_serves_ui_lite(self):
        self.assertEqual(brand.UI_DIR, 'ui-lite')
        self.assertEqual(app.PAGE, ROOT / 'ui-lite')
        self.assertEqual(pagecheck.check(LITE), [])
        code, head, body = request('GET', '/')
        self.assertEqual(code, 200)
        self.assertIn(b'<title>Wukong Save Editor</title>', body)
        self.assertIn("script-src 'self'", head)

    def test_attribution_and_notices(self):
        page = (LITE / 'index.html').read_text('utf-8')
        footer = page[page.index('<footer>'):]
        self.assertIn(ATTRIBUTION, footer)
        self.assertIn('https://savegarage.dev/support', footer)
        self.assertIn('modified, unofficial version of Save Garage', footer)
        self.assertIn('not made, checked or supported by NotHGM', footer)
        credits = footer[footer.index('id="credits"'):]
        self.assertIn(ATTRIBUTION, credits)

    def test_credits_endpoint(self):
        code, _, body = request('GET', '/api/wukong/credits')
        self.assertEqual(code, 200)
        got = json.loads(body)
        self.assertIn(ATTRIBUTION, got['notice'])
        for author in ('NotHGM', 'earthonion', 'CoreyLyu76', 'EizoVoid', 'Noamb15'):
            self.assertIn(author, got['notice'] + got['credits'])

    def test_light_and_plain(self):
        page = (LITE / 'index.html').read_text('utf-8')
        self.assertNotRegex(page, r'<script(?![^>]*\bsrc=)')      # no inline script (the page's CSP has none)
        # no pictures but our own icon beside the name (Phase 1b): never GTA artwork
        self.assertEqual(page.count('<img'), 1)
        self.assertIn('<img class="logo" src="icon.svg"', page)
        self.assertNotRegex(page, r'(?i)gta|rockstar')
        total = sum(f.stat().st_size for f in LITE.iterdir() if f.is_file())
        self.assertLess(total, 100 * 1024)
        js = (LITE / 'app.js').read_text('utf-8')
        # upstream's GTA VI edits never; the send steps came in Phase 5, and the engine refuses a send while
        # brand.SEND_TO_PS5 is off (tests/test_wse_phase5.py)
        self.assertNotIn('/api/patch', js)
        self.assertEqual(re.findall(r'fetch\(([^)]*)\)', js), ['path, opt'])   # one way out: api(), to this server


if __name__ == '__main__':
    unittest.main()
