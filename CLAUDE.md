# CLAUDE.md — Wukong Save Editor (Black Myth: Wukong PS5 save editor)

## What this project is
A free, open-source save editor for **Black Myth: Wukong on PS5**, for consoles that are not jailbroken.
It is a fork of **Save Garage** by NotHGM (https://github.com/NotHGM/save-garage), which does the same for GTA VI.
We keep Save Garage's approach and swap the GTA VI parts for Wukong:

1. The PC pairs with the PS5 through the console's built-in **Data Transfer** feature.
2. It downloads the encrypted Wukong save images.
3. **GarlicSaves** decrypts them (and supplies the live keys the PS5 asks for during the transfer).
4. The app edits the inner save (health/stamina/mana, Will, items, level/sparks/skill points).
5. GarlicSaves re-encrypts the save to the user's account, and the app sends it back through Data Transfer.

The work plan, with phases, tasks and done-checks, is in `docs/WORK_PLAN.md`. Always work on the phase the user names.
Agreed order: Phase 1a (minimum rebrand) → Phase 2 (download + decrypt) → Phase 3 (save format; the user chose it
before Phase 1b on 20 Dec 2026) → Phase 1b (full cleanup) → Phase 4 onwards.
GTA-only code is disconnected, not deleted (user's choice in Phase 1b, 20 Dec 2026): the Wukong build answers only
`WUKONG_API` in `engine/app.py` (404 `not_in_this_build` otherwise); GTA pictures are deleted. Add a new endpoint the
page uses to `WUKONG_API`, or it is refused (a test checks the page against it).

## Non-negotiable rules
- **Licence.** GPL-3.0 plus the additional terms in `NOTICE` (section 7). Keep `NOTICE`. Keep this exact line, unchanged
  and visible, in the README, the app footer and the Credits view:
  `Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)`
  Say clearly in the README and the app that this is a modified, unofficial version, not made or supported by NotHGM.
  Never use the name "Save Garage" or its logo for our app. Keep credits for every author listed in `NOTICE`/`CREDITS.md`.
  Keep a link to https://savegarage.dev/support next to the attribution (their request).
- **No money.** No donation or payment links that use the Save Garage or NotHGM names, and never repoint their support links.
- **Nothing is sent to the PS5 before Phase 5**, and in Phase 5 only after the user explicitly says so.
  Phases 1–4 are read-only towards the console.
- **Never touch the transfer protocol framing** (vendor/poc, the data-channel body or its framing). The Save Garage
  maintainer warns that a failed send-back may not be harmless in every case. Reuse it as it is.
- **Back up before every change.** The original downloaded images are kept untouched; every edit works on a copy.
- **No GTA VI artwork or GTA-only features** in our app (the artwork is Rockstar's and not covered by the GPL).
- **Identify as our app** to GarlicSaves (`garlic.user_agent`), never as Save Garage. Don't add load on GarlicSaves
  beyond what one user's save needs: no polling loops tighter than Save Garage's, no bulk jobs.
- **No real PS5 in this environment.** Anything that talks to the console is tested by the user on their Windows PC.
  Write code so it can be unit-tested with fixture files, and give the user short, exact test steps.
- One branch and one pull request per phase. Never push to `main` directly.

## Facts we rely on (and how sure we are)
| Fact | Status |
|---|---|
| Wukong PS5 title ID `PPSA23226` | Confirmed (PlayStation Store, all regions checked; the user's real download, 19 Dec 2026) |
| Second title ID `PPSA26286` | **Unverified** (from a search summary). Support it; confirm on a real download |
| Save images | **Confirmed** (real download, 19 Dec 2026): `sdimg_ArchiveSaveFile1`, `sdimg_ShareArchiveSaveFile`, `sdimg_UserSettingSaveGame`, plus the PS5's backup copy of each (`sdimg_sce_bu_<name>`, not decrypted as saves). Each image 21,299,200 bytes (under `encsave.MAX_IMAGE`) |
| Inner file `ue4savegame.dpx.sav` | **Confirmed** (Phase 2). Not a GVAS file: protobuf `{1: header, 2: payload}` |
| Game-level layer | **Confirmed** (Phase 3, 20 Dec 2026): payload XOR-ed with a fixed 8-byte key, no compression; header field 1 = salted MD5 of the stored payload, checked by the game on load. Same as PC. See `docs/wukong-save-format.md` |
| Field map (level, Will, sparks, EXP, items, stat pills) | Level, Will, sparks, playthrough **confirmed** by the user against the game (20 Dec 2026); EXP matches the level table. Items, stat pills, spirits, relics from PC research (WukongMM, ltkien0105, both MIT), same paths on PS5 |
| PC `.sav` can be swapped into a PS5 save | **Unverified**. Same layout; header field 12 holds the platform account (PSN account ID: private) |
| User's PS5 firmware | **14.42** (`14420001`; Data Transfer forced the update on 19 Dec 2026, was 14.40) |
| Download works on 14.42 | **Confirmed** on the user's PS5 (19 Dec 2026): pair, power button, 6 files in ~9 min over a phone hotspot |
| Download works on 14.40.00.05 | Confirmed in Save Garage README |
| Send-back on 14.40 / 14.42 | 14.40.00.05 **confirmed working** upstream (#126 closed 6 Dec 2026: stalls fixed by 5 GHz Wi-Fi or a cable). 14.42 **confirmed on the user's PS5** (20 Dec 2026): all 7 images of Wukong's package sent, the game loads both slots. Upstream #634 (14.42) is still open; the maintainer puts those failures down to the free GarlicSaves queue. Our fork has all of upstream 1.66.0's send-back code (base 83b428f) |
| User has a PS Plus account | **Yes since 20 Dec 2026** (was No on 19 Dec): Wukong's saved data uploaded to PS Plus cloud storage before the first send-back, as the safety net, with auto-sync to be off during the test. Also the app's untouched copy of the downloaded images |
| Wukong has manual saves | **No** (user, 19 Dec 2026): it saves by itself |
| Wukong on PS5 has separate save slots | **Yes** (user, 20 Dec 2026): a New Game autosaved into a new slot and left the first one alone. Its image name (`sdimg_ArchiveSaveFile2`?) is confirmed on the next download. Plan for Phase 5: put slot 1's progress (edited) into this second slot; slot 1 itself is never edited |
| Data Transfer sends back the game's whole save folder | **From upstream** (engine/removedsaves.py; GTA VI): one package per title; the PS5 takes it only once that game's saves are deleted on it ("nothing to receive" otherwise), and then holds exactly the images sent. So slot 1 goes back too, byte for byte as downloaded (`wukongsend.check_transfer` proves it). Whether deleting only slot 2 is enough on Wukong is **untested** |
| A slot's progress copied into another slot loads | **Yes** (user, 20 Dec 2026): slot 1 (level 66) put into slot 2 with slot 2's own ArchiveUid, sent back with all Wukong saves deleted first; both slots load at level 66 |
| Edited save loads on PS5 | **Yes** (user, 20 Dec 2026): Will 9,999,999, 80 sparks, 4 stat pills at 10, in slot 2; a spark spent in the game works |
| Send-back steps on the PS5 | Learned 20 Dec 2026: never press the PS5's power button during a send (the app presses the sending side's; pressing it put the PS5 in rest mode and ended the first try, 0 of 7 files); in Data Transfer tick **User data** only, never Console Settings |
| PS5 can delete one Wukong slot | **No** (user, 20 Dec 2026): Settings › Saved Data (PS5) › Delete offers Wukong's saved data as one item, no per-slot choice |
| User has a GarlicSaves account | Yes |
| User's computer | Windows PC on the same network as the PS5 |

## Our own files
- `engine/brand.py`: name, version, data folder name, user agent, attribution text, and the switches
  `UPDATES_ENABLED`, `SG_HOSTED_SERVICES`, `VELOCITY_FAILOVER` (all off). Change fork behaviour here first.
  Also `SEND_TO_PS5` (on since Phase 5, 20 Dec 2026, after the user's go), `GAME` ('wukong'), `UI_DIR` ('ui-lite'),
  `TRANSFER_NAME` (what the PS5 lists when a save is sent back; vendor/poc's `DT_HOST_NAME` setting) and `START_LINE`
  (the start-up line the desktop window waits for). `VERSION` (ours, 1.0.0 first public release; keep the desktop
  `.csproj`/`app.manifest` in step) and `PROJECT_URL` (this repository, public since 1.0.0, 20 Dec 2026).
  `PAIR_NAME` ("Wukong Save Editor Pairing", what the PS5 lists while pairing): set by `engine/wukongpair.py`, which runs
  vendor/poc's `dt_pair` unchanged with `HOST_NAME` and `emit` replaced (user's choice, 26 Dec 2026; the GTA build
  still runs `poc.dt_pair`).
- Releases: run the "Windows build (unsigned)" workflow on `main` after the merge, then publish its installer with
  `SHA256SUMS.txt` as a GitHub release tagged `v<VERSION>` on that commit. README screenshots come from made-up saves
  only (`docs/screenshots`), never the user's.
- `engine/wukongtitles.py`: Wukong's title IDs (same interface as `gtatitles`). `engine/wukongsave.py`: read-only
  listing of a decrypted save, the report and the export zip. Both used through hooks in `engine/app.py`.
- `engine/wukongformat.py`: the save file's layout (unpack/pack, lossless, checksum) and read-only `values()`;
  `GET /api/wukong/values` (the open download, or `download=<console>/<date>` for any kept here) and
  `GET /api/wukong/downloads` (no PS5 needed). Layout and sources: `docs/wukong-save-format.md`.
- `engine/wukongedit.py`: Phase 4 edits (check limits, write leaves, verify) to a copy in
  `<download>/wukong-edits/<save>/`; `POST /api/wukong/edit`, `POST /api/wukong/edit/reset`,
  `GET /api/wukong/edit/export`. Never writes orig/ or dec/.
- `engine/wukongsend.py`: Phase 5: one slot's progress into another slot (`transplant`: payload as is, the target's
  own ArchiveUid kept, refused for another account or a target with as much play time) and the transfer checked image
  by image against orig/ (`check_transfer`); `POST /api/wukong/copy-to-slot` (writes upstream's `mod/<image>/` and
  its encrypt mark, never dec/ or orig/), `GET /api/wukong/send-check`. Undo is upstream's `POST /api/restore
  {"slot": ...}`; encrypting is upstream's `POST /api/send-prep`; sending is upstream's `/api/upload` (refused if
  `brand.SEND_TO_PS5` is ever switched off). A slot copied into before is a known spare (may be written over again);
  a slot copied from is the real save, never written over by another slot (`wukong_spares`, `protected_save`). Any slot's own edited copy may go back into it, even the only save or a slot copied from (user, 26 Dec 2026: no spare-only rule for same-slot sends).
- `engine/wukongitems.py`: item names and types for the edit page (`itemInfo` in `/api/wukong/values`); only
  `EDITABLE` types can be changed, recipes, key/story items and unknown IDs are locked (`not_editable`).
- `engine/wukongtheme.py`: the player's own pictures (any JPEG/PNG/WebP in the data folder's `theme/`) in the page's
  header and between the steps; `GET /api/wukong/theme`, `GET /api/wukong/theme/picture`. The app ships no game pictures.
  Page look: dark ink-and-gold (`ui-lite/style.css`), header art `ui-lite/hero.svg`, Archivo font in `ui-lite/fonts` (OFL).
- `ui-lite/`: the small page the engine serves (no images, no 3D). `ui/` is upstream's GTA page, no longer served,
  its pictures deleted (Phase 1b). Our icon: `assets/icon.svg` (PNGs, `.ico`, `.icns` rendered from it), `ui-lite/icon.svg`.
- `tests/test_wse_brand.py`: guards the fork's identity, switches and attribution. `tests/test_wse_phase2.py`: Phase 2.
  `tests/test_wse_phase3.py`: Phase 3, `tests/test_wse_phase4.py`: Phase 4, `tests/test_wse_phase5.py`: Phase 5, `tests/test_wse_theme.py`: the pictures (set `WSE_REAL_SAVE` to a real save to run
  their real-save tests; never commit one).
  `tests/conftest.py` turns `SEND_TO_PS5` on for upstream's tests only (they drive fake consoles).
- Baseline: 4 upstream test files can't load on Windows here (3 need `numpy` for GTA maps, 1 is macOS-only), and
  about 290 upstream tests fail on untouched upstream on this PC too (compare against the `D:\BMW-baseline` worktree).
- Tests run in two passes:
  1. Our own, Wukong build: `.venv\Scripts\python -m pytest -q tests/test_wse_brand.py tests/test_wse_phase2.py tests/test_wse_phase3.py tests/test_wse_phase4.py tests/test_wse_phase5.py tests/test_wse_theme.py`
  2. Upstream's, GTA VI build (`WSE_TEST_GAME=gta`, our tests skipped):
     `set WSE_TEST_GAME=gta` then `.venv\Scripts\python -m pytest -q -n 4 --continue-on-collection-errors tests`
  Upstream's tests leave `*.zip` files in the working folder: delete them, never commit them.
- Long test runs go in the background and write their output to a fixed log, first line `STARTED <unix time>`:
  `.test-logs\gta.txt` (upstream's) or `.test-logs\wse.txt` (ours), gitignored. The user watches the progress
  live in a VS Code terminal with `powershell -ExecutionPolicy Bypass -File tools\wse-watch-tests.ps1` (percent done,
  time so far, rough time left). Tell them when a run starts, and how long the last one took.

## Where things are in Save Garage (checked at commit 83b428f, 19 Dec 2026; line numbers approximate)
- `engine/gtatitles.py`: `KNOWN` (GTA VI title IDs), `is_gta_name()`, `read()`. Picks which titles are downloaded.
- `engine/app.py`: `GTA_TITLES` (~line 134); download job passes `'titles': GTA_TITLES` to the download worker
  (~line 5900); GarlicSaves client `G = garlic.Garlic(...)` (~line 239); config and sign-in load at import
  (`DATA`, `CFG`, `stored_signin`).
- `engine/garlic.py`: class `Garlic` (~line 1361); `Garlic.decrypt(image_path, out_dir, on_status)` (~line 2469) is
  generic, not GTA-specific. Errors subclass `GarlicError` (`GarlicRefused`, `Unavailable`, `BadResult`).
- `engine/encsave.py`: `is_image()` (PFS magic `0x01332A0B` at offset 0x08, whole 64 KiB blocks);
  `MAX_IMAGE = 32 MiB` — **check Wukong image sizes against this limit.** Also GTA-specific checks (JSAV/ASAV).
- `engine/main.py`: `--mod <module>` runs a module in the same interpreter (handy for test scripts).
- `engine/bootstrap.py` + updater: installs official Save Garage releases — must be disabled or repointed.
- `docs/transfer-network.md`: how the Data Transfer catalogue (`app_info_tbl`, `users_savedata_tbl`) works.
- `vendor/poc`: GarlicTransfer by earthonion (PS5 Data Transfer code). Don't modify.
- `desktop/windows`: native Windows wrapper (C# WebView2, `SaveGarage.Desktop`, NSIS installer `SaveGarage.nsi`),
  added in 83b428f; built by `.github/workflows/windows-release.yml` with gated SignPath signing for Save Garage.
  Renamed in Phase 1b to `desktop/windows/src/WukongSaveEditor.Desktop` and `installer/WukongSaveEditor.nsi`, not built
  yet (no .NET here; Phase 6). Their SignPath jobs are removed from the workflow; never reuse their signing setup.
- Run from source: `python -m venv .venv`, `.venv\Scripts\pip install -r requirements.txt`,
  `.venv\Scripts\python engine\main.py --open` (Python 3.10+, curl).

Re-check these against the current fork before editing; Save Garage changes daily.

## Working style
- Before a phase: read the files it touches, list the planned changes, then make them.
- After a phase: run the existing tests (`python -m pytest -q`), add tests for new code, update `docs/WORK_PLAN.md`
  checkboxes, and write the PR description with exact test steps for the user.
- When something needs the user's console, stop and ask; don't guess at console behaviour.
