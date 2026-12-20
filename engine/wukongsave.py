# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Black Myth: Wukong's PS5 saves, read-only (Phase 2 of docs/WORK_PLAN.md).

What a decrypted Wukong save folder holds isn't known yet. Wukong on PC writes ArchiveSaveFile.<n>.sav files, and the
PS5 save is believed to hold an Unreal Engine save named like ue4savegame.dpx.sav, possibly wrapped in a game-level layer
("dpx": encryption, compression or a checksum). None of that is verified. So this module assumes nothing about the
layout: it lists every file of the decrypted folder with its size and its first bytes, and says what each file starts
like (classify): a plain Unreal save (GVAS), zlib data, all zeros, near-random bytes (encrypted or compressed), or not
known. That is the first question of Phase 3, answered from the user's own save.

Used by engine/app.py's slot hooks (inner_name, copy_problem, empty_copy, read_slot) when brand.GAME is 'wukong'.
Nothing here writes a file."""
import math
import os
from pathlib import Path

IMAGE_PREFIX = 'sdimg_'
# A save image of the game's, as the PS5 names it: sdimg_<the save's name>. The first real download (19 Dec 2026,
# PPSA23226, system software 14.42) held sdimg_ArchiveSaveFile1, sdimg_ShareArchiveSaveFile and
# sdimg_UserSettingSaveGame, each 21,299,200 bytes, and the PS5's own backup copy of each (sdimg_sce_bu_<name>), which
# are left out: they aren't saves of their own.
SLOT_NAME = r'sdimg_(?!sce_bu_)[A-Za-z0-9_]+'
GAME_SAVE = 'sdimg_ArchiveSaveFile'     # the game's own progress saves (ArchiveSaveFile<n>); the others: shared, settings
INNER_HINT = 'ue4savegame.dpx.sav'      # the inner file name we expect (unverified), shown as found / not found
HEAD = 16                               # bytes of each file's start shown in the report (hex)
SAMPLE = 64 * 1024                      # bytes read to judge a file (classify)
MAX_FILES = 200                         # a save folder holding more than this isn't a save: the list is cut
SCE_SYS = 'sce_sys'

# what a file's start looks like, most specific first
KIND_GVAS = 'gvas'                      # Unreal Engine save game ("GVAS" magic)
KIND_ZLIB = 'zlib'                      # zlib stream (78 01 / 78 5E / 78 9C / 78 DA)
KIND_GZIP = 'gzip'
KIND_ZEROS = 'zeros'
KIND_RANDOM = 'high-entropy'            # near-random bytes: encrypted, or compressed without a header (Oodle, LZ4 raw...)
KIND_TEXT = 'text'
KIND_EMPTY = 'empty'
KIND_UNKNOWN = 'unknown'
ZLIB_HEADS = (b'\x78\x01', b'\x78\x5e', b'\x78\x9c', b'\x78\xda')
RANDOM_BITS = 7.5                       # bits of entropy per byte at or above which a sample looks random


def slot_label(image_name):
    """The save's name from its image's: 'sdimg_ArchiveSaveFile2' -> 'ArchiveSaveFile2'."""
    return image_name[len(IMAGE_PREFIX):] if image_name.startswith(IMAGE_PREFIX) else image_name


def page_order(names):
    """Save image names in the order the page lists them and decrypts them: the game's progress saves first
    (ArchiveSaveFile<n>, highest number first), then the others by name. The first is decrypted right after a download."""
    def key(n):
        if n.startswith(GAME_SAVE) and n[len(GAME_SAVE):].isdigit():
            return (0, -int(n[len(GAME_SAVE):]), n)
        return (1, 0, n)
    return sorted(names, key=key)


def entropy(data):
    """Shannon entropy of data in bits per byte (0 to 8)."""
    if not data:
        return 0.0
    counts = [0] * 256
    for b in data:
        counts[b] += 1
    n = len(data)
    return -sum(c / n * math.log2(c / n) for c in counts if c)


def classify(sample, size=None):
    """What a file's first bytes look like: one of the KIND_ values."""
    if size == 0 or not sample:
        return KIND_EMPTY
    if sample[:4] == b'GVAS':
        return KIND_GVAS
    if sample[:2] in ZLIB_HEADS:
        return KIND_ZLIB
    if sample[:2] == b'\x1f\x8b':
        return KIND_GZIP
    if not any(sample):
        return KIND_ZEROS
    if len(sample) >= 256 and entropy(sample) >= RANDOM_BITS:
        return KIND_RANDOM
    if all(32 <= b < 127 or b in (9, 10, 13) for b in sample[:512]):
        return KIND_TEXT
    return KIND_UNKNOWN


def _magic(head):
    """The first 4 bytes as text when they are printable (GVAS, JSAV, ...), else None."""
    m = head[:4]
    return m.decode('ascii') if len(m) == 4 and all(32 < b < 127 for b in m) else None


def files(top):
    """Every file of a decrypted save folder, sce_sys/ last: [{path, size, head (hex), magic, kind, entropy}], paths
    relative to top with forward slashes. At most MAX_FILES."""
    top = Path(top)
    out = []
    for root, dirs, names in os.walk(top):
        dirs.sort()
        for n in sorted(names):
            p = Path(root) / n
            rel = p.relative_to(top).as_posix()
            try:
                size = p.stat().st_size
                with open(p, 'rb') as fh:
                    sample = fh.read(SAMPLE)
            except OSError:
                continue
            out.append({'path': rel, 'size': size, 'head': sample[:HEAD].hex(' '), 'magic': _magic(sample),
                        'kind': classify(sample, size), 'entropy': round(entropy(sample), 2)})
            if len(out) >= MAX_FILES:
                break
    out.sort(key=lambda f: (f['path'].split('/')[0] == SCE_SYS, f['path']))
    return out


def save_files(listing):
    """The files of a listing that aren't the PS5's own (sce_sys/, chives.dat-style wrappers stay in)."""
    return [f for f in listing if f['path'].split('/')[0] != SCE_SYS]


def main_file(listing):
    """The save's own file, as far as can be told: INNER_HINT when it is there, else the largest file that isn't the
    PS5's own. None when there is none."""
    own = save_files(listing)
    hint = next((f for f in own if f['path'].lower().endswith(INNER_HINT)), None)
    return hint or max(own, key=lambda f: f['size'], default=None)


def copy_problem(top):
    """Why a decrypted folder isn't a usable copy of a save, or None: it needs sce_sys/param.sfo and at least one file of
    the game's own that isn't empty. (Upstream's GTA check wants a JSAV file; Wukong's layout isn't known yet.)"""
    top = Path(top)
    if not (top / SCE_SYS / 'param.sfo').is_file():
        return 'no param.sfo in it'
    own = save_files(files(top))
    if not own:
        return 'no save file in it'
    if all(f['size'] == 0 for f in own):
        return 'its save files are empty'
    return None


def empty_copy(top):
    """Whether a decrypted folder is a good copy of a slot the game never wrote: its own files are all zeros."""
    top = Path(top)
    if not (top / SCE_SYS / 'param.sfo').is_file():
        return False
    own = save_files(files(top))
    return bool(own) and all(f['kind'] in (KIND_ZEROS, KIND_EMPTY) for f in own)


def read_slot(name, top, sfo):
    """A Wukong save for the page and the report: engine/app.py's slot dict (the keys its other code reads, with the GTA
    ones empty) plus 'game', 'label', 'files', 'main' and 'innerFound'. sfo: app.sfo_fields(param.sfo) (or {} without
    one). Raises nothing for an unknown layout: it is listed as it is."""
    listing = files(top)
    main = main_file(listing)
    sfo = sfo or {}
    rev = sfo.get('SAVEDATA_REVISION', b'')
    return {'file': name, 'label': slot_label(name), 'game': 'wukong',
            'inner': main['path'] if main else slot_label(name), 'subtitle': sfo.get('SUBTITLE', '') or '',
            'revision': rev.hex() if isinstance(rev, bytes) else '', 'dir': str(top), 'account': sfo.get('_account'),
            'items': [], 'ledger': None, 'ammo': [], 'size': main['size'] if main else 0, 'sizeLimit': None,
            'savedAt': None, 'modified': False, 'changes': [], 'applied': None, 'draftBase': None,
            'files': listing, 'main': main['path'] if main else None,
            'innerFound': any(f['path'].lower().endswith(INNER_HINT) for f in listing)}


# ---------------- the Phase 2 report and the export (read-only) ----------------
REPORT_VERSION = 1
LOG_LINES = 60                          # the job log's last lines in the report


PFS_MAGIC = (20130315).to_bytes(4, 'little')    # 0x01332A0B at 0x08 of an encrypted PS5 save image (engine/encsave.py)
PFS_BLOCK = 64 * 1024


def image_entry(path, max_image=None):
    """One downloaded image for the report: its name and size, whether it starts like a PS5 save image (the PFS magic at
    0x08) and is whole 64 KiB blocks, and whether it is over the engine's image limit (max_image: encsave.MAX_IMAGE,
    set for GTA VI's saves; Wukong's may be bigger)."""
    p = Path(path)
    out = {'name': p.name, 'size': None, 'pfsMagic': None, 'wholeBlocks': None}
    try:
        size = p.stat().st_size
        with open(p, 'rb') as fh:
            head = fh.read(12)
    except OSError:
        return out
    out.update(size=size, pfsMagic=head[8:12] == PFS_MAGIC, wholeBlocks=size > 0 and size % PFS_BLOCK == 0)
    if max_image is not None:
        out['overLimit'] = size > max_image
    return out


def slot_entry(slot):
    """One save of the download for the report: what was found in it, never where it is on this computer, nor its
    account."""
    out = {'file': slot.get('file'), 'label': slot.get('label') or slot_label(slot.get('file') or ''),
           'subtitle': slot.get('subtitle') or '', 'savedAt': slot.get('savedAt')}
    if slot.get('decrypt'):
        out['decrypt'] = slot['decrypt']
        err = slot.get('decryptError')
        if isinstance(err, dict) and err.get('code'):
            out['decryptError'] = err['code']
        return out
    out.update(decrypt='done', main=slot.get('main'), innerFound=slot.get('innerFound'), files=slot.get('files') or [])
    return out


def report(app, game, title, confirmed, firmware, images, slots, skipped, log_lines, private=()):
    """The Phase 2 report the user sends back: which title ID the PS5 used, the images downloaded, and for every save
    that was decrypted the files in it and what each starts like. private: strings (the PS5 account ID, its user name)
    taken out of the log lines wherever they appear. Holds no save data beyond each file's first 16 bytes."""
    def clean(line):
        s = str(line)
        for p in private:
            if p and len(str(p)) >= 3:
                s = s.replace(str(p), '<account>')
        return s
    return {'report': REPORT_VERSION, 'app': app, 'game': game, 'title': title, 'titleConfirmed': bool(confirmed),
            'firmware': firmware, 'images': list(images), 'slots': [slot_entry(s) for s in slots],
            'skipped': [{'file': s.get('file'), 'why': s.get('why')} for s in skipped or []],
            'log': [clean(x) for x in (log_lines or [])[-LOG_LINES:]]}


def export_zip(top, name):
    """A zip (bytes) of a decrypted save's own files, for the user to keep or look at: sce_sys/ (the PS5's own files,
    with the account ID in param.sfo) is left out. name: the folder inside the zip. ValueError when there is nothing
    to put in it."""
    import io
    import zipfile
    top = Path(top)
    own = save_files(files(top))
    if not own:
        raise ValueError('no save file in it')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in own:
            z.write(top / f['path'], '%s/%s' % (name, f['path']))
    return buf.getvalue()
