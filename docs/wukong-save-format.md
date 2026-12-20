# Black Myth: Wukong save format

What the game's progress save holds and how to read and write it. The code is `engine/wukongformat.py`; its tests are
`tests/test_wse_phase3.py`.

**Sources.** Most of the layout was worked out on PC by two MIT-licensed projects, credited in `CREDITS.md`:
[WukongMM](https://github.com/aloneGtz/WukongMM) (`docs/SAVE_FORMAT.md`, field names read from the game's own code)
and [black-myth-wukong-save-editor](https://github.com/ltkien0105/black-myth-wukong-save-editor) by ltkien0105
(`bmw-save-core.js`). We checked everything below against the user's own PS5 save (downloaded 19 Dec 2026, game
build 23672): same layout, same key, same salt, same paths. The XOR key was also found from that save on its own
before we read their work. No code was copied from either project (we read WukongMM at commit 2091187 and
ltkien0105's at a24bb6a). The level table (`EXP_TO_NEXT`) is taken from ltkien0105's, with its MIT notice at the top
of `engine/wukongformat.py`.

Status marks: ✅ checked on the user's PS5 save · 🖥 checked in the game on PC by the projects above, not yet on PS5 ·
❓ not known.

## Where it is

| Platform | File |
|---|---|
| PS5 (`PPSA23226`) | Inside the decrypted save image `sdimg_ArchiveSaveFile<n>`: `ue4savegame.dpx.sav` (1,764,532 bytes for a level-66, 49-hour save), next to `sce_sys/param.sfo` |
| PC | `b1\Saved\SaveGames\<SteamID>\ArchiveSaveFile.<n>.sav` |

`sdimg_ShareArchiveSaveFile` (data shared by every slot, 104 bytes on PS5) has the same outer layout. Its header is
`{1: SharedArchiveUid, 2: checksum, 3: 1}`, so the checksum is field 2, not field 1. `wukongformat` doesn't read it
yet. `sdimg_UserSettingSaveGame` holds the settings.

## The container ✅

The whole file is one protobuf message, with exactly one of each field:

| Field | What it is |
|---|---|
| 1 | Header (`ArchiveInfo`), plain protobuf |
| 2 | Payload: the game's data, protobuf, XOR-ed with a fixed key when header field 8 is 1. Not compressed |

**XOR.** `plain[i] = stored[i] ^ KEY[i % 8]`, counting from the payload's first byte, with
`KEY = 7B 5C DA 91 3E FC DA 37` (the game's constant `4024806562674138235`, little-endian). The key is the same on
every save and every account.

**Checksum.** Header field 1 is `lowercase_hex(MD5(stored payload ‖ "lhx2tkh6lj1wj8jmrgs3k1xb2brusehx"))`. The stored
payload is the bytes after XOR. 🖥 The game checks it on load and refuses a save that doesn't match (error 3,
"save corrupted"). So every write must recompute it, and `pack()` always does.

### Header (`ArchiveInfo`)

| Field | Name | User's PS5 save | Notes |
|---|---|---|---|
| 1 | `Md5Str` | 32 hex characters | The checksum above ✅ |
| 4 | `ArchiveVersion` | 1788 | Grows on every save; not the EXP. Keep it as it is |
| 5 | `LastSaveTime` | 1797706563 (19 Dec 2026 18:56 UTC) | Unix time ✅ |
| 6 | `CreateTime` | 1777534806 (30 Apr 2026) | Unix time |
| 7 | `ProtocolTag` | 14 | Keep it at 14 |
| 8 | `EnableEncrypt` | 1 | 1 = payload is XOR-ed |
| 9 | `ArchiveUid` | UUID | |
| 10 | `CreateBuildRevision` | 19098 | Game build the save was created on |
| 11 | `SaveBuildRevision` | 23672 | Game build it was last saved on. 🖥 The game refuses a save from a newer build (error 1). Never raise it |
| 12 | `SdkUid` | 19 digits | **Private**: the platform account (PSN account ID on PS5, SteamID on PC). Never shown or reported |
| 13 | `SharedArchiveUid` | UUID | The same as ShareArchiveSaveFile's |

## The payload (`FUStBEDArchivesData`)

Paths are field numbers from the payload's top: `.1.1.2.1` = field 1 → field 1 → field 2 → field 1. Proto3 leaves
zero values out, so a missing number means 0.

Top level: `.1` role data and statistics, `.2`–`.4` and `.6` the world (levels, quests, scene objects), `.5` a packed
list (`NeverPlaySequences`).

### Character and money

| Path | Name | User's save | Status |
|---|---|---|---|
| `.1.1.1.2` | Name | The PSN user name | ✅ **Private**: left out of `values()`. 🖥 The game rewrites it from the platform on login |
| `.1.1.1.4` | Level | 66 | ✅ (see the EXP check below) · 🖥 |
| `.1.1.2.1` | Money: repeated `{1: type, 2: value}` | `{1: 1, 2: 77913}` | Type 1 = **Will**, the only type ✅ (user confirmed 77,913 in the game) |
| `.1.1.3.2.1` | `Xp`: EXP inside the current level | 3547 | ✅ |
| `.1.1.3.2.2` | `TalenPoint`: unspent **Sparks** | 1 | ✅ (user confirmed in the game) |
| `.1.1.3.2.7` | `XpTotal`: all EXP ever earned | 188544 | ✅ |
| `.1.1.3.3` | Playthrough (1 = first run, 2 = NG+1) | 1 | ✅ (user confirmed) |
| `.1.2.1.1.2` | Total play time, seconds (float) | 176840 (49 h 7 min) | Matches a 49-hour save; user to confirm |

**EXP check ✅.** `XpTotal − Xp` is the EXP needed to reach the level: the sum of `EXP_TO_NEXT` for levels 1 to L−1.
On the user's save, 188,544 − 3,547 = 184,997, which is exactly that sum for level 66. This confirms the level, Xp and
XpTotal paths and the level table on PS5. `values()` reports it as `checks.xpMatchesLevel`.

### Bag (`.1.1.2`)

| Field | Record | User's save | Status |
|---|---|---|---|
| 1 | Money (above) | 1 entry | 🖥 |
| 2 | Item `{1: id, 2: count carried, 3: count stored}` | 121 | 🖥. "Stored" is the shrine reserve for medicines; the game refills `count` from it when you rest |
| 3 | Equipment `{1: id, 4: pick-up number, 5: packed}` | 65 | One record per piece (no count) |
| 4 | Stat pills used `{1: id, 2: number used}` | 4 (1003, 1004, 1005: 3 each; 1157: 2) | 🖥 |
| 6 | Counters (next pick-up numbers for fields 3 and 7) | | 🖥 Must stay above the numbers in use |
| 7 | Spirits `{1: id, 2: order collected}` | 29 | 🖥. Spirit level is in the id: base + 100 × level |

**Health, stamina and mana aren't stored.** 🖥 The game recalculates them on every load from the level, the stat pills
used (bag field 4), relics and gear. To raise them, the editor changes those inputs.

### Growth (`.1.1.3.2`)

| Field | What | User's save |
|---|---|---|
| 4 | Talents `{1: id, 2: level}` | 52 |
| 8 | Relics `{1: relic id 4091–4096, 3: unspent upgrade point, 4: repeated node {1: talent id, 2: 1 if unlocked}}` | 3 relics, 1 upgrade each |

## What the game checks when it loads a save (🖥, from WukongMM's notes)

1. Build: `SaveBuildRevision` above the game's build → refused (error 1).
2. Checksum mismatch → refused (error 3).
3. Payload isn't valid protobuf → refused (error 2).
4. Every ID (items, gear, talents and so on) must exist in the game's tables. Unknown item, gear or talent IDs are
   removed with a "save repaired" prompt; other unknown IDs → refused (error 4). **Numbers are not checked**: level,
   Will, EXP, sparks and counts never make it refuse a save.
5. On login it quietly fixes: Xp at or above the level's need → set to need − 1; a level outside 1–342 → EXP stops
   working for good; no Will entry → one is added at 0.

## Rules for the editor (Phase 4)

From the checks above, and the limits WukongMM and ltkien0105 tested in the game:

- Write losslessly: keep every untouched field's bytes, then recompute the checksum. `pack(unpack(x)) == x` ✅.
- Level 1–342. When the level changes, set `XpTotal = level_start_exp(level) + Xp` and keep `0 ≤ Xp < EXP_TO_NEXT[level]`.
- Will ≤ 999,999,999: stored as int64, but the shop reads it as int32.
- Sparks ≤ 9,999 (int32, added to without a check on level-up).
- Item counts ≥ 0. Add only item types that live in the bag (materials, ingredients, soaks, seeds with a warning);
  never quest items. Never add an ID the game doesn't know.
- Stat pills: only change pill types the save already has.
- Never change header fields other than the checksum.

**What `engine/wukongedit.py` does (Phase 4).**
- Level 1–342.
- EXP in the level up to the next level's need − 1 (0 at 342), lowered with the level.
- Total EXP set to `level_start_exp(level) + Xp`.
- Sparks 0–9,999 and Will 0–999,999,999.
- Item counts 0–999 and stat pills 0–99, for records the save already has; nothing is added or removed.
- A value of 0 is left out of the record, as the game itself writes it.
- Every write is verified before it is kept.
- Item and pill counts have no known in-game maximum here. Their limits are safe ones; going above what the game lets
  you carry can stop you picking up more of that item.
- Items are named and sorted by type (`engine/wukongitems.py`): names from the game's own English text, types from
  ltkien0105's catalogue, and for IDs it doesn't list, WukongMM's ID ranges. Only medicines, herbs (ingredients),
  materials, soaks and seeds can be changed. Formulas (recipes), key and story items, and anything not sorted into a type
  (quest items, map pieces, unknown IDs) are shown but locked: `check` refuses a change to them (`not_editable`).

## Copying progress into another slot (Phase 5)

**`ShareArchiveSaveFile`** (104 bytes on the user's PS5): the same two outer fields, but its header is
`{1: a UUID, 2: Md5Str of its payload (same salt), 3: 1}` and its payload (XOR-ed like a slot's) has fields 5, 6 and 7,
a few bytes each. Its UUID is the `SharedArchiveUid` (header field 13) of the user's slot 1: every slot points at the
shared save, and the shared save doesn't hold the slots' `ArchiveUid`s. ✅ (read on the user's save, 20 Dec 2026)

**What `engine/wukongsend.py` does.**
- The spare slot's new file is slot 1's file (payload as Phase 4 left it, or as downloaded), with one header field
  from the spare slot: its own `ArchiveUid` (field 9), so no two slots share one. The checksum is recomputed.
  `keepSlotId: false` copies slot 1's ID too, byte for byte, for a second test if the game refuses the first.
- Refused: two saves of different accounts (fields 12 and 13 differ); a spare slot with as much play time as the save
  going in, or more (so slot 1, the one played most, is never written over); a bad checksum on either side.
- Only the save file changes. The spare slot keeps its own `sce_sys/param.sfo`, `keystone` and `chives.json`, so the
  image is rebuilt for that slot's own save folder name.
- The PS5's backup copy of the spare slot (`sdimg_sce_bu_ArchiveSaveFile<n>`) goes back as downloaded, as upstream
  does for every image it doesn't change. ❓ Whether the PS5 or the game ever reads that copy over a good save.

## Open questions

- ❓ Whether a PC save can replace a PS5 save. The layout is the same; header field 12 holds the platform account, and
  it isn't known whether the PS5 game checks it.
- ❓ Item, pill and spirit names: the save holds only IDs. Names come from the game's tables (see the projects above);
  to be decided in Phase 4.
- ✅ Wukong on PS5 keeps more than one slot (`ArchiveSaveFile<n>`): the user's New Game (20 Dec 2026) autosaved into a
  new slot and left slot 1 alone. The new slot's image name is confirmed on the next download.
- ✅ A slot's save can be moved into another slot: slot 1's progress put in slot 2's image, with slot 2's own
  `ArchiveUid`, loads in the game on the user's PS5 (20 Dec 2026).
