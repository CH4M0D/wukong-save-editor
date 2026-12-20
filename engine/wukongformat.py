# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Black Myth: Wukong's save file (ue4savegame.dpx.sav on PS5, ArchiveSaveFile.<n>.sav on PC): read it, and write it
back byte for byte (Phase 3 of docs/WORK_PLAN.md; the layout is in docs/wukong-save-format.md).

The file is one protobuf message:
    1: header (ArchiveInfo): 1 Md5Str, 4 ArchiveVersion, 5 LastSaveTime, 6 CreateTime, 7 ProtocolTag, 8 EnableEncrypt,
       9 ArchiveUid, 10 CreateBuildRevision, 11 SaveBuildRevision, 12 SdkUid (the platform account: private),
       13 SharedArchiveUid
    2: payload: the game's data (protobuf, no compression), XOR-ed with a fixed 8-byte key when EnableEncrypt is 1
Md5Str = lowercase hex MD5 of (the payload as stored, XOR-ed) followed by a fixed salt. The game checks it on load
("save corrupted" when it doesn't match), so pack() always recomputes it.

The XOR key, the salt and the field names come from the PC research credited in CREDITS.md (WukongMM's
docs/SAVE_FORMAT.md, ltkien0105's black-myth-wukong-save-editor); the XOR key was also found independently from the
user's own PS5 save, and the checksum and every value below were checked against it (19-20 Dec 2026).

Lossless: decode() keeps every field's original bytes, and encode() writes them back unchanged unless the field was
changed (Field.set), so unknown fields, field order and odd encodings survive. pack(unpack(x)) == x.

Phase 3 only reads values (values()). Nothing here writes a file; edits are Phase 4.
Run on a file: python engine/main.py --mod wukongformat <ue4savegame.dpx.sav>

EXP_TO_NEXT below is taken from black-myth-wukong-save-editor (https://github.com/ltkien0105/black-myth-wukong-save-editor,
bmw-save-core.js at commit a24bb6a), under this licence:

    MIT License

    Copyright (c) 2026 ltkien0105

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE."""
import hashlib
import json
import struct
import sys

XOR_KEY = bytes.fromhex('7b5cda913efcda37')     # BGW_GameArchiveMgr's ARCHIVE_XOR_ENCRYPT_MATIC_KEY_LONG
MD5_SALT = b'lhx2tkh6lj1wj8jmrgs3k1xb2brusehx'   # BGW_GameArchiveMgr's ARCHIVE_MD5_MAGIC_SALT
MAX_FILE = 64 * 1024 * 1024                      # far above any real save (PS5 1.76 MB, PC about 2.3 MB)
MAX_DEPTH = 64

VARINT, FIXED64, LEN, FIXED32 = 0, 1, 2, 5

# header (ArchiveInfo) fields
H_MD5, H_VERSION, H_SAVED, H_CREATED, H_PROTOCOL, H_ENCRYPT = 1, 4, 5, 6, 7, 8
H_UID, H_BUILD_CREATED, H_BUILD_SAVED, H_ACCOUNT, H_SHARED_UID = 9, 10, 11, 12, 13

# payload paths (field numbers from the top of the payload)
ROLE = (1, 1)                   # RoleData.RoleCs
BASE = ROLE + (1,)              # RoleBase: 2 name (the platform's user name: private), 4 level
BAG = ROLE + (2,)               # RoleBag: 1 money, 2 items, 4 stat pills used, 7 spirits
ACTOR = ROLE + (3,)             # RoleActor: 2 progress, 3 playthrough (1 = first run, 2 = NG+1, ...)
PROGRESS = ACTOR + (2,)         # ActorProgress: 1 Xp, 2 unspent sparks, 4 talents, 7 XpTotal, 8 relics
PLAYTIME = (1, 2, 1, 1)         # statistics: field 2 = total play time in seconds (float)
MONEY_WILL = 1                  # RoleMoney type 1 = Will (the only money type)

# EXP needed to go from level L to L+1 (index L-1), levels 1..341; 342 is the highest level. From ltkien0105's
# black-myth-wukong-save-editor (MIT licence, notice at the top of this file; its source: the Bilibili wiki's level
# table), which WukongMM found equal to the game's own PlayerLevelDesc table. Checked on the user's PS5 save:
# XpTotal - Xp == level_start_exp(level) at level 66.
EXP_TO_NEXT = (
    342, 389, 438, 487, 539, 591, 645, 700, 756, 814, 873, 933, 994, 1057, 1121, 1186, 1253, 1321, 1390, 1460,
    1532, 1605, 1679, 1755, 1839, 1924, 2011, 2100, 2190, 2281, 2374, 2468, 2564, 2661, 2760, 2860, 2961, 3065, 3169, 3275,
    3383, 3492, 3602, 3714, 3827, 3942, 4058, 4176, 4295, 4416, 4538, 4662, 4787, 4914, 5042, 5171, 5302, 5435, 5569, 5704,
    5841, 5980, 6120, 6261, 6404, 6548, 6694, 6841, 6990, 7140, 7292, 7445, 7600, 7756, 7914, 8073, 8233, 8395, 8559, 8724,
    8891, 9059, 9228, 9399, 9572, 9740, 9905, 10068, 10228, 10386, 10542, 10696, 10847, 10996, 11143, 11288, 11431, 11572, 11711, 11848,
    11983, 12116, 12247, 12377, 12505, 12631, 12756, 12879, 13000, 13120, 13238, 13355, 13470, 13584, 13697, 13808, 13917, 14026, 14133, 14238,
    14343, 14446, 14548, 14649, 14748, 14846, 14944, 15040, 15135, 15229, 15322, 15413, 15504, 15594, 15683, 15771, 15857, 15943, 16028, 16112,
    16195, 16278, 16359, 16439, 16519, 16598, 16676, 16753, 16829, 16905, 16980, 17054, 17127, 17200, 17272, 17343, 17413, 17483, 17552, 17620,
    17688, 17755, 17822, 17887, 17953, 18017, 18081, 18144, 18207, 18269, 18331, 18392, 18452, 18512, 18572, 18630, 18689, 18747, 18804, 18861,
    18917, 18973, 19028, 19083, 19137, 19191, 19244, 19297, 19349, 19401, 19453, 19504, 19555, 19605, 19655, 19704, 19753, 19802, 19850, 19898,
    19946, 19993, 20039, 20086, 20132, 20177, 20222, 20267, 20312, 20356, 20400, 20443, 20486, 20529, 20572, 20614, 20656, 20697, 20738, 20779,
    20820, 20860, 20900, 20940, 20979, 21018, 21057, 21095, 21134, 21172, 21197, 21224, 21254, 21287, 21322, 21359, 21398, 21440, 21485, 21532,
    21581, 21632, 21686, 21743, 21802, 21863, 21926, 21992, 22061, 22132, 22205, 22280, 22358, 22439, 22522, 22607, 22694, 22784, 22877, 22972,
    23069, 23168, 23270, 23375, 23482, 23591, 23702, 23816, 23933, 24052, 24173, 24296, 24422, 24551, 24682, 24815, 24950, 25088, 25229, 25372,
    25517, 25664, 25814, 25967, 26122, 26279, 26438, 26600, 26765, 26932, 27101, 27272, 27446, 27623, 27802, 27983, 28166, 28352, 28541, 28732,
    28925, 29120, 29318, 29519, 29722, 29927, 30134, 30344, 30557, 30772, 30989, 31208, 31430, 31655, 31882, 32111, 32342, 32576, 32813, 33052,
    33293, 33536, 33782, 34031, 34282, 34535, 34790, 35048, 35309, 35572, 35837, 36104, 36374, 36647, 36922, 37199, 37478, 37760, 38045, 38332,
    38621,
)
MAX_LEVEL = len(EXP_TO_NEXT) + 1               # 342


class FormatError(ValueError):
    """The bytes aren't a Wukong save as this module knows it."""


# ---------- protobuf wire format, lossless ----------

def read_varint(buf, i):
    value = shift = 0
    while True:
        if i >= len(buf):
            raise FormatError('varint runs past the end')
        b = buf[i]
        i += 1
        value |= (b & 0x7f) << shift
        if b < 0x80:
            return value, i
        shift += 7
        if shift >= 70:
            raise FormatError('varint too long')


def write_varint(value):
    if value < 0:
        value &= (1 << 64) - 1                 # protobuf writes negative int32/int64 as 10-byte two's complement
    out = bytearray()
    while True:
        b = value & 0x7f
        value >>= 7
        if value:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


class Field:
    """One field as read: its number, wire type and value (int for a varint, bytes otherwise), and its original bytes
    (raw), written back unchanged until set() changes the value."""
    __slots__ = ('num', 'wire', 'value', 'raw')

    def __init__(self, num, wire, value, raw=None):
        self.num, self.wire, self.value, self.raw = num, wire, value, raw

    def set(self, value):
        if value != self.value:
            self.value, self.raw = value, None

    def to_bytes(self):
        if self.raw is not None:
            return self.raw
        key = write_varint(self.num << 3 | self.wire)
        if self.wire == VARINT:
            return key + write_varint(self.value)
        if self.wire == LEN:
            return key + write_varint(len(self.value)) + bytes(self.value)
        return key + bytes(self.value)         # fixed32 / fixed64

    def __repr__(self):
        return 'Field(%d, %d, %r)' % (self.num, self.wire, self.value if self.wire != LEN else '%d bytes' % len(self.value))


def decode(buf):
    """A message's fields, in order. Raises FormatError if buf isn't a well-formed protobuf message."""
    buf = bytes(buf)
    out = []
    i = 0
    n = len(buf)
    while i < n:
        start = i
        key, i = read_varint(buf, i)
        num, wire = key >> 3, key & 7
        if num == 0:
            raise FormatError('field number 0 at %d' % start)
        if wire == VARINT:
            value, i = read_varint(buf, i)
        elif wire == LEN:
            size, i = read_varint(buf, i)
            if i + size > n:
                raise FormatError('field %d at %d runs past the end' % (num, start))
            value = buf[i:i + size]
            i += size
        elif wire == FIXED64:
            if i + 8 > n:
                raise FormatError('field %d at %d runs past the end' % (num, start))
            value = buf[i:i + 8]
            i += 8
        elif wire == FIXED32:
            if i + 4 > n:
                raise FormatError('field %d at %d runs past the end' % (num, start))
            value = buf[i:i + 4]
            i += 4
        else:
            raise FormatError('wire type %d at %d' % (wire, start))
        out.append(Field(num, wire, value, buf[start:i]))
    return out


def encode(fields):
    return b''.join(f.to_bytes() for f in fields)


def first(fields, num, wire=None):
    return next((f for f in fields if f.num == num and (wire is None or f.wire == wire)), None)


def message_at(buf, path):
    """The bytes of the message at path (field numbers, the first occurrence at each level), or None."""
    for num in path:
        f = first(decode(buf), num, LEN)
        if f is None:
            return None
        buf = f.value
    return buf


def int_of(fields, num, default=0):
    """A varint field's value; proto3 leaves out zeros, so a missing field is 0."""
    f = first(fields, num, VARINT)
    return f.value if f is not None else default


def signed64(v):
    return v - (1 << 64) if v >= 1 << 63 else v


# ---------- the save container ----------

def xor(data):
    """XOR data with the repeating key, from its first byte (the same call undoes it)."""
    n = len(data)
    if not n:
        return b''
    key = (XOR_KEY * (n // 8 + 1))[:n]
    return (int.from_bytes(data, 'little') ^ int.from_bytes(key, 'little')).to_bytes(n, 'little')


def checksum(stored_payload):
    """Md5Str for a payload as stored in the file (after XOR)."""
    return hashlib.md5(bytes(stored_payload) + MD5_SALT).hexdigest()


class Save:
    """An unpacked save: outer fields, header fields, and the payload's plain bytes (archive)."""

    def __init__(self, outer, header, archive, encrypted):
        self.outer, self.header, self.archive, self.encrypted = outer, header, archive, encrypted

    @property
    def stored_payload(self):
        return first(self.outer, 2, LEN).value

    def header_int(self, num):
        return int_of(self.header, num)

    def header_text(self, num):
        f = first(self.header, num, LEN)
        return f.value.decode('utf-8', 'replace') if f is not None else ''

    def checksum_ok(self):
        return self.header_text(H_MD5) == checksum(self.stored_payload)


def unpack(raw):
    """A save file's bytes -> Save. Raises FormatError if it isn't one."""
    raw = bytes(raw)
    if not raw:
        raise FormatError('empty file')
    if len(raw) > MAX_FILE:
        raise FormatError('file too large for a save')
    outer = decode(raw)
    heads = [f for f in outer if f.num == 1]
    bodies = [f for f in outer if f.num == 2]
    if len(heads) != 1 or heads[0].wire != LEN or len(bodies) != 1 or bodies[0].wire != LEN:
        raise FormatError('not a Wukong save (want exactly one header and one payload)')
    header = decode(heads[0].value)
    md5 = first(header, H_MD5, LEN)
    # ShareArchiveSaveFile has the same two fields, but its header starts with a UUID: it isn't a game save
    if md5 is None or len(md5.value) != 32 or any(c not in b'0123456789abcdef' for c in md5.value):
        raise FormatError('not a Wukong game save (no checksum in the header)')
    encrypted = int_of(header, H_ENCRYPT) == 1
    archive = xor(bodies[0].value) if encrypted else bodies[0].value
    decode(archive)                            # the payload must be protobuf once the XOR is undone
    return Save(outer, header, archive, encrypted)


def pack(save):
    """Save -> the file's bytes, with the payload XOR-ed again and Md5Str recomputed. Unchanged parts keep their
    original bytes, so pack(unpack(raw)) == raw for any save whose checksum was right."""
    stored = xor(save.archive) if save.encrypted else bytes(save.archive)
    body = first(save.outer, 2, LEN)
    body.set(stored)
    first(save.header, H_MD5, LEN).set(checksum(stored).encode('ascii'))
    head = first(save.outer, 1, LEN)
    head.set(encode(save.header))
    return encode(save.outer)


# ---------- values (read-only) ----------

def level_start_exp(level):
    """Total EXP at the start of a level (XpTotal - Xp for a save at that level). None outside 1..MAX_LEVEL."""
    if not 1 <= level <= MAX_LEVEL:
        return None
    return sum(EXP_TO_NEXT[:level - 1])


def _records(fields, num, keys):
    """Repeated sub-messages `num` as dicts of the varint fields in keys ({name: field number})."""
    out = []
    for f in fields:
        if f.num == num and f.wire == LEN:
            m = decode(f.value)
            out.append({name: int_of(m, k) for name, k in keys.items()})
    return out


def values(save):
    """What the save holds, as far as it is mapped (docs/wukong-save-format.md). Leaves out the private parts: the
    platform account (header 12) and the user name (RoleBase 2)."""
    a = save.archive
    base = decode(message_at(a, BASE) or b'')
    bag = decode(message_at(a, BAG) or b'')
    actor = decode(message_at(a, ACTOR) or b'')
    progress = decode(message_at(a, PROGRESS) or b'')
    stats = decode(message_at(a, PLAYTIME) or b'')

    money = _records(bag, 1, {'type': 1, 'value': 2})
    will = next((signed64(m['value']) for m in money if m['type'] == MONEY_WILL), 0)
    level = int_of(base, 4)
    xp, xp_total = int_of(progress, 1), int_of(progress, 7)
    play = first(stats, 2, FIXED32)
    start = level_start_exp(level)
    relics = []
    for f in progress:
        if f.num == 8 and f.wire == LEN:
            slot = decode(f.value)
            nodes = _records(slot, 4, {'id': 1, 'unlocked': 2})
            relics.append({'id': int_of(slot, 1), 'points': int_of(slot, 3),
                           'unlocked': sum(1 for n in nodes if n['unlocked'] == 1), 'nodes': len(nodes)})
    return {
        'level': level,
        'xp': xp,
        'xpTotal': xp_total,
        'sparks': int_of(progress, 2),
        'will': will,
        'playthrough': int_of(actor, 3),
        'playSeconds': round(struct.unpack('<f', play.value)[0]) if play is not None else None,
        'items': _records(bag, 2, {'id': 1, 'count': 2, 'stored': 3}),
        'statPills': _records(bag, 4, {'id': 1, 'used': 2}),
        'spirits': _records(bag, 7, {'id': 1, 'order': 2}),
        'talents': _records(progress, 4, {'id': 1, 'level': 2}),
        'relics': relics,
        'header': {
            'version': save.header_int(H_VERSION),
            'savedAt': save.header_int(H_SAVED),
            'createdAt': save.header_int(H_CREATED),
            'protocol': save.header_int(H_PROTOCOL),
            'encrypted': save.encrypted,
            'buildCreated': save.header_int(H_BUILD_CREATED),
            'buildSaved': save.header_int(H_BUILD_SAVED),
        },
        'checks': {
            'checksum': save.checksum_ok(),
            'levelInRange': 1 <= level <= MAX_LEVEL,
            # XpTotal - Xp is the EXP needed to reach the level: holds for every game-written save seen so far
            'xpMatchesLevel': start is not None and xp_total - xp == start,
            'xpBelowNext': level < MAX_LEVEL and 0 <= xp < EXP_TO_NEXT[level - 1] or level == MAX_LEVEL,
        },
    }


def read_file(path):
    with open(path, 'rb') as fh:
        raw = fh.read(MAX_FILE + 1)
    return unpack(raw)


def main(argv):
    if len(argv) != 1:
        print('usage: python engine/main.py --mod wukongformat <ue4savegame.dpx.sav>', file=sys.stderr)
        return 2
    with open(argv[0], 'rb') as fh:
        raw = fh.read(MAX_FILE + 1)
    save = unpack(raw)
    out = values(save)
    out['roundTrip'] = pack(unpack(raw)) == raw
    for k in ('items', 'statPills', 'spirits', 'talents'):
        out[k + 'Count'] = len(out[k])
    print(json.dumps(out, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
