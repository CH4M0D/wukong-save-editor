# Wukong Save Editor

A free, open-source save editor for **Black Myth: Wukong on PS5**, for consoles that are not jailbroken.

**Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)**

> **Unofficial.** Wukong Save Editor is a modified, unofficial version of Save Garage. It is not made or supported by
> NotHGM, so please don't ask the Save Garage team for help with it.
> To support the people who made Save Garage: https://savegarage.dev/support

Not made, approved or endorsed by Game Science, Sony Interactive Entertainment, Rockstar Games or Take-Two Interactive.

## Status: early development, not ready to use

It can edit a copy of a save and send it back to the PS5 into a spare save slot (tested on one PS5, system software 14.42). The work is in phases (see [docs/WORK_PLAN.md](docs/WORK_PLAN.md)):

1. **Phase 1a (done):** our own name, data folder and GarlicSaves identity; Save Garage's updater and hosted
   services switched off.
2. **Phase 2 (done, tested on a real PS5):** download and decrypt a Wukong save from the PS5 and list what is inside
   it, read-only, on a small new page (no images, no 3D). Sending to the PS5 is switched off in the engine.
3. **Phase 3 (done, values confirmed in the game):** read the save's values (level, Will, sparks, EXP, items, stat
   pills), read-only. The format is described in [docs/wukong-save-format.md](docs/wukong-save-format.md), with thanks
   to the PC projects credited in [CREDITS.md](CREDITS.md).
4. **Phase 4 (done):** edit level, EXP, sparks, Will, item counts and stat pills (which set
   health, stamina and mana). Edits go to a copy on this computer, checked before it is kept; the downloaded save is
   never changed, and nothing is sent to the PS5.
5. **Phase 5 (done, tested on a real PS5 on 14.42):** put your progress (edited or not) into a spare save slot, such
   as a New Game started for it, and send it back. Your real save goes back to the PS5 exactly as it was downloaded,
   checked file by file. The PS5 only takes saves back once Wukong's saved data is deleted on it, so back up to PS
   Plus cloud storage first. The steps are on the page.

## How it works

Like Save Garage, it uses the PS5's own **Data Transfer** feature to copy the save to your PC. **GarlicSaves** decrypts
it (and re-encrypts it to your account before it goes back). The app edits the save in between. Nothing is installed on
the PS5.

## Warnings

- Editing saves may break Sony's terms of service. Use it for **single-player saves only** and at your own risk.
- **Back up first.** The app keeps the original download untouched. Black Myth: Wukong has no manual saves (it saves
  by itself), so a full PS5 backup is the safety net before anything is sent back.
  With PS Plus, upload the save to cloud storage too; without it, back up the PS5 to a USB drive
  (Settings > System > Back Up and Restore) before anything is sent back.
- **Firmware 14.40:** downloading works. Sending a save back has **not been confirmed** on 14.40 (see Save Garage issue
  #126, errors NW-102232-0, CE-112069-9, CE-120064-3). Don't update your PS5 firmware while this is being tested.

## Differences from Save Garage

- Its own data folder: it never shares Save Garage's settings, GarlicSaves sign-in, pairing or backups.
- It names itself to GarlicSaves as `WukongSaveEditor`, never as Save Garage.
- The automatic updater is off (it installs official Save Garage releases).
- Save Garage's hosted services (key relay, backup service, volunteer PS5 pool, waiting line) are off: they belong to
  Save Garage and we haven't asked to use them. The third-party Velocity failover is off too. If GarlicSaves is busy,
  the job waits or fails instead of going elsewhere.
- A small page of its own (`ui-lite/`) instead of Save Garage's GTA VI page. Save Garage's page and its GTA VI
  features stay in the source for now, unused, and will be removed.

## Run from source (Windows)

Needs Python 3.10 or newer and curl.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python engine\main.py --open
```

## Credits and licence

Free software under the GNU GPL v3 with the additional terms in [NOTICE](NOTICE) (section 7); see [LICENSE](LICENSE).
Save Garage © 2026 NotHGM. Everyone credited by Save Garage is listed in [CREDITS.md](CREDITS.md) and in the app's
Credits view. Save Garage's original README is kept in [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md).
