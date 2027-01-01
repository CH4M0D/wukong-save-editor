# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The player's own pictures on the page: any .jpg, .png or .webp in the data folder's theme/ folder (for example
their own PS5 screenshots of the game) is shown in the page's header and between its steps.

The app ships no game pictures (they are the game makers', not covered by the GPL): it only shows what the player put
in that folder on their own computer. Read-only: one folder, plain file names, picture files checked by their first
bytes, a size limit, never a link out of the folder."""
import re
from pathlib import Path

FOLDER = 'theme'
MAX_BYTES = 15 * 1024 * 1024
MAX_PICTURES = 24
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,119}\.(jpe?g|png|webp)', re.I)
TYPES = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp'}


def folder(data):
    return Path(data) / FOLDER


def kind(head):
    """The picture type from a file's first bytes, or None."""
    if head[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if head[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'image/webp'
    return None


def _file(data, name):
    """The picture's path, if name is a plain picture name of a file right in the folder; None otherwise."""
    m = NAME.fullmatch(name) if isinstance(name, str) else None
    if not m:
        return None
    top = folder(data)
    path = top / name
    try:
        if path.is_symlink() or not path.is_file() or path.resolve().parent != top.resolve():
            return None
        if path.stat().st_size > MAX_BYTES:
            return None
    except OSError:
        return None
    return path


def pictures(data):
    """{folder, pictures}: the folder (made if missing, so the player can find it) and its picture names, sorted."""
    top = folder(data)
    try:
        top.mkdir(parents=True, exist_ok=True)
        names = sorted(p.name for p in top.iterdir() if _file(data, p.name))
    except OSError:
        names = []
    return {'folder': str(top), 'pictures': names[:MAX_PICTURES]}


def read(data, name):
    """(bytes, content type) of one picture in the folder, or None: not a plain name, not a file there, too big, or
    not a JPEG, PNG or WebP by its first bytes."""
    path = _file(data, name)
    if path is None:
        return None
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    ctype = kind(raw[:16])
    if ctype is None or len(raw) > MAX_BYTES:
        return None
    return raw, ctype
