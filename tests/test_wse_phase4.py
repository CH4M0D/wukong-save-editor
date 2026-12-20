# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Phase 4 (docs/WORK_PLAN.md): the editor, no send-back.

- check(): every value in the game's range, only items and pills the save has, level and EXP kept consistent.
- edit(): each field written, read back, and every other byte of the payload and header unchanged; verify() refuses
  anything else.
- The edited copy goes beside the download (wukong-edits/); orig/ and dec/ are never written; each edit is made from
  the save as downloaded, so edits replace each other instead of adding up.
- The endpoints and the page; nothing is sent to the PS5.
- Item names and types (wukongitems): every item named; recipes, key and story items and unknown IDs locked.
The user's real save runs the last test when WSE_REAL_SAVE points at it (never committed)."""
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tests'))

import app                     # noqa: E402
import brand                   # noqa: E402
import wukongedit as we        # noqa: E402
import wukongformat as wf      # noqa: E402
import wukongitems as wi       # noqa: E402
from test_wse_phase2 import request, save_folder                       # noqa: E402
from test_wse_phase3 import archive, f_int, f_len, save_file, NAME     # noqa: E402

DL = 'AABBCCDDEEFF/20261219-120000'


def values(raw=None):
    return wf.values(wf.unpack(raw if raw is not None else save_file()))


def edited(changes, raw=None):
    raw = raw if raw is not None else save_file()
    return we.edit(raw, we.check(values(raw), changes))


class Check(unittest.TestCase):
    def test_refused(self):
        v = values()
        for changes, code in (({'level': 0}, 'out_of_range'), ({'level': 343}, 'out_of_range'),
                              ({'will': -1}, 'out_of_range'), ({'will': 1_000_000_000}, 'out_of_range'),
                              ({'sparks': 10_000}, 'out_of_range'), ({'xp': 6548}, 'out_of_range'),  # level 66 holds 6547
                              ({'level': 342, 'xp': 1}, 'out_of_range'),
                              ({'will': 1.5}, 'bad_value'), ({'sparks': True}, 'bad_value'), ({'level': '70'}, 'bad_value'),
                              ({'items': {'99999': 1}}, 'not_in_save'), ({'statPills': {'1004': 1}}, 'not_in_save'),
                              ({'items': {'2204': 1000}}, 'out_of_range'), ({'statPills': {'1003': 100}}, 'out_of_range'),
                              ({'items': {'x': 1}}, 'bad_value'), ({'items': [1]}, 'bad_value'),
                              ({'items': {'1104': 2}}, 'not_editable'), ({'items': {'1104': 0, '2204': 9}}, 'not_editable'),
                              ({'name': 'x'}, 'bad_request'), ({}, 'no_changes'), ({'will': 77913, 'level': 66}, 'no_changes')):
            with self.assertRaises(we.EditError, msg=changes) as cm:
                we.check(v, changes)
            self.assertEqual(cm.exception.code, code, changes)
        with self.assertRaises(we.EditError):
            we.check(v, 'will=1')

    def test_plan(self):
        v = values()
        self.assertEqual(we.check(v, {'will': 5, 'level': 66, 'sparks': 1}), {'will': 5})   # only what differs
        self.assertEqual(we.check(v, {'level': 70}), {'level': 70, 'xp': 3547, 'xpTotal': wf.level_start_exp(70) + 3547})
        self.assertEqual(we.check(v, {'level': 2})['xp'], 388)              # a lower level holds less: lowered
        self.assertEqual(we.check(v, {'level': 342}), {'level': 342, 'xp': 0, 'xpTotal': wf.level_start_exp(342)})
        self.assertEqual(we.check(v, {'xp': 0}), {'level': 66, 'xp': 0, 'xpTotal': 184997})
        self.assertEqual(we.check(v, {'items': {'2204': 7, '1104': 1}}), {'items': {2204: 7}})
        self.assertEqual(we.check(v, {'statPills': {1003: 9}}), {'statPills': {1003: 9}})

    def test_limits(self):
        self.assertEqual(we.max_xp(66), 6547)
        self.assertEqual(we.max_xp(341), 38620)
        self.assertEqual(we.max_xp(342), 0)
        lim = we.limits()
        self.assertEqual((lim['level'], lim['will'], lim['sparks'], lim['item'], lim['pill']),
                         ([1, 342], [0, 999_999_999], [0, 9_999], [0, 999], [0, 99]))
        self.assertEqual(len(lim['xpToNext']), 341)


class Names(unittest.TestCase):
    def test_names_and_types(self):
        for item, name, cat, ok in ((1104, 'Body-Warming Powder Formula', 'Formulas', False),
                                    (2204, 'Body-Warming Powder', 'Medicines', True),
                                    (3201, 'Licorice', 'Ingredients', True),
                                    (2301, "Guanyin's Willow Leaf", 'Soaks', True),
                                    (6016, 'Millennium Ginseng Seed', 'Seeds', True),      # type from WukongMM's ranges
                                    (3919, 'Thunder Tail', 'Materials', True),
                                    (3144, 'Chubai Spearhead', 'Materials', True),
                                    (2402, 'Incense Trail Talisman', 'Key items', False),
                                    (4021, 'The Spirit of Captain Wise-Voice', 'Other', False),   # quest item
                                    (2001, 'Coconut Wine', 'Other', False),
                                    (1003, 'Celestial Jade Lotus Pill', 'Other', False),         # a stat pill: named only
                                    (99999, 'Item 99999', 'Other', False)):                      # not known: locked
            self.assertEqual((wi.name(item), wi.category(item), wi.editable(item)), (name, cat, ok), item)
        self.assertEqual(wi.info([1104])['1104'], {'name': 'Body-Warming Powder Formula', 'category': 'Formulas',
                                                    'editable': False})

    def test_table(self):
        self.assertLessEqual(wi.EDITABLE, set(wi.CATEGORIES))
        self.assertNotIn('Formulas', wi.EDITABLE)
        self.assertNotIn('Key items', wi.EDITABLE)
        self.assertNotIn('Other', wi.EDITABLE)
        for item, (name, cat) in wi.ITEMS.items():
            self.assertIn(cat, wi.CATEGORIES, item)
            self.assertTrue(isinstance(name, str) and name.strip(), item)
        self.assertGreaterEqual(len(wi.ITEMS), 600)

    def test_a_locked_item_at_its_own_count_is_fine(self):
        self.assertEqual(we.check(values(), {'items': {'1104': 1}, 'will': 1}), {'will': 1})


class Edit(unittest.TestCase):
    def assert_only(self, raw, new):
        """new is raw with only editable leaves changed: header but the checksum, and the stripped payload, the same."""
        old, got = wf.unpack(raw), wf.unpack(new)
        self.assertTrue(got.checksum_ok())
        self.assertEqual([f.raw for f in old.header[1:]], [f.raw for f in got.header[1:]])
        self.assertEqual(we._strip(old.archive), we._strip(got.archive))

    def test_each_field(self):
        raw = save_file()
        for changes, want in (({'will': 123456789}, {'will': 123456789}),
                              ({'level': 80}, {'level': 80, 'xp': 3547, 'xpTotal': wf.level_start_exp(80) + 3547}),
                              ({'xp': 4000}, {'xp': 4000, 'xpTotal': 184997 + 4000}),
                              ({'sparks': 25}, {'sparks': 25})):
            new = edited(changes, raw)
            v = values(new)
            for k, val in want.items():
                self.assertEqual(v[k], val, changes)
            self.assertTrue(all(v['checks'].values()), changes)
            self.assert_only(raw, new)
        v = values(edited({'items': {'2204': 40}, 'statPills': {'1003': 9, '1157': 0}}, raw))
        self.assertEqual(v['items'], [{'id': 1104, 'count': 1, 'stored': 0}, {'id': 2204, 'count': 40, 'stored': 4}])
        self.assertEqual(v['statPills'], [{'id': 1003, 'used': 9}, {'id': 1157, 'used': 0}])   # the record stays
        self.assertEqual(v['spirits'], values(raw)['spirits'])

    def test_zero_is_left_out_like_the_game_does(self):
        new = edited({'sparks': 0, 'will': 0})
        progress = wf.decode(wf.message_at(wf.unpack(new).archive, wf.PROGRESS))
        self.assertIsNone(wf.first(progress, 2))
        self.assertEqual((values(new)['sparks'], values(new)['will']), (0, 0))
        again = edited({'sparks': 3, 'will': 9}, new)            # and put back in field order
        nums = [f.num for f in wf.decode(wf.message_at(wf.unpack(again).archive, wf.PROGRESS))]
        self.assertEqual(nums, sorted(nums))
        self.assertEqual((values(again)['sparks'], values(again)['will']), (3, 9))

    def test_will_added_when_the_save_has_none(self):
        arch = archive()
        bag = wf.message_at(arch, wf.BAG)
        no_money = wf.encode([f for f in wf.decode(bag) if f.num != 1])
        arch = we._edit_at(arch, wf.BAG, lambda fs: fs.__setitem__(slice(None), wf.decode(no_money)))
        raw = save_file(arch)
        self.assertEqual(values(raw)['will'], 0)
        new = edited({'will': 500}, raw)
        self.assertEqual(values(new)['will'], 500)
        self.assertEqual(wf.decode(wf.message_at(wf.unpack(new).archive, wf.BAG))[0].num, 1)   # money first, as the game has it

    def test_odd_bytes_elsewhere_survive(self):
        odd = b'\x08\x80\x00' + f_int(999, 5) + f_len(77, b'\x00\xff')
        raw = save_file(archive(extra=odd))
        new = edited({'will': 1, 'level': 100, 'items': {'2204': 2}}, raw)
        self.assertTrue(wf.unpack(new).archive.endswith(odd))
        self.assert_only(raw, new)

    def test_verify_refuses_anything_else(self):
        raw = save_file()
        plan = we.check(values(raw), {'will': 1})
        new = we.edit(raw, plan)
        with self.assertRaises(we.EditError) as cm:                       # the plan said one thing, the file has another
            we.verify(raw, new, we.check(values(raw), {'will': 2}))
        self.assertEqual(cm.exception.code, 'verify_failed')
        save = wf.unpack(new)                                               # a byte outside the edit, checksum made right
        save.archive = save.archive.replace(f_len(5, b'\x01'), f_len(5, b'\x02'))
        with self.assertRaises(we.EditError) as cm:
            we.verify(raw, wf.pack(save), plan)
        self.assertEqual((cm.exception.code, cm.exception.field), ('verify_failed', 'untouched data'))
        bad = bytearray(new)
        bad[-1] ^= 1                                                        # the checksum no longer matches
        with self.assertRaises(we.EditError):
            we.verify(raw, bytes(bad), plan)

    def test_source_with_a_bad_checksum_is_not_edited(self):
        raw = save_file(md5='0' * 32)
        with self.assertRaises(we.EditError) as cm:
            we.edit(raw, we.check(values(raw), {'will': 1}))
        self.assertEqual(cm.exception.code, 'bad_source')

    def test_private_parts_untouched(self):
        new = edited({'level': 70})
        self.assertIn(NAME.encode(), wf.unpack(new).archive)               # kept in the file, as the game wrote it


class Storage(unittest.TestCase):
    def test_copy_beside_the_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = we.edits_folder(tmp, 'sdimg_ArchiveSaveFile1')
            self.assertEqual(folder, Path(tmp) / 'wukong-edits' / 'sdimg_ArchiveSaveFile1')
            raw = save_file()
            new = edited({'will': 7}, raw)
            meta = we.save_edited(folder, raw, new, we.check(values(raw), {'will': 7}), '0.1.0')
            self.assertEqual(meta['changes'], {'will': 7})
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ['edits.json', 'ue4savegame.dpx.sav'])
            data, got = we.load_edited(folder, raw)
            self.assertEqual((data, got['madeAt']), (new, meta['madeAt']))
            self.assertEqual(we.load_edited(folder, save_file(archive(will=1))), (None, None))   # another source
            we.remove_edited(folder)
            self.assertFalse(folder.exists())
            self.assertEqual(we.load_edited(folder, raw), (None, None))

    def test_export_zip(self):
        raw = save_file()
        new = edited({'will': 7}, raw)
        with zipfile.ZipFile(io.BytesIO(we.export_zip('ArchiveSaveFile1', raw, new, {'changes': {'will': 7}}))) as z:
            self.assertEqual(sorted(z.namelist()), ['ArchiveSaveFile1/README.txt', 'ArchiveSaveFile1/edited/ue4savegame.dpx.sav',
                                                    'ArchiveSaveFile1/edits.json', 'ArchiveSaveFile1/original/ue4savegame.dpx.sav'])
            self.assertEqual(z.read('ArchiveSaveFile1/edited/ue4savegame.dpx.sav'), new)
            self.assertEqual(z.read('ArchiveSaveFile1/original/ue4savegame.dpx.sav'), raw)


class Endpoints(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        data = Path(self.tmp.name)
        self.sess = data / 'consoles' / 'AABBCCDDEEFF' / 'sessions' / '20261219-120000'
        (self.sess / 'orig').mkdir(parents=True)
        (self.sess / 'orig' / 'sdimg_ArchiveSaveFile1').write_bytes(b'encrypted image')
        self.dec = save_folder(self.sess / 'dec' / 'sdimg_ArchiveSaveFile1', {'ue4savegame.dpx.sav': save_file()})
        self.patches = [patch.object(app, 'DATA', data), patch.dict(app.STATE, {'session': None, 'console': None})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def post(self, path, body):
        code, _, answer = request('POST', path, body)
        return code, json.loads(answer)

    def test_edit_view_export_reset(self):
        code, got = self.post('/api/wukong/edit', {'file': 'sdimg_ArchiveSaveFile1', 'download': DL,
                                                   'changes': {'will': 999, 'level': 67, 'statPills': {'1003': 5}}})
        self.assertEqual(code, 200, got)
        self.assertEqual((got['values']['will'], got['edited']['values']['will']), (77913, 999))
        self.assertEqual(got['edited']['values']['level'], 67)
        self.assertEqual(got['edited']['changes']['statPills'], {'1003': 5})
        self.assertNotIn(NAME, json.dumps(got))
        # the download is never written: the decrypted save and the original image are as they were
        self.assertEqual((self.dec / 'ue4savegame.dpx.sav').read_bytes(), save_file())
        self.assertEqual((self.sess / 'orig' / 'sdimg_ArchiveSaveFile1').read_bytes(), b'encrypted image')
        edited_file = self.sess / 'wukong-edits' / 'sdimg_ArchiveSaveFile1' / 'ue4savegame.dpx.sav'
        self.assertEqual(values(edited_file.read_bytes())['will'], 999)
        code, _, body = request('GET', '/api/wukong/values?file=sdimg_ArchiveSaveFile1&download=' + DL)
        self.assertEqual(json.loads(body)['edited']['values']['will'], 999)
        self.assertEqual(json.loads(body)['statPillInfo']['1003'], {'stat': 'Max Health', 'each': 60})
        info = json.loads(body)['itemInfo']                  # every item and stat pill in the save, named
        self.assertEqual(sorted(info), ['1003', '1104', '1157', '2204'])
        self.assertEqual(info['2204'], {'name': 'Body-Warming Powder', 'category': 'Medicines', 'editable': True})
        self.assertEqual(info['1003']['name'], 'Celestial Jade Lotus Pill')
        self.assertEqual(json.loads(body)['categories'], wi.CATEGORIES)
        # the next edit is made from the downloaded save again: Will goes back, sparks change
        code, got = self.post('/api/wukong/edit', {'file': 'sdimg_ArchiveSaveFile1', 'download': DL, 'changes': {'sparks': 4}})
        self.assertEqual((got['edited']['values']['will'], got['edited']['values']['sparks']), (77913, 4))
        code, head, body = request('GET', '/api/wukong/edit/export?file=sdimg_ArchiveSaveFile1&download=' + DL)
        self.assertEqual(code, 200)
        self.assertIn('wukong-ArchiveSaveFile1-edited-20261219-120000.zip', head)
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            self.assertEqual(z.read('ArchiveSaveFile1/original/ue4savegame.dpx.sav'), save_file())
        code, got = self.post('/api/wukong/edit/reset', {'file': 'sdimg_ArchiveSaveFile1', 'download': DL})
        self.assertEqual((code, got['edited']), (200, None))
        self.assertFalse(edited_file.exists())
        code, _, _ = request('GET', '/api/wukong/edit/export?file=sdimg_ArchiveSaveFile1&download=' + DL)
        self.assertEqual(code, 404)

    def test_refusals(self):
        for body, code_word in (({'file': 'sdimg_ArchiveSaveFile1', 'download': DL, 'changes': {'level': 400}}, 'out_of_range'),
                                ({'file': 'sdimg_ArchiveSaveFile1', 'download': DL, 'changes': {}}, 'no_changes'),
                                ({'file': 'sdimg_ArchiveSaveFile1', 'download': DL, 'changes': {'items': {'5': 1}}}, 'not_in_save'),
                                ({'file': 'sdimg_ArchiveSaveFile1', 'download': DL, 'changes': {'items': {'1104': 3}}}, 'not_editable'),
                                ({'file': '../orig', 'download': DL, 'changes': {'will': 1}}, 'no_slot'),
                                ({'file': 'sdimg_ArchiveSaveFile1', 'download': 'AABBCCDDEEFF/20000101-000000', 'changes': {'will': 1}}, 'no_slot'),
                                ({'file': 'sdimg_ArchiveSaveFile1', 'changes': {'will': 1}}, 'no_slot')):     # no download open
            code, got = self.post('/api/wukong/edit', body)
            self.assertGreaterEqual(code, 400, body)
            self.assertEqual(got['error'], code_word, body)
        self.assertFalse((self.sess / 'wukong-edits').exists())

    def test_edits_send_nothing(self):
        self.post('/api/wukong/edit', {'file': 'sdimg_ArchiveSaveFile1', 'download': DL, 'changes': {'will': 5}})
        self.assertNotEqual(app.JOB.get('kind'), 'upload')          # an edit starts no send
        with patch.object(brand, 'SEND_TO_PS5', False):
            code, got = self.post('/api/upload', {})
        self.assertEqual(got['error'], 'send_disabled')

    def test_page_has_the_editor(self):
        js = (ROOT / 'ui-lite' / 'app.js').read_text('utf-8')
        html = (ROOT / 'ui-lite' / 'index.html').read_text('utf-8')
        for word in ("'/api/wukong/edit'", "'/api/wukong/edit/reset'", "'/api/wukong/edit/export?file='"):
            self.assertIn(word, js)
        for id_ in ('btn-edit-save', 'btn-edit-reset', 'edit-export', 'pills-body', 'items-body', 'edit-status'):
            self.assertIn('id="%s"' % id_, html)
        for word in ('r.itemInfo', 'r.categories', 'not_editable', "'locked'"):      # names shown, locked rows locked
            self.assertIn(word, js)
        self.assertNotIn('names come later', js)
        self.assertIn('nothing is sent to your PS5', html)


@unittest.skipUnless(os.environ.get('WSE_REAL_SAVE'), 'set WSE_REAL_SAVE to a real ue4savegame.dpx.sav')
class RealSave(unittest.TestCase):
    def test_real_save_edits(self):
        raw = Path(os.environ['WSE_REAL_SAVE']).read_bytes()
        v = values(raw)
        item = next(x for x in v['items'] if wi.editable(x['id']))
        self.assertTrue(all(wi.name(x['id']) for x in v['items']))
        for changes in ({'will': 500000}, {'level': 80, 'sparks': 20},
                        {'statPills': {str(p['id']): p['used'] + 1 for p in v['statPills']}},
                        {'items': {str(item['id']): item['count'] + 1}}, {'level': 342, 'will': 0, 'sparks': 0}):
            new = edited(changes, raw)                       # edit() runs verify() on it
            self.assertTrue(all(values(new)['checks'].values()), changes)


if __name__ == '__main__':
    unittest.main()
