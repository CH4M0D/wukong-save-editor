# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Black Myth: Wukong, Phase 5 of docs/WORK_PLAN.md: one save slot's progress put into another slot of the same download,
and the transfer checked before it goes back to the PS5. Nothing here talks to the PS5 or to GarlicSaves.

    new = transplant(slot1_raw, slot2_raw)     # slot 1's save (edited or not), to be written in slot 2's folder
    report = check_transfer(orig_dir, lib_dir, changed={'sdimg_ArchiveSaveFile2'}, pending=set())

Why a copy into another slot: Wukong on PS5 keeps each save slot in its own image (sdimg_ArchiveSaveFile<n>). A slot
the player can lose (a New Game started for it) takes the progress of the real save, so a test that goes wrong costs
the throw-away slot. The real save's own image is sent back exactly as it was downloaded: Data Transfer sends the
game's whole save folder as one package, so it goes back too, byte for byte (check_transfer proves it).

What is copied: slot 1's whole file, header and payload, as the game wrote it, with the payload edited by Phase 4 when
asked. One header field is taken from the slot it goes into: ArchiveUid (field 9), the slot's own ID, so two slots never
share one (keep_slot_id=False copies slot 1's ID too, for a second test if the game refuses the first). The checksum is
recomputed (wukongformat.pack). Both saves must be the same account's (header fields 12 and 13: the account and the
shared save it points to), and the slot written over must hold less play time than the save put into it, so the real
save (the one played most) can't be written over by mistake, nor a slot with the same progress. The one exception is
a known spare (spare=True): a slot this app copied into before, which then holds the copied progress plus whatever was
played in it since (engine/app.py wukong_spares)."""
import hashlib
from pathlib import Path

import wukongformat as wf
from wukongformat import H_ACCOUNT, H_MD5, H_SHARED_UID, H_UID, LEN
import wukongsave

PFS_BLOCK = wukongsave.PFS_BLOCK


class SendError(ValueError):
    """A copy or check refused: code for the page, detail for the log."""
    def __init__(self, code, detail=''):
        super().__init__('%s %s' % (code, detail))
        self.code, self.detail = code, detail


def _load(raw, which):
    try:
        save = wf.unpack(raw)
    except ValueError as e:
        raise SendError('not_a_game_save', '%s: %s' % (which, e))
    if not save.checksum_ok():
        raise SendError('bad_' + which, 'checksum')        # only use what the game would load itself
    return save


def _field(save, num):
    f = wf.first(save.header, num, LEN)
    return bytes(f.value) if f is not None else None


def summary(save):
    """What the page shows of a save: level, play time and playthrough (no name, no account)."""
    v = wf.values(save)
    return {'level': v['level'], 'playSeconds': v['playSeconds'], 'playthrough': v['playthrough'], 'will': v['will']}


def transplant(source_raw, target_raw, keep_slot_id=True, spare=False):
    """(the bytes to write as the target slot's save file, info). source_raw: the save whose progress goes in (as
    downloaded, or Phase 4's edited copy); target_raw: the save that is in the target slot now. Checked by verify()."""
    src, tgt = _load(source_raw, 'source'), _load(target_raw, 'target')
    if _field(src, H_ACCOUNT) != _field(tgt, H_ACCOUNT) or _field(src, H_SHARED_UID) != _field(tgt, H_SHARED_UID):
        raise SendError('other_account', 'the two saves are not the same account\'s')
    before, after = summary(tgt), summary(src)
    if not spare and (before['playSeconds'] or 0) >= (after['playSeconds'] or 0):
        raise SendError('target_has_more_progress', 'the slot written over has %s s played, the save put in %s s'
                        % (before['playSeconds'], after['playSeconds']))
    new = wf.unpack(source_raw)
    kept = False
    if keep_slot_id:
        uid, mine = wf.first(new.header, H_UID, LEN), _field(tgt, H_UID)
        if uid is not None and mine is not None:
            uid.set(mine)
            kept = True
    out = wf.pack(new)
    verify(source_raw, target_raw, out, kept)
    return out, {'from': after, 'replaces': before, 'slotIdKept': kept, 'knownSpare': bool(spare),
                 'sha256': hashlib.sha256(out).hexdigest(), 'size': len(out)}


def verify(source_raw, target_raw, out, slot_id_kept):
    """Raises SendError('verify_failed') unless out reads back, its checksum is right, its payload is the source's byte
    for byte, and its header is the source's but for the checksum and, when kept, the target's slot ID."""
    src, tgt, got = wf.unpack(source_raw), wf.unpack(target_raw), wf.unpack(out)
    if not got.checksum_ok():
        raise SendError('verify_failed', 'checksum')
    if bytes(got.archive) != bytes(src.archive) or got.encrypted != src.encrypted:
        raise SendError('verify_failed', 'payload')
    a = [(f.num, f.wire) for f in src.header]
    b = [(f.num, f.wire) for f in got.header]
    if a != b:
        raise SendError('verify_failed', 'header layout')
    for f, g in zip(src.header, got.header):
        if f.num == H_MD5:
            continue
        want = _field(tgt, H_UID) if (f.num == H_UID and slot_id_kept) else f.value
        if g.value != want:
            raise SendError('verify_failed', 'header field %d' % f.num)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def check_transfer(orig_dir, lib_dir, changed, pending=()):
    """The transfer package as it would go back, image by image, against the images downloaded (orig_dir):
    {'ok', 'images': [...], 'problems': [...], 'warnings': [...], 'waiting': [...]}; ok only with no problem and
    nothing waiting. lib_dir: the package's folder of images
    (lib/Saves/<user>/<title>). changed: the images meant to go back changed (encrypted from their edited folder);
    pending: those of them not encrypted yet (they are still the original, which is right until then, but not ready).
    Every other image must be byte for byte the one downloaded: the real save goes back as it was."""
    orig_dir, lib_dir = Path(orig_dir), Path(lib_dir)
    images, problems, warnings = [], [], []
    names = sorted(p.name for p in orig_dir.iterdir() if p.is_file() and p.name.startswith(wukongsave.IMAGE_PREFIX))
    if not names:
        problems.append('no downloaded images')
    for name in names:
        live = lib_dir / name
        entry = wukongsave.image_entry(live)
        entry['origSize'] = (orig_dir / name).stat().st_size
        entry['label'] = wukongsave.slot_label(name)
        if not live.is_file():
            entry['status'] = 'missing'
            problems.append('%s is missing from the transfer' % name)
            images.append(entry)
            continue
        same = entry['size'] == entry['origSize'] and _sha256(live) == _sha256(orig_dir / name)
        entry['sameAsDownloaded'] = same
        if name in pending:
            entry['status'] = 'waiting'                     # to be encrypted (Get ready to send)
        elif name in changed:
            entry['status'] = 'changed' if not same else 'not_changed'
            if same:
                problems.append('%s should go back changed but is still the downloaded image' % name)
        else:
            entry['status'] = 'unchanged' if same else 'differs'
            if not same:
                problems.append('%s differs from the downloaded image' % name)
        if not entry['pfsMagic'] or not entry['wholeBlocks']:
            problems.append('%s does not look like a PS5 save image' % name)
        elif entry['size'] != entry['origSize']:       # upstream sends these as they are (a PS Plus cloud copy risk)
            warnings.append('%s is %d bytes, the downloaded image %d' % (name, entry['size'], entry['origSize']))
        images.append(entry)
    return {'ok': not problems and not pending, 'images': images, 'problems': problems, 'warnings': warnings,
            'waiting': sorted(pending)}
