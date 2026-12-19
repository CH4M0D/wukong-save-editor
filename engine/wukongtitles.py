# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Which Black Myth: Wukong copies a PS5's transfer catalogue (Transfer-Metadata/metadata.db) has saves for.

The same job and the same interface as engine/gtatitles.py (read, read_file, region_of, copies, save_entries), for
Wukong's title IDs. engine/app.py and engine/workers/dl_worker.py use this module in place of gtatitles when
brand.GAME is 'wukong'. The game-neutral helpers are gtatitles' own.

The title IDs: KNOWN, plus any other PS5 title the catalogue itself names Black Myth: Wukong (app_info_tbl, an
installed game). PPSA23226 is confirmed (PlayStation Store, every region checked). PPSA26286 is NOT verified yet; it is
listed so a copy under it isn't missed, and the download log says which title ID the console reports (Phase 2).

Reads the catalogue only."""
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from gtatitles import (CONTENT_RE, REGIONS, SAVE_RE, TITLE_RE, _rows, copies, region_of,   # noqa: F401 (re-exported)
                       save_entries)

KNOWN = ('PPSA23226', 'PPSA26286')
CONFIRMED = ('PPSA23226',)
SEEN = {}                       # content IDs seen on a real PS5: none recorded yet
# "Black Myth: Wukong", "Black Myth: Wukong™", "Black Myth Wukong", and the Chinese title 黑神话：悟空 / 黑神話：悟空
NAME_RE = re.compile(r'^(?:black myth\s*:?\s*wukong|黑神[话話]\s*[:：]?\s*悟空)')


def is_game_name(name):
    """True for a game name that is Black Myth: Wukong (any of its store spellings)."""
    if not isinstance(name, str):
        return False
    return bool(NAME_RE.match(re.sub(r'\s+', ' ', re.sub(r'[™®©]', '', name)).strip().lower()))


is_gta_name = is_game_name      # the name engine/app.py and the worker know it by (gtatitles' interface)


def read(db):
    """What an open catalogue says about Black Myth: Wukong: {'titles': [title IDs, KNOWN first], 'content': {title:
    content ID}, 'saved': {(owner, title): Unix time the PS5 last wrote that save folder}}. gtatitles.read's shape."""
    titles = list(KNOWN)
    for title, name in _rows(db, 'SELECT title_id, title_name FROM app_info_tbl'):
        if isinstance(title, str) and TITLE_RE.fullmatch(title) and is_game_name(name) and title not in titles:
            titles.append(title)
    content = {}
    for path, cid in _rows(db, 'SELECT path, content_id FROM dir_entry_info_tbl'):
        for text, rank in ((path, 0 if str(path).startswith('/user/playgo/app/') else 1), (cid, 1)):
            m = CONTENT_RE.search(text) if isinstance(text, str) else None
            if m and m.group(2) in titles and (m.group(2) not in content or rank == 0):
                content[m.group(2)] = m.group(0)
    for title, cid in SEEN.items():
        content.setdefault(title, cid)
    saved = {}
    for user, title, folder, when in _rows(db, 'SELECT user_id, title_id, path_to_title_id, last_modified_time FROM users_savedata_tbl'):
        name = folder if isinstance(folder, str) and TITLE_RE.fullmatch(folder) else title
        if isinstance(user, int) and name in titles and isinstance(when, int):
            saved[('%08x' % (user & 0xffffffff), name)] = when
    return {'titles': titles, 'content': content, 'saved': saved}


def read_file(meta):
    """read() for a catalogue file, opened read-only; the KNOWN titles alone when it can't be read."""
    try:
        with closing(sqlite3.connect(Path(meta).resolve().as_uri() + '?mode=ro', uri=True)) as db:
            return read(db)
    except (sqlite3.Error, OSError, ValueError):
        return {'titles': list(KNOWN), 'content': {}, 'saved': {}}
