# Work plan — Wukong Save Editor (Black Myth: Wukong PS5 save editor)

Fork of Save Garage (NotHGM), GPL-3.0 + NOTICE terms. Read `CLAUDE.md` first: its rules apply to every phase.
Each phase = one branch + one pull request. The user tests anything that touches the PS5 on their Windows PC.

Status key: `[ ]` to do · `[x]` done · `[?]` blocked or waiting on the user

---

## Decisions (19 Dec 2026)
- App name: **Wukong Save Editor**.
- Order: **feasibility first.** Phase 1a (minimum rebrand so it's safe to run) → Phase 2 (download + decrypt) →
  Phase 1b (full cleanup) → Phase 3 onwards. No big cleanup until we know GarlicSaves decrypts Wukong saves.
- GTA-only code is **disconnected, not deleted** (unhooked from UI and startup; files kept) to keep upstream merges
  easy. GTA artwork is still deleted (licence). Deleting the GTA code is a later decision, once the app works for Wukong.

## Phase 0 — Setup (user)
- [x] Connect GitHub (gh CLI signed in as CH4M0D, 19 Dec 2026).
- [x] Private repo https://github.com/CH4M0D/wukong-save-editor (a new private repo, not a GitHub fork: forks of public
      repos can't be private). Remotes: `origin` = ours, `upstream` = NotHGM/save-garage. `main` = upstream 83b428f.
- [x] Choose the app name and replace the placeholder in `CLAUDE.md` and this file.
- [x] Put `CLAUDE.md` at the repo root and this file at `docs/WORK_PLAN.md`.
- [x] Python 3.12 installed; project venv in `.venv` (`requirements.txt` + `requirements-dev.txt`).
- [x] PS5 firmware recorded: 14.40.
- [x] Do not update the PS5 firmware until send-back is confirmed (see Phase 5). (Data Transfer itself forced 14.42
      on 19 Dec 2026; send-back was then confirmed on 14.42 on 20 Dec 2026.)

---

## Phase 1a — Minimum rebrand (safe to run)
Branch: `phase-1a-rebrand`

All fork switches live in `engine/brand.py`.

- [x] App name in page title and header (text name + placeholder icon `ui/art/wse-icon.svg`, not Save Garage's
      wordmark/logo); attribution + "unofficial" notice + savegarage.dev/support link in footer and Credits view.
      Save Garage's Discord/Support/VIP header buttons hidden; VIP link removed from the footer.
- [x] Own data folder name `WukongSaveEditor` (app and updater both; from source it's `data/` in this repo).
- [x] Auto-updater disabled: no check thread, `autoUpdate` forced off, check/install/restart API refused, and the
      start-up update step (`bootstrap.run`) skipped.
- [x] Own GarlicSaves user agent `WukongSaveEditor/0.1.0`, `X-Client` header and sign-in device name; Velocity's too.
- [x] Save Garage hosted services off (`brand.SG_HOSTED_SERVICES`): key relay, backup service, volunteer pool, waiting
      line, even if a user opts in.
- [x] Velocity failover (third-party api.vty.dev, on by default upstream) off (`brand.VELOCITY_FAILOVER`).
- [x] Short README of our own (attribution, unofficial notice, warnings, 14.40 caveat); upstream README moved to
      `docs/UPSTREAM_README.md`.
- [x] Update row, update pill and "Update automatically" hidden (state.update is null while updates are off); footer
      shows "Version 0.1.0 (based on Save Garage 1.65.0)".
- [x] No GTA VI artwork shown: masthead art off (`NO_GTA_ART` in `ui/app.js`), Credits view keeps every credit but
      shows no pictures. (User report, 19 Dec: footer still had update controls, Credits full of GTA pictures.)
- [x] Tests: `tests/test_wse_brand.py`.

Left for Phase 1b (deliberately): deleting the GTA image files (`ui/art/*.webp`, vehicles, weapons, plates,
standouts, `ui/map/land.webp`, `assets/banner*`, `assets/screens`) together with the GTA screens that still use them,
and NOTICE's artwork section; "Save Garage"/GTA wording in screens, help and dialogs; the start-up console line
"Save Garage running: <url>" (launchers and a test read it); the tip/VIP dialog code; the 3D views reading models
from savegarage.dev; `pagecheck.py` links.

Done when
- [x] App starts from source on Windows with our name, our data folder, no updater, our user agent
      (checked here: page title, footer, `/api/state` update auto off / idle, backup and pool unavailable).
- [x] User confirms it starts on their PC (`.venv\Scripts\python engine\main.py --open`): used for every phase since.

---

## Phase 1b — Rebrand and clean up (after Phase 2 passes)
Branch: `phase-1b-cleanup` (20 Dec 2026, after Phase 5; the user chose: pictures removed and GTA features switched
off, GTA code kept; the PS5's send name renamed; the desktop app renamed, its build left for Phase 6)

Tasks
- [x] Rename the app everywhere it shows a name. Page title, footer, README and data folder: Phase 1a. Now also the
      engine's start-up line (`brand.START_LINE`), the name the PS5 lists when a save is sent back
      (`brand.TRANSFER_NAME`, passed as vendor/poc's own `DT_HOST_NAME` setting), the Windows Firewall rules
      (`Wukong Save Editor PS5 ...`; rules named `Save Garage PS5 ...` still count), the build scripts, and the GitHub
      issue and pull request templates. The pairing entry stays "Save Garage Pairing": it is fixed inside vendor/poc.
- [x] Rename the native Windows wrapper: `desktop/windows/src/WukongSaveEditor.Desktop` (namespace, exe
      "Wukong Save Editor.exe", window ID, mutexes, its own folder), `installer/WukongSaveEditor.nsi` (publisher, no
      savegarage.dev link), and `.github/workflows/windows-release.yml` (Save Garage's SignPath jobs removed; it builds
      unsigned). The names the engine reads stay (`SAVEGARAGE_*` variables, `X-SaveGarage-Token`). Not built here (no
      .NET): checked in Phase 6.
- [x] New logo/icon: a staff in front of a sun disc (`assets/icon.svg`, PNGs, `.ico`, `.icns`; `ui-lite/icon.svg`;
      the desktop app's icon). Save Garage's icon and wordmark are gone (NOTICE term 4).
- [x] README: done in Phase 1a; now also Phase 1b, the 14.42 / 14.40 notes, what's switched off, the PS5 name.
- [x] Same attribution + "unofficial" notice in the app footer and Credits view (Phase 1a, `ui-lite`).
- [x] Remove GTA VI artwork and screenshots: `ui/art` (all pictures, and its CREDITS.md), `ui/map/land.webp`,
      `assets/banner*`, `assets/scene.svg`, `assets/screens`, `docs/media`. NOTICE's artwork section and CREDITS.md say so.
- [x] Disconnect GTA-only features: the engine answers only our page's API (`WUKONG_API` in `engine/app.py`); every
      other endpoint (money, cheats, garage, missions, looks, 3D, maps, Xbox, VODKA, other platforms...) answers
      404 `not_in_this_build`. Their files stay, so upstream fixes still merge; the GTA test build is unchanged.
- [x] Disable the auto-updater (Phase 1a).
- [x] Set our own GarlicSaves user agent (Phase 1a).
- [x] Backup service and Save Garage's other hosted services off, said in the README (Phase 1a).
- [x] No Sponsor button: `.github/FUNDING.yml` (it pointed at Save Garage's payment page) removed.

Done when
- [x] App starts from source on Windows, shows our name, and the Credits view shows the attribution line (checked
      here on a spare port: "Wukong Save Editor running: ...", page title, our icon, a GTA endpoint refused).
- [x] No GTA artwork left: `tests/test_wse_brand.py` lists every tracked picture; only our icon's files are left.
- [x] Existing tests that cover the kept core still pass; tests for removed features are removed with them.

---

## Phase 2 — Download and decrypt Wukong saves (read-only)
Branch: `phase-2-download`

Tasks (code done on 19 Dec 2026; everything that needs the console is waiting for the user's test)
- [x] Replace the GTA title list with Wukong's: `PPSA23226` and `PPSA26286` (second ID unverified; log which one the
      console actually reports). Replace `is_gta_name()` with a Wukong name match ("Black Myth: Wukong").
      → `engine/wukongtitles.py` (same interface as `gtatitles`), picked by `brand.titles_module()` in `app.py` and the
      download worker. The download log says which title ID the PS5 used and flags an unconfirmed one.
- [x] Download: pair, fetch only Wukong's saves, keep the encrypted images untouched as a backup zip.
      → upstream's download path, unchanged; `keep_originals()` already keeps the untouched images (`sessions/<date>/orig`).
- [x] Remove GTA-specific checks from the image/save handling (JSAV/ASAV etc.). Check Wukong image sizes against
      `encsave.MAX_IMAGE` (32 MiB) and raise it if needed.
      → `app.py` hooks (`inner_name`, `copy_problem`, `empty_copy`, `read_slot`, `SLOT_RE`) call `engine/wukongsave.py`
      when `brand.GAME == 'wukong'`: any layout with `sce_sys/param.sfo` and a non-empty save file is accepted.
      `MAX_IMAGE` is not used on the download/decrypt path (only for opening an encrypted file on its own); the report
      says each image's size and whether it is over the limit, so we learn the real sizes first.
- [x] Decrypt each image through GarlicSaves (`Garlic.decrypt`). Handle refusals and "busy" the way Save Garage does.
      → upstream's decrypt-on-demand, unchanged (first save + one prefetch; others when the user clicks Decrypt).
- [x] Show a read-only save list: slot (from names like `sdimg_ArchiveSaveFile2`), file names and sizes inside each
      decrypted save, and whether `ue4savegame.dpx.sav` (or similar) is present.
      → new small page `ui-lite/` (about 26 KB, no images, no 3D, system fonts), served instead of `ui/`
      (`brand.UI_DIR`). Each file shows its size, first 16 bytes and what it looks like (GVAS, zlib, zeros, scrambled).
- [x] "Export decrypted save" button so the user can send a copy for Phase 3.
      → `GET /api/wukong/export?file=…`: a zip of the save's own files (`sce_sys/`, with the account ID, left out).
      Plus `GET /api/wukong/report`: title ID, images, files per save, log; no account ID, name or console address.
- [x] Unit tests with fixture files (fake PFS images, fake decrypted folders). → `tests/test_wse_phase2.py`.
- [x] Sending to the PS5 is switched off in the engine (`brand.SEND_TO_PS5 = False`: `POST /api/upload` and
      `job_upload` refuse with `send_disabled`) until Phase 5.

User test steps (in the PR description)
1. Nothing to back up first: Phase 2 only reads (the engine refuses any send to the PS5). Wukong has no manual
   saves; it saves by itself (user, 19 Dec 2026).
2. Run the app from source, sign in to GarlicSaves, pair, download.
3. Report: title ID found, number of images, decrypt result, file names inside, any error codes.

Done when
- [x] The user's real Wukong save downloads and decrypts (19 Dec 2026). Data Transfer forced the PS5 to update from
      14.40 to 14.42 first; download works on 14.42 (6 files, ~9 min, over a phone hotspot).
- [x] We know the inner file names and sizes. Nothing was sent to the PS5.

Findings (the user's report, 19 Dec 2026)
- Title ID `PPSA23226`. Six images of 21,299,200 bytes: `sdimg_ArchiveSaveFile1` (the game's progress save),
  `sdimg_ShareArchiveSaveFile`, `sdimg_UserSettingSaveGame`, and the PS5's backup copy of each (`sdimg_sce_bu_…`).
- A decrypted save holds `ue4savegame.dpx.sav`, `chives.json` (GarlicSaves' metadata, text), `sce_sys/keystone`
  and `sce_sys/param.sfo`. ArchiveSaveFile1's `ue4savegame.dpx.sav` is 1,764,532 bytes; ShareArchiveSaveFile's is
  104 bytes.
- `ue4savegame.dpx.sav` is **not** a plain GVAS file. It starts like a protobuf message: `0a 9e 01` (field 1, 158
  bytes) holding `0a 20` + a 32-character hex ID; ShareArchiveSaveFile's holds a 36-character UUID. The rest of
  ArchiveSaveFile1's file is near-random (7.6 bits/byte in the first 64 KiB): compressed or encrypted. Phase 3 starts
  there.
- Bugs found and fixed on the way: the slot cache only took GTA VI save names ('invalid cache scope'); the PS5's
  `sce_bu_` copies were listed as saves.

Stop here if GarlicSaves refuses Wukong saves; report back before any other work.

---

## Phase 3 — Map the save format (research)
Branch: `phase-3-format` (notes + a read-only parser). Started 20 Dec 2026, before Phase 1b (the user's choice).

Tasks
- [x] Check for a game-level layer on the inner file first: not GVAS, not compressed. The file is protobuf
      `{1: header, 2: payload}`; the payload is XOR-ed with a fixed 8-byte key (found from the user's save by
      frequency analysis, 19 Dec), and header field 1 is an MD5 of the stored payload plus a fixed salt, which the
      game checks on load.
- [x] Compare with PC Wukong saves and existing PC research: the PS5 file is the same format as PC's
      `ArchiveSaveFile.<n>.sav`. WukongMM and ltkien0105's black-myth-wukong-save-editor (both MIT, credited in
      `CREDITS.md`) give the key, the salt, the field names and the limits; every part we use was checked against the
      user's save. Facts only, no code copied, apart from the level table (MIT notice in `engine/wukongformat.py`).
- [ ] ~~Get two decrypted saves from the user and diff them~~: not needed for the main values, since the PC research
      gives their paths and the EXP check confirms level and EXP. Kept as the fallback if the user's in-game values
      don't match.
- [x] Map: level, EXP, sparks, Will, items (ID, carried, stored), stat pills used, spirits, talents, relics,
      playthrough, play time. Health, stamina and mana aren't stored: the game works them out from the level, stat
      pills, relics and gear.
- [x] Record each field: path, type, limits and what must change with it: `docs/wukong-save-format.md`.
- [x] Write `docs/wukong-save-format.md` and a read-only parser that prints these values: `engine/wukongformat.py`
      (`python engine/main.py --mod wukongformat <file>`), `GET /api/wukong/values`, and on the page the **Values** button
      and the **Saves on this computer** list (`GET /api/wukong/downloads`: any download kept here, no PS5 needed).

Done when
- [x] The parser reads the user's values correctly: the user confirmed level 66, Will 77,913, 1 unspent spark and
      first playthrough against the game (20 Dec 2026), on the save downloaded 19 Dec 2026.
- [x] Any game-level layer can be undone and redone byte-for-byte: `pack(unpack(x)) == x` on the user's real save
      and in `tests/test_wse_phase3.py`; after a change, `pack` recomputes the checksum.

Findings (20 Dec 2026)
- The user's save: level 66, 3,547 EXP in the level, 188,544 in total (188,544 − 3,547 = 184,997 = the EXP to reach
  level 66: the field map and the level table are right on PS5), Will 77,913, 1 spark, 121 items, 4 stat pill types,
  29 spirits, 52 talents, 3 relics, game build 23672.
- Private data in the save: the PSN user name (`.1.1.1.2`) and the PSN account ID (header field 12). `values()` and the
  page leave both out.
- Item names are only IDs in the save; names come from the game's tables (belonging to Game Science). Decide in
  Phase 4 how to show them.

---

## Phase 4 — The editor (no send-back yet)
Branch: `phase-4-editor`

Started 20 Dec 2026.

Tasks
- [x] Editor UI for the Phase 3 fields with limits taken from the game (never above in-game maximums): level 1–342,
      EXP in the level below the next level's need (total EXP kept consistent), sparks ≤ 9,999, Will ≤ 999,999,999,
      counts of items the save has ≤ 999, stat pills the save has ≤ 99 used. Health, stamina and mana through the
      level and the stat pills (each pill's stat and amount shown). Where the game has no known maximum (items, pills)
      the limit is a safe one, with a note on the page.
- [x] Every edit works on a copy: `<download>/wukong-edits/<save>/ue4savegame.dpx.sav` and `edits.json`. orig/ and dec/
      are never written. Each edit is made from the save as downloaded, so edits replace each other.
- [x] Writer: apply edits as leaf changes, recompute the checksum, then validate (`wukongedit.verify`): re-parse, the
      checksum matches, the values are exactly the expected ones, the header is unchanged but for the checksum, and
      the payload is byte for byte the same once the editable leaves are taken out.
- [x] "Export edited save" (decrypted): a zip with the edited save, the original and edits.json.
- [x] Unit tests: `tests/test_wse_phase4.py` (each field, limits, refusals, verify catching stray changes, storage,
      endpoints, the page); round trip with no edits is Phase 3's.

Done when
- [x] Edits round-trip correctly in tests and on the user's real decrypted save (the real-save test, a copy of the
      user's data through the endpoints, and the page clicked through in Edge).

Not in Phase 4 (later, if wanted): adding new items, spirits, relics, curios; item names (the save holds IDs only;
names belong to Game Science, see Phase 3's findings).

---

## Phase 5 — Encrypt and send back (riskiest)
Branch: `phase-5-send-back`

Before starting
- [x] Check Save Garage issue #126 and its latest release notes: is send-back confirmed on 14.40 (or the user's current
      firmware)? Pull in any fix from upstream. If it's still broken, stop and tell the user.
      (20 Dec 2026) #126 closed: 14.40.00.05 confirmed working; stalls were 2.4 GHz Wi-Fi, fixed by 5 GHz or a cable.
      #634 (14.42) open; the maintainer puts failures after the update down to the free GarlicSaves queue. Upstream's
      newest release is 1.66.0 and our base (83b428f) already has all of it, so there's nothing to pull in.
- [x] Found in upstream's notes (engine/removedsaves.py): Data Transfer sends a game's saves back as one package, the
      PS5 takes it only once that game's saves are deleted on it, and afterwards holds exactly what was sent. So the
      real save (slot 1) goes back too, byte for byte as downloaded; only the spare slot changes.

Tasks
- [x] Put slot 1's progress (Phase 4's edited copy, or as downloaded) into the spare slot: `engine/wukongsend.py`,
      `POST /api/wukong/copy-to-slot`, written as upstream's edited folder (`mod/<image>/`) with its encrypt mark.
      Undo: upstream's `POST /api/restore {"slot": ...}` (checked on a copy of the real download).
- [x] Encrypt the edited save to the user's account through GarlicSaves (as Save Garage does at send-back): upstream's
      `POST /api/send-prep`, wired to "Get ready to send" (20 Dec 2026: done in about 30 s).
- [x] Before the transfer: check the images (`GET /api/wukong/send-check`): PFS magic, whole 64 KiB blocks, size vs
      the downloaded image, the changed slot different from it, and every other image byte for byte as downloaded.
      Title and account: the encrypt is made for the account in the slot's own param.sfo (upstream), not checked again.
- [x] Send back through Data Transfer using Save Garage's unchanged transfer code. Tick only User data, never console
      settings (Save Garage 1.61.0 behaviour). Wired to "Send to PS5" (upstream's `/api/upload`); refused while
      `brand.SEND_TO_PS5` is off.
- [x] Clear safety steps in the UI (step 5's list): PS Plus cloud backup first (the user took PS Plus for it) and the app's untouched copy
      of the download. Wukong has no manual saves, so find out in Phase 3 whether it has separate save slots
      (ArchiveSaveFile.0-N on PC) that could serve as a spare.
- [x] Log the console's data-channel requests (as Save Garage 1.52.0 does) so failures can be reported upstream:
      upstream's send writes them to `<download>/upload/dt-source.log`, unchanged.

User test steps
1. No PS Plus: back up the whole PS5 to a USB drive (Settings > System > Back Up and Restore) if possible, and keep
   the app's backup zip of the original download.
2. Make one small edit (e.g. a little Will), on a spare save slot if Phase 3 found one.
3. Send back. Report any error code (NW-…, CE-…).
4. Load the edited save in Wukong; check the value, save in-game, reload.

Done when
- [x] Send-back works on 14.42 (20 Dec 2026): all Wukong saves deleted on the PS5, the package sent (7 of 7 files),
      slot 1 back as it was and slot 2 holding slot 1's progress (unedited); both load at level 66.
- [x] An edited save loads in Wukong on the user's PS5 (20 Dec 2026): slot 1's edited copy (Will 9,999,999, 80 sparks,
      stat pills 1003/1004/1005/1157 at 10) put into slot 2 and sent; slot 2 loads with every change, a spark spent in
      the game works (the game saved). Slot 1 came back unchanged.
- [x] Survives quitting to the title screen and loading slot 2 again (user, 20 Dec 2026: the edits stay, and the
      spark spent in the game is kept, 80 → 79).
- [x] Sending switched on in the code (`brand.SEND_TO_PS5`), the user's go; the page's step 5 lists what the tests
      taught: back up to PS Plus first, delete Wukong's saved data, User data only, never the power button.

---

## Phase 6 — Release
Branch: `phase-6-release`

- [x] README guide with steps, screenshots of our app only (taken on made-up saves: docs/screenshots), warnings and
      the firmware notes; credits; Save Garage's community files (SECURITY, CONTRIBUTING, CODE_SIGNING, CITATION)
      rewritten for this project; docs/README.md says which docs are ours (20 Dec 2026).
- [x] Windows build: the workflow builds it, unsigned (20 Dec 2026, run 50607375657, first try): the app folder, the
      portable zip and `WukongSaveEditor-0.1.0-windows-x64-setup.exe`. Fixed first: the app packs `ui-lite` (it had only
      the GTA page), file names and the installer carry our version (`appVersion` 0.1.0), no Save Garage relay token,
      installer art drawn from our icon and name.
- [x] The user installs it on their PC and the app opens, downloads, edits and sends back (20 Dec 2026). Fixed on the
      way: a spare slot's own edited copy can go back into it (copy-to-slot from a spare into itself).
- [x] Version 1.0.0. The installer's `SITE` (Apps & features links) and `brand.PROJECT_URL` are this repository
      (the User-Agent stays `WukongSaveEditor/<version>`, Save Garage's shape). The page shown when the page's files are missing (engine/pagecheck.py) names us, not Save Garage.
- [x] Repository public, release v1.0.0 with the installer and `SHA256SUMS.txt`, built by the workflow from the
      tagged commit. Private vulnerability reporting on (SECURITY.md).
- [x] The PS5 showed "Save Garage Pairing" when pairing (built into vendor/poc). Since 1.0.1 it shows "Wukong Save
      Editor Pairing": `engine/wukongpair.py` runs vendor/poc's `dt_pair` unchanged under our name (26 Dec 2026).
- [x] Licence items from `CLAUDE.md` checked once more (20 Dec 2026): NOTICE kept and shipped; the attribution line in
      the README, the footer and the Credits view (tests); unofficial in the README and the app; our name and icon
      everywhere a user sees, the PS5 pairing name aside; savegarage.dev/support next to the attribution; no money
      links; source public at the release's tag.
- [ ] Tell the Save Garage developer and the GarlicSaves Discord about the project.
- [x] Plan for staying in sync with upstream Save Garage (transfer and GarlicSaves fixes): on a branch,
      `git fetch upstream` and `git merge upstream/main`; keep our side of `engine/brand.py`, `ui-lite/`, the
      `wukong*.py` hooks and `WUKONG_API`; run both test passes (ours, then upstream's with `WSE_TEST_GAME=gta`) and
      compare upstream's failures with the last run; test a download on a real PS5 before a release.

---

## Open questions
- Does GarlicSaves accept Wukong saves through the same API Save Garage uses? (Phase 2)
- Is `PPSA26286` a real Wukong title ID, and which one does the user own? (Phase 2)
- Does the inner save have its own encryption/compression/checksum? (Phase 3)
- Does send-back work on firmware 14.40 for the user's console? (Phase 5, Save Garage #126)
- May forks use Save Garage's backup service and volunteer worker pool? (Ask NotHGM; Phase 1)
