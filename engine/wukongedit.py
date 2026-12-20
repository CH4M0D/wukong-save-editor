# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Black Myth: Wukong save edits (Phase 4 of docs/WORK_PLAN.md): level, EXP, sparks, Will, item counts and stat pills
used, written to an edited copy. Nothing here sends anything anywhere, and the downloaded save is never changed.

    changes = {'level': 70, 'xp': 0, 'sparks': 5, 'will': 200000, 'items': {2001: 10}, 'statPills': {1003: 4}}
    plan = check(values, changes)      # refuses what is out of range (EditError), normalises the rest
    edited = edit(raw, plan)           # the new file's bytes, checked by verify() before it is returned

Every change is a leaf: no record is added or removed, and every other byte of the payload stays as it was (verify()
proves it on each write by comparing both payloads with the editable leaves taken out). The checksum is recomputed
(wukongformat.pack). Health, stamina and mana aren't stored: the game works them out from the level and the stat pills
used, so those are what change them.

Limits (docs/wukong-save-format.md, "Rules for the editor"): level 1..342; EXP in the level below what the next level
needs (the game lowers it otherwise); total EXP kept equal to the EXP to reach the level plus the EXP in it; Will up to
999,999,999 (the shop reads it as an int32); sparks up to 9,999; item counts up to 999, and only for items the save
already has and whose type can be changed (wukongitems.EDITABLE: not recipes, key and story items, or unknown IDs); stat pills up to 99 used, and only pill types the save already has (adding a new type is untested)."""
import hashlib
import json
import os
import threading
import time
import zipfile
import io
from pathlib import Path

import wukongformat as wf
import wukongitems
from wukongformat import BAG, BASE, LEN, MONEY_WILL, PROGRESS, VARINT

MAX_WILL = 999_999_999
MAX_SPARKS = 9_999
MAX_ITEM = 999
MAX_PILL = 99
MAX_CHANGES = 2000                  # a request changing more than this isn't the page's

# Stat pills (bag field 4): id -> (stat, amount per pill), measured in the game by ltkien0105 (bmw-item-catalog.js at
# commit a24bb6a, MIT licence; notice in engine/wukongformat.py). None: several stats, amount not measured.
STAT_PILLS = {
    1003: ('Max Health', 60), 1004: ('Max Mana', 20), 1005: ('Max Stamina', 20),
    1156: ('Max Stamina', 10), 1157: ('Max Mana', 10), 1158: ('Max Health', 15),
    1159: ('Defense', 5), 1160: ('Stamina recovery rate', 3),
    1161: ('Chill Resistance', 2), 1162: ('Poison Resistance', 2), 1163: ('Burn Resistance', 2),
    1164: ('Shock Resistance', 2), 1169: ('Multiple attributes', None),
}

EDITS_DIR = 'wukong-edits'          # <download>/wukong-edits/<save image name>/: the edited copy, never orig/ or dec/
EDITED_NAME = 'ue4savegame.dpx.sav'
META_NAME = 'edits.json'
_WRITE = threading.Lock()


class EditError(ValueError):
    """An edit refused before anything is written: code for the page, field it is about."""
    def __init__(self, code, field='', detail=''):
        super().__init__('%s %s %s' % (code, field, detail))
        self.code, self.field, self.detail = code, field, detail


def max_xp(level):
    """The most EXP a level can hold: one below what the next level needs; 0 at the highest level."""
    return wf.EXP_TO_NEXT[level - 1] - 1 if 1 <= level < wf.MAX_LEVEL else 0


def limits():
    return {'level': [1, wf.MAX_LEVEL], 'will': [0, MAX_WILL], 'sparks': [0, MAX_SPARKS], 'item': [0, MAX_ITEM],
            'pill': [0, MAX_PILL], 'xpToNext': list(wf.EXP_TO_NEXT)}


def _int(value, field, low, high):
    if isinstance(value, bool) or not isinstance(value, int):
        raise EditError('bad_value', field, 'not a whole number')
    if not low <= value <= high:
        raise EditError('out_of_range', field, '%d is outside %d..%d' % (value, low, high))
    return value


def _ids(value, field, have, high):
    """{id: count} for records the save already has, as ints. JSON keys arrive as strings."""
    if not isinstance(value, dict):
        raise EditError('bad_value', field, 'not a list of IDs')
    out = {}
    for k, v in value.items():
        try:
            rid = int(k)
        except (TypeError, ValueError):
            raise EditError('bad_value', field, 'ID %r' % (k,))
        if rid not in have:
            raise EditError('not_in_save', field, 'ID %d' % rid)
        out[rid] = _int(v, '%s %d' % (field, rid), 0, high)
    return out


def check(values, changes):
    """The plan to write, from the save's values (wukongformat.values) and the page's changes: only what differs,
    every value in range, level and EXP made consistent. Raises EditError, or ('no_changes') when nothing differs."""
    if not isinstance(changes, dict):
        raise EditError('bad_request')
    unknown = set(changes) - {'level', 'xp', 'sparks', 'will', 'items', 'statPills'}
    if unknown:
        raise EditError('bad_request', ', '.join(sorted(unknown)))
    if sum(len(v) for v in changes.values() if isinstance(v, dict)) > MAX_CHANGES:
        raise EditError('bad_request', 'too many changes')
    plan = {}
    level = values['level']
    if 'level' in changes:
        level = _int(changes['level'], 'level', 1, wf.MAX_LEVEL)
    if not 1 <= level <= wf.MAX_LEVEL:                     # a save the game itself wrote never has this
        raise EditError('out_of_range', 'level', 'the save\'s level %d is outside 1..%d' % (level, wf.MAX_LEVEL))
    xp = values['xp']
    if 'xp' in changes:
        xp = _int(changes['xp'], 'xp', 0, max_xp(level))
    else:
        xp = min(xp, max_xp(level))                        # a lower level holds less: the game would lower it anyway
    if level != values['level'] or xp != values['xp']:
        plan.update(level=level, xp=xp, xpTotal=wf.level_start_exp(level) + xp)
    if 'sparks' in changes and _int(changes['sparks'], 'sparks', 0, MAX_SPARKS) != values['sparks']:
        plan['sparks'] = changes['sparks']
    if 'will' in changes and _int(changes['will'], 'will', 0, MAX_WILL) != values['will']:
        plan['will'] = changes['will']
    items = {i['id']: i['count'] for i in values['items']}
    want = _ids(changes.get('items', {}), 'item', items, MAX_ITEM)
    locked = sorted(i for i in want if want[i] != items[i] and not wukongitems.editable(i))
    if locked:
        raise EditError('not_editable', 'item', 'ID %d, %s (%s)' % (locked[0], wukongitems.name(locked[0]),
                                                                    wukongitems.category(locked[0])))
    if any(want[i] != items[i] for i in want):
        plan['items'] = {i: c for i, c in want.items() if c != items[i]}
    pills = {p['id']: p['used'] for p in values['statPills']}
    want = _ids(changes.get('statPills', {}), 'statPill', pills, MAX_PILL)
    if any(want[i] != pills[i] for i in want):
        plan['statPills'] = {i: c for i, c in want.items() if c != pills[i]}
    if not plan:
        raise EditError('no_changes')
    return plan


# ---------- writing leaves, losslessly ----------

def _set_int(fields, num, value):
    """Set varint field num in a message's field list: changed in place, added in field-number order, or removed when
    0 (proto3 leaves zeros out, as the game does)."""
    f = wf.first(fields, num, VARINT)
    if f is not None:
        if value == 0:
            fields.remove(f)
        else:
            f.set(value)
    elif value != 0:
        at = next((i for i, g in enumerate(fields) if g.num > num), len(fields))
        fields.insert(at, wf.Field(num, VARINT, value))


def _edit_at(buf, path, fn):
    """buf with fn(fields) applied to the message at path (first occurrence at each level); only the messages on the
    path are rewritten, and only their changed fields."""
    fields = wf.decode(buf)
    if not path:
        fn(fields)
        return wf.encode(fields)
    f = wf.first(fields, path[0], LEN)
    if f is None:
        raise EditError('save_layout', '.'.join(map(str, path)))
    f.set(_edit_at(f.value, path[1:], fn))
    return wf.encode(fields)


def _records(num, key_field, fn):
    """fn(record fields, key) for each record `num` of a message; a record fn changes is rewritten."""
    def run(fields):
        for f in fields:
            if f.num == num and f.wire == LEN:
                rec = wf.decode(f.value)
                if fn(rec, wf.int_of(rec, key_field)):
                    f.set(wf.encode(rec))
    return run


def apply(archive, plan):
    """The payload with the plan's leaves written."""
    a = archive
    if 'level' in plan:
        a = _edit_at(a, BASE, lambda fs: _set_int(fs, 4, plan['level']))
    if 'xp' in plan or 'sparks' in plan:
        def growth(fs):
            if 'xp' in plan:
                _set_int(fs, 1, plan['xp'])
                _set_int(fs, 7, plan['xpTotal'])
            if 'sparks' in plan:
                _set_int(fs, 2, plan['sparks'])
        a = _edit_at(a, PROGRESS, growth)
    bag = []
    if 'will' in plan:
        bag.append((1, {MONEY_WILL: plan['will']}))
    if 'items' in plan:
        bag.append((2, plan['items']))
    if 'statPills' in plan:
        bag.append((4, plan['statPills']))
    for num, wanted in bag:
        def one(rec, key, wanted=wanted):
            if key in wanted:
                _set_int(rec, 2, wanted[key])
                return True
            return False
        a = _edit_at(a, BAG, _records(num, 1, one))
    if 'will' in plan and _money(a) is None:            # no Will record (the game adds one at 0 on login): add it
        def add(fs):
            rec = [wf.Field(1, VARINT, MONEY_WILL)] + ([wf.Field(2, VARINT, plan['will'])] if plan['will'] else [])
            at = next((i for i, g in enumerate(fs) if g.num > 1), len(fs))
            fs.insert(at, wf.Field(1, LEN, wf.encode(rec)))
        a = _edit_at(a, BAG, add)
    return a


def _money(archive):
    bag = wf.decode(wf.message_at(archive, BAG) or b'')
    for f in bag:
        if f.num == 1 and f.wire == LEN:
            rec = wf.decode(f.value)
            if wf.int_of(rec, 1) == MONEY_WILL:
                return wf.int_of(rec, 2)
    return None


def _strip(archive):
    """The payload with every leaf the editor may change taken out (and the Will record, which it may add), for
    verify(): what is left must be byte for byte the same before and after an edit."""
    def drop(nums):
        def run(fs):
            fs[:] = [f for f in fs if not (f.wire == VARINT and f.num in nums)]
        return run

    def bag(fs):
        kept = []
        for f in fs:
            if f.num == 1 and f.wire == LEN:
                continue                                            # money records
            if f.num in (2, 4) and f.wire == LEN:
                rec = wf.decode(f.value)
                rec = [r for r in rec if not (r.num == 2 and r.wire == VARINT)]
                f = wf.Field(f.num, LEN, wf.encode(rec))
            kept.append(f)
        fs[:] = kept
    a = _edit_at(archive, BASE, drop({4}))
    a = _edit_at(a, PROGRESS, drop({1, 2, 7}))
    return _edit_at(a, BAG, bag)


def expected(values, plan):
    """values() as it must read after the plan is written."""
    out = json.loads(json.dumps(values))
    for k in ('level', 'xp', 'xpTotal', 'sparks', 'will'):
        if k in plan:
            out[k] = plan[k]
    for key, field, name in (('items', 'count', 'items'), ('statPills', 'used', 'statPills')):
        for rec in out[name]:
            if rec['id'] in plan.get(key, {}):
                rec[field] = plan[key][rec['id']]
    out['checks']['checksum'] = True
    if 'level' in plan:                                    # check() made level and EXP consistent
        out['checks'].update(levelInRange=True, xpMatchesLevel=True, xpBelowNext=True)
    return out


def verify(raw, new, plan):
    """Raises EditError('verify_failed') unless new is raw with exactly the plan written: it reads back, its checksum
    matches, its values are the expected ones, the header is unchanged but for the checksum, and the payload is
    byte for byte the same once the editable leaves are taken out of both."""
    old, got = wf.unpack(raw), wf.unpack(new)
    if not got.checksum_ok():
        raise EditError('verify_failed', 'checksum')
    if [f.raw for f in old.header if f.num != wf.H_MD5] != [f.raw for f in got.header if f.num != wf.H_MD5]:
        raise EditError('verify_failed', 'header')
    want = expected(wf.values(old), plan)
    have = wf.values(got)
    if have != want:
        diff = sorted(k for k in want if want[k] != have.get(k))
        raise EditError('verify_failed', 'values', ', '.join(diff))
    if _strip(old.archive) != _strip(got.archive):
        raise EditError('verify_failed', 'untouched data')
    return True


def edit(raw, plan):
    """The edited file's bytes: raw (the decrypted save as downloaded) with the plan written, checked by verify()."""
    save = wf.unpack(raw)
    if not save.checksum_ok():
        raise EditError('bad_source', 'checksum')            # only edit a save the game would load
    save.archive = apply(save.archive, plan)
    new = wf.pack(save)
    verify(raw, new, plan)
    return new


# ---------- the edited copy on disk ----------

def edits_folder(download_dir, image_name):
    return Path(download_dir) / EDITS_DIR / image_name


def read_meta(folder):
    try:
        meta = json.loads((Path(folder) / META_NAME).read_text('utf-8'))
        return meta if isinstance(meta, dict) else None
    except (OSError, ValueError):
        return None


def load_edited(folder, source_raw):
    """(edited bytes, meta) when an edited copy made from this very source is there, else (None, None). One made from
    another source (a later download in the same folder can't, but a copy put there by hand could) is ignored."""
    folder = Path(folder)
    meta = read_meta(folder)
    if not meta or meta.get('source') != hashlib.sha256(source_raw).hexdigest():
        return None, None
    try:
        return (folder / EDITED_NAME).read_bytes(), meta
    except OSError:
        return None, None


def save_edited(folder, source_raw, new, plan, app_version):
    """Write the edited copy and what was changed, each whole (a temporary file put in place): an earlier edited copy is
    replaced, the downloaded save (orig/, dec/) is never touched."""
    folder = Path(folder)
    meta = {'source': hashlib.sha256(source_raw).hexdigest(), 'edited': hashlib.sha256(new).hexdigest(),
            'madeAt': int(time.time()), 'app': app_version,
            'changes': {k: ({str(i): c for i, c in v.items()} if isinstance(v, dict) else v) for k, v in plan.items()}}
    with _WRITE:
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in ((EDITED_NAME, new), (META_NAME, json.dumps(meta, indent=1).encode('utf-8'))):
            tmp = folder / (name + '.tmp')
            try:
                tmp.write_bytes(data)
                os.replace(tmp, folder / name)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
    return meta


def remove_edited(folder):
    folder = Path(folder)
    with _WRITE:
        for name in (EDITED_NAME, META_NAME):
            (folder / name).unlink(missing_ok=True)
        try:
            folder.rmdir()
        except OSError:
            pass


def export_zip(label, original, edited, meta):
    """The edited save, the save as downloaded and what changed, as a zip to look at (not to put on a PS5)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('%s/edited/%s' % (label, EDITED_NAME), edited)
        z.writestr('%s/original/%s' % (label, EDITED_NAME), original)
        z.writestr('%s/%s' % (label, META_NAME), json.dumps(meta, indent=1))
        z.writestr('%s/README.txt' % label,
                   'Black Myth: Wukong save edited by Wukong Save Editor (decrypted).\n'
                   'edited/ is the edited save, original/ the save as downloaded, edits.json what was changed.\n'
                   'This is for looking at the edit only: the PS5 needs it encrypted again, which comes later.\n')
    return buf.getvalue()
