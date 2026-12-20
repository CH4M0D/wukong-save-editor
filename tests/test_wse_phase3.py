# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Phase 3 (docs/WORK_PLAN.md, docs/wukong-save-format.md): the save file's layout, read-only.

- The container: protobuf {1: header, 2: payload}, the payload XOR-ed with the fixed key, the header's MD5 checksum.
- Lossless: unpack then pack gives the same bytes, odd encodings and unknown fields included.
- The values (level, Will, sparks, EXP, items, stat pills...) at the paths the PC research and the user's save agree on,
  without the private parts (the platform account, the user name).
- GET /api/wukong/values and the page's Values view.
The saves here are built in the test with its own small encoder, not with the module's. The user's real save is never
committed: set WSE_REAL_SAVE to a ue4savegame.dpx.sav to run the last test on it."""
import contextlib
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tests'))

import app             # noqa: E402
import wukongformat as wf   # noqa: E402
from test_wse_phase2 import request, save_folder   # noqa: E402

KEY = bytes([0x7B, 0x5C, 0xDA, 0x91, 0x3E, 0xFC, 0xDA, 0x37])
SALT = b'lhx2tkh6lj1wj8jmrgs3k1xb2brusehx'
NAME = 'SecretPlayerName'
ACCOUNT = '9000000000000000001'


# ---- the test's own protobuf writer (independent of wukongformat's) ----
def vint(n):
    n &= (1 << 64) - 1
    out = b''
    while n >= 0x80:
        out += bytes([n & 0x7F | 0x80])
        n >>= 7
    return out + bytes([n])


def f_int(num, v):
    return vint(num << 3) + vint(v)


def f_len(num, data):
    if isinstance(data, str):
        data = data.encode()
    return vint(num << 3 | 2) + vint(len(data)) + data


def f_f32(num, x):
    return vint(num << 3 | 5) + struct.pack('<f', x)


def naive_xor(data):
    return bytes(b ^ KEY[i % 8] for i, b in enumerate(data))


def archive(level=66, will=77913, xp=3547, xp_total=188544, sparks=1, playthrough=1, extra=b''):
    base = f_int(1, 10000) + f_len(2, NAME) + f_int(4, level) + f_int(11, 14)
    bag = (f_len(1, f_int(1, 1) + f_int(2, will))
           + f_len(2, f_int(1, 1104) + f_int(2, 1))
           + f_len(2, f_int(1, 2204) + f_int(2, 6) + f_int(3, 4))
           + f_len(3, f_int(1, 15014) + f_int(4, 1))
           + f_len(4, f_int(1, 1003) + f_int(2, 3))
           + f_len(4, f_int(1, 1157) + f_int(2, 2))
           + f_len(7, f_int(1, 8012) + f_int(2, 1)))
    relic = f_int(1, 4091) + f_len(4, f_int(1, 200101) + f_int(2, 1)) + f_len(4, f_int(1, 200102)) + f_len(4, f_int(1, 200103))
    progress = (f_int(1, xp) + f_int(2, sparks) + f_len(4, f_int(1, 100101) + f_int(2, 1))
                + f_len(4, f_int(1, 100106) + f_int(2, 2)) + f_int(7, xp_total) + f_len(8, relic))
    actor = f_len(1, f_int(5, 1)) + f_len(2, progress) + (f_int(3, playthrough) if playthrough else b'')
    role_cs = f_len(1, base) + f_len(2, bag) + f_len(3, actor)
    stats = f_len(2, f_len(1, f_len(1, f_f32(2, 176840.0))))
    return f_len(1, f_len(1, role_cs) + stats) + f_len(2, f_len(1, f_int(1, 13))) + f_len(5, vint(1)) + extra


def save_file(arch=None, encrypt=1, md5=None, header_extra=b''):
    arch = archive() if arch is None else arch
    stored = naive_xor(arch) if encrypt else arch
    digest = md5 if md5 is not None else hashlib.md5(stored + SALT).hexdigest()
    header = (f_len(1, digest) + f_int(4, 1788) + f_int(5, 1797706563) + f_int(6, 1777534806) + f_int(7, 14)
              + (f_int(8, 1) if encrypt else b'') + f_len(9, '11111111-2222-4333-8444-555555555555')
              + f_int(10, 19098) + f_int(11, 23672) + f_len(12, ACCOUNT)
              + f_len(13, '66666666-7777-4888-9999-aaaaaaaaaaaa') + header_extra)
    return f_len(1, header) + f_len(2, stored)


class Container(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(wf.XOR_KEY, KEY)
        self.assertEqual(wf.XOR_KEY, (4024806562674138235).to_bytes(8, 'little'))   # the game's long constant
        self.assertEqual(wf.MD5_SALT, SALT)

    def test_xor(self):
        self.assertEqual(wf.xor(bytes(8)), KEY)
        self.assertEqual(wf.xor(b''), b'')
        for n in (1, 7, 8, 9, 1000, 4099):
            data = bytes((i * 37 + 11) & 0xFF for i in range(n))
            self.assertEqual(wf.xor(data), naive_xor(data))
            self.assertEqual(wf.xor(wf.xor(data)), data)
        self.assertEqual(wf.xor(b'\xff' * 3 + bytes(5)), naive_xor(b'\xff' * 3 + bytes(5)))   # leading zeros kept

    def test_checksum(self):
        self.assertEqual(wf.checksum(b'abc'), hashlib.md5(b'abc' + SALT).hexdigest())

    def test_unpack(self):
        save = wf.unpack(save_file())
        self.assertTrue(save.encrypted)
        self.assertEqual(save.archive, archive())
        self.assertTrue(save.checksum_ok())
        self.assertEqual(save.header_int(wf.H_BUILD_SAVED), 23672)

    def test_round_trip_is_byte_identical(self):
        odd = (b'\x08\x80\x00'                      # field 1 = 0 written in two bytes (not canonical)
               + f_int(999, 5) + f_len(77, b'\x00\xff') + vint(30 << 3 | 1) + bytes(8))   # unknown fields, fixed64
        for raw in (save_file(), save_file(encrypt=0), save_file(archive(extra=odd)),
                    save_file(header_extra=f_int(50, 1))):
            self.assertEqual(wf.pack(wf.unpack(raw)), raw)

    def test_pack_recomputes_checksum_after_a_change(self):
        save = wf.unpack(save_file())
        save.archive = archive(will=12345)
        out = wf.pack(save)
        again = wf.unpack(out)
        self.assertTrue(again.checksum_ok())
        self.assertEqual(wf.values(again)['will'], 12345)
        self.assertEqual(out, save_file(archive(will=12345)))       # the same bytes the game's layout gives
        self.assertEqual(again.header_text(wf.H_ACCOUNT), ACCOUNT)   # the rest of the header is kept

    def test_bad_checksum_is_seen(self):
        save = wf.unpack(save_file(md5='0' * 32))
        self.assertFalse(save.checksum_ok())
        self.assertFalse(wf.values(save)['checks']['checksum'])
        raw = bytearray(save_file())
        raw[-1] ^= 0x01                              # one bit of the stored payload
        self.assertFalse(wf.unpack(bytes(raw)).checksum_ok())

    def test_not_a_save(self):
        share = f_len(1, f_len(1, '66666666-7777-4888-9999-aaaaaaaaaaaa') + f_len(2, 'a' * 32) + f_int(3, 1)) + f_len(2, b'\x00')
        for raw in (b'', b'GVAS' + bytes(28), b'\x0f\x00', save_file()[:-3], share,
                    save_file() + f_len(2, b''),                         # two payloads
                    f_len(2, b'') ,                                      # no header
                    save_file(md5='Z' * 32)):
            with self.assertRaises(wf.FormatError, msg=raw[:20]):
                wf.unpack(raw)
        with self.assertRaises(wf.FormatError):                          # the payload isn't protobuf once un-XOR-ed
            wf.unpack(save_file(arch=b'\x07\x07\x07'))
        self.assertTrue(issubclass(wf.FormatError, ValueError))


class Wire(unittest.TestCase):
    def test_varints(self):
        for n in (0, 1, 127, 128, 300, 2 ** 31 - 1, 2 ** 63, 2 ** 64 - 1):
            self.assertEqual(wf.write_varint(n), vint(n))
            self.assertEqual(wf.read_varint(vint(n), 0), (n, len(vint(n))))
        self.assertEqual(len(wf.write_varint(-1)), 10)
        self.assertEqual(wf.signed64(wf.read_varint(wf.write_varint(-5), 0)[0]), -5)
        with self.assertRaises(wf.FormatError):
            wf.read_varint(b'\x80\x80', 0)
        with self.assertRaises(wf.FormatError):
            wf.read_varint(b'\xff' * 11, 0)

    def test_set_rewrites_only_that_field(self):
        buf = b'\x08\x80\x00' + f_int(2, 7)
        fields = wf.decode(buf)
        self.assertEqual(wf.encode(fields), buf)
        fields[1].set(7)                                      # same value: original bytes kept
        self.assertEqual(wf.encode(fields), buf)
        fields[1].set(300)
        self.assertEqual(wf.encode(fields), b'\x08\x80\x00' + f_int(2, 300))
        fields[0].set(1)
        self.assertEqual(wf.encode(fields), f_int(1, 1) + f_int(2, 300))


class Values(unittest.TestCase):
    def test_values(self):
        v = wf.values(wf.unpack(save_file()))
        self.assertEqual((v['level'], v['will'], v['sparks'], v['xp'], v['xpTotal'], v['playthrough']),
                         (66, 77913, 1, 3547, 188544, 1))
        self.assertEqual(v['playSeconds'], 176840)
        self.assertEqual(v['items'], [{'id': 1104, 'count': 1, 'stored': 0}, {'id': 2204, 'count': 6, 'stored': 4}])
        self.assertEqual(v['statPills'], [{'id': 1003, 'used': 3}, {'id': 1157, 'used': 2}])
        self.assertEqual(v['spirits'], [{'id': 8012, 'order': 1}])
        self.assertEqual(v['talents'], [{'id': 100101, 'level': 1}, {'id': 100106, 'level': 2}])
        self.assertEqual(v['relics'], [{'id': 4091, 'points': 0, 'unlocked': 1, 'nodes': 3}])
        self.assertEqual(v['header']['buildSaved'], 23672)
        self.assertEqual(v['header']['savedAt'], 1797706563)
        self.assertEqual(v['checks'], {'checksum': True, 'levelInRange': True, 'xpMatchesLevel': True, 'xpBelowNext': True})

    def test_private_parts_left_out(self):
        text = json.dumps(wf.values(wf.unpack(save_file())))
        self.assertNotIn(NAME, text)
        self.assertNotIn(ACCOUNT, text)

    def test_missing_fields_are_zero(self):
        v = wf.values(wf.unpack(save_file(archive(sparks=0, playthrough=0))))
        self.assertEqual((v['sparks'], v['playthrough']), (0, 0))
        v = wf.values(wf.unpack(save_file(arch=f_len(5, b''))))       # no role data at all
        self.assertEqual((v['level'], v['will'], v['items'], v['playSeconds']), (0, 0, [], None))
        self.assertFalse(v['checks']['levelInRange'])

    def test_level_table(self):
        self.assertEqual(len(wf.EXP_TO_NEXT), 341)
        self.assertEqual(wf.MAX_LEVEL, 342)
        self.assertEqual(wf.level_start_exp(1), 0)
        self.assertEqual(wf.level_start_exp(2), 342)
        self.assertEqual(wf.level_start_exp(66), 184997)     # the user's PS5 save: 188544 - 3547 at level 66
        self.assertIsNone(wf.level_start_exp(0))
        self.assertIsNone(wf.level_start_exp(343))
        self.assertTrue(all(a < b for a, b in zip(wf.EXP_TO_NEXT, wf.EXP_TO_NEXT[1:])))
        v = wf.values(wf.unpack(save_file(archive(xp_total=188000))))
        self.assertFalse(v['checks']['xpMatchesLevel'])
        v = wf.values(wf.unpack(save_file(archive(level=2, xp=500, xp_total=842))))
        self.assertTrue(v['checks']['xpMatchesLevel'])
        self.assertFalse(v['checks']['xpBelowNext'])          # level 2 needs 389 to the next

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'ue4savegame.dpx.sav'
            p.write_bytes(save_file())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(wf.main([str(p)]), 0)
            got = json.loads(out.getvalue())
            self.assertTrue(got['roundTrip'])
            self.assertEqual((got['level'], got['itemsCount']), (66, 2))
            self.assertEqual(wf.read_file(p).archive, archive())


class Endpoint(unittest.TestCase):
    def test_values_endpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            sess = Path(tmp) / 'sessions' / '20261219-120000'
            game = save_folder(sess / 'dec' / 'sdimg_ArchiveSaveFile1', {'ue4savegame.dpx.sav': save_file()})
            share = save_folder(sess / 'dec' / 'sdimg_ShareArchiveSaveFile', {'ue4savegame.dpx.sav':
                                f_len(1, f_len(1, 'x' * 36)) + f_len(2, b'\x08\x01')})
            slots = [app.read_slot('sdimg_ArchiveSaveFile1', game), app.read_slot('sdimg_ShareArchiveSaveFile', share)]
            with patch.dict(app.STATE, {'session': str(sess), 'slots': slots, 'skipped': []}):
                code, _, body = request('GET', '/api/wukong/values?file=sdimg_ArchiveSaveFile1')
                self.assertEqual(code, 200)
                got = json.loads(body)
                self.assertEqual(got['label'], 'ArchiveSaveFile1')
                self.assertEqual(got['values']['will'], 77913)
                self.assertNotIn(NAME, body.decode())
                self.assertNotIn(ACCOUNT, body.decode())
                code, _, body = request('GET', '/api/wukong/values?file=sdimg_ShareArchiveSaveFile')
                self.assertEqual((code, json.loads(body)['error']), (409, 'not_a_game_save'))
                code, _, _ = request('GET', '/api/wukong/values?file=sdimg_Nope')
                self.assertEqual(code, 404)
            # the save on disk is only read
            self.assertEqual((game / 'ue4savegame.dpx.sav').read_bytes(), save_file())

    def test_no_session(self):
        with patch.dict(app.STATE, {'session': None}):
            code, _, _ = request('GET', '/api/wukong/values?file=sdimg_ArchiveSaveFile1')
        self.assertEqual(code, 404)

    def test_downloads_kept_here_without_a_ps5(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            sess = data / 'consoles' / 'AABBCCDDEEFF' / 'sessions'
            new, old = sess / '20261219-120000', sess / '20261201-080000'
            for s in (new, old):
                (s / 'orig').mkdir(parents=True)
            save_folder(new / 'dec' / 'sdimg_ArchiveSaveFile1', {'ue4savegame.dpx.sav': save_file()})
            save_folder(new / 'dec' / 'sdimg_ShareArchiveSaveFile', {'ue4savegame.dpx.sav': b'\x0a\x00'})
            (sess / '20261202-090000').mkdir()                         # no orig/: not a kept download
            (data / 'consoles' / 'AABBCCDDEEFF' / 'console.json').write_text('{"name": "PS5-123"}', 'utf-8')
            with patch.object(app, 'DATA', data), patch.dict(app.STATE, {'session': None, 'console': None}):
                code, _, body = request('GET', '/api/wukong/downloads')
                self.assertEqual(code, 200)
                got = json.loads(body)['downloads']
                self.assertEqual([d['id'] for d in got], ['AABBCCDDEEFF/20261219-120000', 'AABBCCDDEEFF/20261201-080000'])
                self.assertEqual(got[0]['saves'], [{'file': 'sdimg_ArchiveSaveFile1', 'label': 'ArchiveSaveFile1'}])
                self.assertEqual((got[0]['console'], got[1]['saves']), ('PS5-123', []))
                self.assertNotIn(tmp, body.decode())
                code, _, body = request('GET', '/api/wukong/values?file=sdimg_ArchiveSaveFile1&download=AABBCCDDEEFF/20261219-120000')
                self.assertEqual(code, 200)
                got = json.loads(body)
                self.assertEqual((got['values']['level'], got['download']), (66, 'AABBCCDDEEFF/20261219-120000'))
                self.assertNotIn(NAME, body.decode())
                for q in ('file=sdimg_ArchiveSaveFile1&download=AABBCCDDEEFF/20261201-080000',   # not decrypted
                          'file=sdimg_ArchiveSaveFile1&download=AABBCCDDEEFF/20261202-090000',   # not a kept download
                          'file=..%2F..%2Forig&download=AABBCCDDEEFF/20261219-120000',             # not a save name
                          'file=sdimg_ArchiveSaveFile1&download=..%2F..'):
                    self.assertEqual(request('GET', '/api/wukong/values?' + q)[0], 404, q)
            self.assertEqual((new / 'dec' / 'sdimg_ArchiveSaveFile1' / 'ue4savegame.dpx.sav').read_bytes(), save_file())

    def test_page_has_values_view(self):
        js = (ROOT / 'ui-lite' / 'app.js').read_text('utf-8')
        html = (ROOT / 'ui-lite' / 'index.html').read_text('utf-8')
        self.assertIn("'/api/wukong/values?file='", js)
        self.assertIn("'/api/wukong/downloads'", js)
        for id_ in ('s-values', 'values-body', 'values-checks', 'items-body', 's-local', 'local-body'):
            self.assertIn('id="%s"' % id_, html)


@unittest.skipUnless(os.environ.get('WSE_REAL_SAVE'), 'set WSE_REAL_SAVE to a real ue4savegame.dpx.sav')
class RealSave(unittest.TestCase):
    def test_real_save(self):
        raw = Path(os.environ['WSE_REAL_SAVE']).read_bytes()
        save = wf.unpack(raw)
        self.assertEqual(wf.pack(wf.unpack(raw)), raw)
        self.assertTrue(all(wf.values(save)['checks'].values()))


if __name__ == '__main__':
    unittest.main()
