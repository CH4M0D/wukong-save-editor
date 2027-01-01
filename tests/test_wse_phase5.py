# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Phase 5 (docs/WORK_PLAN.md): a save's progress put into another slot, and the transfer checked before it is sent.

- transplant(): slot 1's save (edited or not) becomes slot 2's file: payload byte for byte, header the same but for the
  checksum and slot 2's own ID; refused for another account's save, a bad checksum, or a slot with more play time.
- check_transfer(): every image that isn't meant to change goes back byte for byte as downloaded; the changed one is a
  PS5 save image of the same size, different from the download.
- The endpoints: the copy goes into the slot's edited folder (mod/, upstream's layout), marked to be encrypted; dec/,
  orig/ and the slot copied from are never written, and the copy sends nothing (a send is the player's own click).
The user's real save runs the last test when WSE_REAL_SAVE points at it (never committed)."""
import hashlib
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

import app                     # noqa: E402
import brand                   # noqa: E402
import wukongformat as wf      # noqa: E402
import wukongsend as ws        # noqa: E402
import wukongsave              # noqa: E402
from test_wse_phase2 import request, save_folder                       # noqa: E402
from test_wse_phase3 import archive, save_file, NAME, ACCOUNT          # noqa: E402

UID1 = b'11111111-2222-4333-8444-555555555555'
UID2 = b'22222222-3333-4444-8555-666666666666'
USER, TITLE = 'aabbccdd', 'PPSA23226'
S1, S2, SHARE = 'sdimg_ArchiveSaveFile1', 'sdimg_ArchiveSaveFile2', 'sdimg_ShareArchiveSaveFile'


def new_game(seconds=60.0, md5=None):
    """A save like the one a New Game autosaves: level 1, little played, its own slot ID."""
    arch = archive(level=1, will=0, xp=0, xp_total=0, sparks=0).replace(struct.pack('<f', 176840.0), struct.pack('<f', seconds))
    return save_file(arch, md5=md5).replace(UID1, UID2)


def header(raw):
    return {f.num: f.value for f in wf.unpack(raw).header}


def image(seed, blocks=2):
    """A fake encrypted PS5 save image: the PFS magic at 0x08, whole 64 KiB blocks."""
    body = hashlib.sha256(bytes([seed])).digest() * (blocks * ws.PFS_BLOCK // 32)
    return body[:8] + wukongsave.PFS_MAGIC + body[12:]


class Transplant(unittest.TestCase):
    def test_progress_goes_in_with_the_slots_own_id(self):
        out, info = ws.transplant(save_file(), new_game())
        got, src = wf.unpack(out), wf.unpack(save_file())
        self.assertTrue(got.checksum_ok())
        self.assertEqual(bytes(got.archive), bytes(src.archive))
        h, hs = header(out), header(save_file())
        self.assertEqual(h[wf.H_UID], UID2)                          # slot 2 keeps its own ID
        for num in hs:
            if num not in (wf.H_UID, wf.H_MD5):
                self.assertEqual(h[num], hs[num], num)
        self.assertEqual((info['from']['level'], info['replaces']['level'], info['slotIdKept']), (66, 1, True))
        self.assertEqual(info['sha256'], hashlib.sha256(out).hexdigest())
        self.assertNotIn(NAME, json.dumps(info))
        self.assertNotIn(ACCOUNT, json.dumps(info))

    def test_without_keeping_the_id_it_is_slot_1_byte_for_byte(self):
        out, info = ws.transplant(save_file(), new_game(), keep_slot_id=False)
        self.assertEqual(out, save_file())
        self.assertFalse(info['slotIdKept'])

    def test_edited_copy_goes_in(self):
        import wukongedit as we
        raw = save_file()
        edited = we.edit(raw, we.check(wf.values(wf.unpack(raw)), {'will': 500000, 'level': 70}))
        out, info = ws.transplant(edited, new_game())
        self.assertEqual((wf.values(wf.unpack(out))['will'], info['from']['level']), (500000, 70))

    def test_refused(self):
        other = save_file().replace(ACCOUNT.encode(), b'9' * len(ACCOUNT))
        bad = save_file(md5='0' * 32)
        share = (b'\x0a\x4a\x0a\x24' + UID1 + b'\x12\x20' + b'a' * 32 + b'\x18\x01' + b'\x12\x02\x00\x00')
        for src, dst, code in ((other, new_game(), 'other_account'),
                               (new_game(), save_file(), 'target_has_more_progress'),   # never over the real save
                               (save_file(), save_file().replace(UID1, UID2), 'target_has_more_progress'),   # nor the same
                               (bad, new_game(), 'bad_source'),
                               (save_file(), new_game(md5='0' * 32), 'bad_target'),
                               (share, new_game(), 'not_a_game_save')):
            with self.assertRaises(ws.SendError) as e:
                ws.transplant(src, dst)
            self.assertEqual(e.exception.code, code)

    def test_verify_refuses_anything_else(self):
        out, _ = ws.transplant(save_file(), new_game())
        ws.verify(save_file(), new_game(), out, True)
        for wrong in (save_file(), new_game(),
                      save_file(archive(will=1)).replace(UID1, UID2)):
            with self.assertRaises(ws.SendError):
                ws.verify(save_file(), new_game(), wrong, True)


class Transfer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig, self.lib = Path(self.tmp.name) / 'orig', Path(self.tmp.name) / 'lib'
        self.orig.mkdir(); self.lib.mkdir()
        for i, name in enumerate((S1, S2, SHARE, 'sdimg_sce_bu_' + S1[6:])):
            (self.orig / name).write_bytes(image(i))
            (self.lib / name).write_bytes(image(i))

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_as_downloaded(self):
        r = ws.check_transfer(self.orig, self.lib, set())
        self.assertTrue(r['ok'], r)
        self.assertEqual({i['status'] for i in r['images']}, {'unchanged'})

    def test_waiting_then_encrypted(self):
        r = ws.check_transfer(self.orig, self.lib, {S2}, {S2})
        self.assertFalse(r['ok'])
        self.assertEqual((r['problems'], r['waiting']), ([], [S2]))
        (self.lib / S2).write_bytes(image(9))
        r = ws.check_transfer(self.orig, self.lib, {S2})
        self.assertTrue(r['ok'], r)
        self.assertEqual({i['name']: i['status'] for i in r['images']}[S2], 'changed')

    def test_problems(self):
        (self.lib / S1).write_bytes(image(9))                        # the real save would not go back as it was
        r = ws.check_transfer(self.orig, self.lib, {S2})            # and slot 2 is still the download
        self.assertFalse(r['ok'])
        self.assertEqual(len(r['problems']), 2, r['problems'])
        (self.lib / S1).write_bytes(image(0))
        (self.lib / S2).write_bytes(b'\x00' * ws.PFS_BLOCK * 2)    # not a save image
        self.assertFalse(ws.check_transfer(self.orig, self.lib, {S2})['ok'])
        (self.lib / S2).unlink()
        self.assertIn('missing', ws.check_transfer(self.orig, self.lib, {S2})['problems'][0])

    def test_size_is_a_warning(self):
        (self.lib / S2).write_bytes(image(9, blocks=3))
        r = ws.check_transfer(self.orig, self.lib, {S2})
        self.assertTrue(r['ok'], r)
        self.assertEqual(len(r['warnings']), 1)


class Endpoints(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        data = Path(self.tmp.name)
        self.sess = data / 'consoles' / 'AABBCCDDEEFF' / 'sessions' / '20261219-120000'
        self.libdir = self.sess / 'lib' / 'Saves' / USER / TITLE
        (self.sess / 'orig').mkdir(parents=True)
        self.libdir.mkdir(parents=True)
        for i, name in enumerate((S1, S2)):
            (self.sess / 'orig' / name).write_bytes(image(i))
            (self.libdir / name).write_bytes(image(i))
        self.dec1 = save_folder(self.sess / 'dec' / S1, {'ue4savegame.dpx.sav': save_file()})
        self.dec2 = save_folder(self.sess / 'dec' / S2, {'ue4savegame.dpx.sav': new_game()})
        slots = [app.read_slot(n, self.sess / 'dec' / n) for n in (S1, S2)]
        self.patches = [patch.object(app, 'DATA', data),
                        patch.dict(app.STATE, {'session': str(self.sess), 'console': None, 'localEdit': None,
                                               'user': {'id': USER, 'name': 'tester'}, 'title': TITLE, 'slots': slots,
                                               'readyToUpload': False})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def post(self, path, body):
        code, _, answer = request('POST', path, body)
        return code, json.loads(answer)

    def check(self):
        code, _, answer = request('GET', '/api/wukong/send-check')
        self.assertEqual(code, 200, answer)
        return json.loads(answer)

    def test_copy_edited_progress_into_slot_2(self):
        before = self.check()
        self.assertTrue(before['ok'])
        self.assertEqual([s['file'] for s in before['saves']], [S1, S2])
        self.assertTrue(before['sendEnabled'])
        code, got = self.post('/api/wukong/edit', {'file': S1, 'changes': {'will': 123456}})
        self.assertEqual(code, 200, got)
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S2})
        self.assertEqual(code, 200, got)
        mod = self.sess / 'mod' / S2
        new = (mod / 'ue4savegame.dpx.sav').read_bytes()
        self.assertEqual(wf.values(wf.unpack(new))['will'], 123456)
        self.assertEqual(header(new)[wf.H_UID], UID2)
        self.assertTrue((mod / 'sce_sys' / 'param.sfo').is_file())             # slot 2's own folder around it
        self.assertTrue(app.encrypt_pending_path(self.sess, S2).is_file())
        self.assertFalse((self.sess / 'mod' / S1).exists())                    # slot 1 is never put up to be encrypted
        # nothing downloaded is written: dec/ and orig/ are as they were
        self.assertEqual((self.dec1 / 'ue4savegame.dpx.sav').read_bytes(), save_file())
        self.assertEqual((self.dec2 / 'ue4savegame.dpx.sav').read_bytes(), new_game())
        self.assertEqual([(self.sess / 'orig' / n).read_bytes() for n in (S1, S2)], [image(0), image(1)])
        self.assertEqual((got['waiting'], got['problems'], got['ok']), ([S2], [], False))
        self.assertEqual(got['copies'][0]['fromFile'], S1)
        self.assertTrue(got['copies'][0]['edited'])
        self.assertNotIn(NAME, json.dumps(got))
        self.assertTrue(app.STATE['readyToUpload'])
        applied, changes = app.saved_edits(self.sess, S2)                     # kept for a restart, as upstream's edits are
        self.assertEqual(applied[app.WUKONG_COPY]['toFile'], S2)
        self.assertIn('ArchiveSaveFile1', changes[0]['label'])
        # once encrypted (send-prep puts the new image in the transfer), the check passes: slot 1 still as downloaded
        app.encrypt_pending_path(self.sess, S2).unlink()
        (self.libdir / S2).write_bytes(image(7))
        after = self.check()
        self.assertTrue(after['ok'], after)
        self.assertEqual({i['name']: i['status'] for i in after['images']}, {S1: 'unchanged', S2: 'changed'})

    def test_unedited_copy(self):
        self.post('/api/wukong/edit', {'file': S1, 'changes': {'will': 5}})
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S2, 'edited': False, 'keepSlotId': False})
        self.assertEqual(code, 200, got)
        self.assertEqual((self.sess / 'mod' / S2 / 'ue4savegame.dpx.sav').read_bytes(), save_file())
        self.assertFalse(got['copies'][0]['edited'])

    def test_refusals(self):
        for body, word in (({'from': S1, 'to': S1}, 'no_edited_copy'),       # any slot, but only with its edits
                           ({'from': S1, 'to': SHARE}, 'bad_slot'),
                           ({'from': '../x', 'to': S2}, 'bad_slot'),
                           ({'from': S1, 'to': 'sdimg_ArchiveSaveFile3'}, 'no_slot'),
                           ({'from': S2, 'to': S1}, 'target_has_more_progress')):
            code, got = self.post('/api/wukong/copy-to-slot', body)
            self.assertGreaterEqual(code, 400, body)
            self.assertEqual(got['error'], word, body)
        self.assertFalse((self.sess / 'mod').exists())
        with patch.dict(app.STATE, {'session': None}):
            code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S2})
            self.assertEqual(got['error'], 'no_session')
            code, _, _ = request('GET', '/api/wukong/send-check')
            self.assertEqual(code, 409)
        with patch.dict(app.JOB, {'status': 'running'}):
            code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S2})
            self.assertEqual(got['error'], 'busy')

    def test_a_known_spare_may_have_more_play_time(self):
        # slot 2 was copied into in an earlier download and played since: more play time than slot 1 now
        played = save_file(archive().replace(struct.pack('<f', 176840.0), struct.pack('<f', 180000.0))).replace(UID1, UID2)
        (self.dec2 / 'ue4savegame.dpx.sav').write_bytes(played)
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S2})
        self.assertEqual(got['error'], 'target_has_more_progress')         # not known as a spare yet
        earlier = self.sess.parent / '20261219-110000' / 'mod'
        earlier.mkdir(parents=True)
        (earlier / (S2 + '.edits.json')).write_text(json.dumps({app.WUKONG_COPY: {'toFile': S2, 'fromFile': S1}}))
        (earlier / (S1 + '.edits.json')).write_text(json.dumps({app.WUKONG_COPY: {'toFile': S2}}))   # names another file
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S2})
        self.assertEqual(code, 200, got)
        self.assertTrue(got['copies'][0]['knownSpare'])
        self.assertEqual(app.wukong_spares(self.sess), ({S2}, {S1}))
        # slot 2 now has more play time than slot 1, but slot 1 was copied from: the real save, never written over
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S2, 'to': S1})
        self.assertEqual(got['error'], 'protected_save')

    def test_a_spares_own_edits_back_into_it(self):
        # slot 2 was copied into before (an earlier download) and played on since; the player edits slot 2 itself
        played = save_file(archive().replace(struct.pack('<f', 176840.0), struct.pack('<f', 180000.0))).replace(UID1, UID2)
        (self.dec2 / 'ue4savegame.dpx.sav').write_bytes(played)
        earlier = self.sess.parent / '20261219-110000' / 'mod'
        earlier.mkdir(parents=True)
        (earlier / (S2 + '.edits.json')).write_text(json.dumps({app.WUKONG_COPY: {'toFile': S2, 'fromFile': S1}}))
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S2, 'to': S2})
        self.assertEqual(got['error'], 'no_edited_copy')                     # nothing to send back yet
        code, got = self.post('/api/wukong/edit', {'file': S2, 'changes': {'will': 4242, 'sparks': 50}})
        self.assertEqual(code, 200, got)
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S2, 'to': S2, 'edited': False})
        self.assertEqual(got['error'], 'no_edited_copy')                     # as downloaded into itself: nothing to do
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S2, 'to': S2})
        self.assertEqual(code, 200, got)
        new = (self.sess / 'mod' / S2 / 'ue4savegame.dpx.sav').read_bytes()
        v = wf.values(wf.unpack(new))
        self.assertEqual((v['will'], v['sparks'], v['playSeconds']), (4242, 50, 180000))   # its own play time kept
        self.assertEqual(ws._field(wf.unpack(new), wf.H_UID), UID2)                       # its own slot ID
        self.assertTrue(wf.unpack(new).checksum_ok())
        self.assertEqual(got['copies'][0]['fromFile'], S2)
        self.assertEqual(got['copies'][0]['toFile'], S2)
        self.assertEqual(app.wukong_spares(self.sess), ({S2}, {S1}))       # still a spare, not a source
        # slot 1 goes back exactly as downloaded
        self.assertEqual({i['name']: i['status'] for i in got['images']}[S1], 'unchanged')

    def test_any_slots_own_edits_back_into_it(self):
        # no record of a spare (the earlier downloads are gone), and slot 1 is even a save copied from before:
        # its own edits still go back into it (user, 26 Dec 2026); only another slot's progress over it is refused
        earlier = self.sess.parent / '20261219-110000' / 'mod'
        earlier.mkdir(parents=True)
        (earlier / (S2 + '.edits.json')).write_text(json.dumps({app.WUKONG_COPY: {'toFile': S2, 'fromFile': S1}}))
        self.assertEqual(app.wukong_spares(self.sess), ({S2}, {S1}))
        code, got = self.post('/api/wukong/edit', {'file': S1, 'changes': {'will': 777, 'sparks': 12}})
        self.assertEqual(code, 200, got)
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S1})
        self.assertEqual(code, 200, got)
        new = (self.sess / 'mod' / S1 / 'ue4savegame.dpx.sav').read_bytes()
        v = wf.values(wf.unpack(new))
        self.assertEqual((v['will'], v['sparks']), (777, 12))
        self.assertEqual(ws._field(wf.unpack(new), wf.H_UID), UID1)                       # its own slot ID
        self.assertTrue(wf.unpack(new).checksum_ok())
        self.assertEqual({i['name']: i['status'] for i in got['images']}[S2], 'unchanged')
        self.assertEqual((self.dec1 / 'ue4savegame.dpx.sav').read_bytes(), save_file())   # the download: untouched

    def test_the_only_save_can_take_its_own_edits(self):
        # a download with one game save: no other slot to put it into
        import shutil
        shutil.rmtree(self.sess / 'dec' / S2)
        (self.sess / 'orig' / S2).unlink()
        (self.libdir / S2).unlink()
        app.STATE['slots'] = [x for x in app.STATE['slots'] if x['file'] == S1]
        code, got = self.post('/api/wukong/edit', {'file': S1, 'changes': {'will': 5}})
        self.assertEqual(code, 200, got)
        code, got = self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S1})
        self.assertEqual(code, 200, got)
        self.assertEqual(wf.values(wf.unpack((self.sess / 'mod' / S1 / 'ue4savegame.dpx.sav').read_bytes()))['will'], 5)

    def test_copy_sends_nothing(self):
        self.post('/api/wukong/copy-to-slot', {'from': S1, 'to': S2})
        self.assertNotEqual(app.JOB.get('kind'), 'upload')          # the copy starts no send
        with patch.object(brand, 'SEND_TO_PS5', False):
            code, got = self.post('/api/upload', {})
        self.assertEqual(got['error'], 'send_disabled')

    def test_page_says_every_send_problem_plainly(self):
        # 1 Jan 2027: a send that failed showed "Problem: upload_unconfirmed", and GarlicSaves' rate limit showed no time
        import re
        js = (ROOT / 'ui-lite' / 'app.js').read_text('utf-8')
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        upload = src[src.index('\ndef job_upload'):src.index('\ndef same_subnet')]
        errors = js[js.index('  const ERRORS = {'):js.index('  const KIND = {')]
        generic = {'cancelled', 'tool_failed', 'adapter_query_failed'}      # the log says what happened
        for code in set(re.findall(r"Fail\('([a-z_0-9]+)'", upload)) - generic:
            self.assertRegex(errors, r'\n    %s: ' % code, code)
        hints = set(re.findall(r"hint_code = '([a-z_0-9]+)'", upload)) | set(re.findall(r"'code': '([a-z_0-9]+)'", upload))
        for code in hints:
            self.assertRegex(errors, r'\n    %s: ' % code, code)
        for code in ('key_service_busy', 'send_keys_late', 'key_rate_limited'):       # with the time to try again
            self.assertRegex(errors, r"\n    %s: '[^\n]*\{until\}" % code, code)
        self.assertIn("api('/api/key-check')", js)                  # GarlicSaves asked before the PS5 step
        self.assertIn('/api/key-check', app.WUKONG_API)
        self.assertNotIn('GTA VI', errors)
        # the engine's log line for a PS5 that still has the game's saves names Wukong in this build
        self.assertIn('\'a GTA VI save\' if brand.GAME != \'wukong\' else "Black Myth: Wukong\'s saved data"', upload)

    def test_page_has_the_send_steps(self):
        js = (ROOT / 'ui-lite' / 'app.js').read_text('utf-8')
        html = (ROOT / 'ui-lite' / 'index.html').read_text('utf-8')
        for word in ("'/api/wukong/copy-to-slot'", "'/api/wukong/send-check'", "'/api/send-prep'", "'/api/restore'"):
            self.assertIn(word, js)
        for id_ in ('s-send', 'copy-from', 'copy-to', 'btn-copy', 'btn-prep', 'btn-undo-copy', 'send-images', 'btn-send',
                    'send-steps'):
            self.assertIn('id="%s"' % id_, html)
        # what the first send-backs taught (20 Dec 2026): User data only, never the PS5's power button, delete first
        for words in ('User data', 'Console Settings', 'power button', 'Console Storage', 'Auto-Sync'):
            self.assertIn(words, html)


@unittest.skipUnless(os.environ.get('WSE_REAL_SAVE'), 'set WSE_REAL_SAVE to a real ue4savegame.dpx.sav')
class RealSave(unittest.TestCase):
    def test_real_save_into_a_new_game_slot(self):
        raw = Path(os.environ['WSE_REAL_SAVE']).read_bytes()
        target = save_file(archive(level=1).replace(struct.pack('<f', 176840.0), struct.pack('<f', 1.0)))
        target_save = wf.unpack(target)
        real = wf.unpack(raw)
        for num in (wf.H_ACCOUNT, wf.H_SHARED_UID):             # the fake slot made the same account's, in memory only
            wf.first(target_save.header, num, wf.LEN).set(bytes(wf.first(real.header, num, wf.LEN).value))
        target = wf.pack(target_save)
        out, info = ws.transplant(raw, target)
        self.assertEqual(bytes(wf.unpack(out).archive), bytes(real.archive))
        self.assertEqual(ws.transplant(raw, target, keep_slot_id=False)[0], raw)
        self.assertGreater(info['from']['level'], 1)


if __name__ == '__main__':
    unittest.main()
