<p align="center"><img src="docs/art/banner.png" width="100%" alt="Wukong Save Editor: save editor for Black Myth: Wukong on PS5"></p>

<p align="center">
  <a href="https://github.com/CH4M0D/wukong-save-editor/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/CH4M0D/wukong-save-editor?style=for-the-badge&labelColor=1c1a14&color=d9a441&label=release"></a>
  <a href="https://github.com/CH4M0D/wukong-save-editor/releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/CH4M0D/wukong-save-editor/total?style=for-the-badge&labelColor=1c1a14&color=d9a441&label=downloads"></a>
  <a href="LICENSE"><img alt="Licence: GPL-3.0 with additional terms" src="https://img.shields.io/badge/licence-GPL--3.0-a3311f?style=for-the-badge&labelColor=1c1a14"></a>
  <a href="NOTICE"><img alt="Additional terms in NOTICE" src="https://img.shields.io/badge/terms-NOTICE-a3311f?style=for-the-badge&labelColor=1c1a14"></a>
  <br>
  <img alt="PS5" src="https://img.shields.io/badge/PS5-no%20jailbreak-f0c75e?style=for-the-badge&labelColor=1c1a14&logo=playstation&logoColor=white">
  <img alt="Windows 10 and 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-f0c75e?style=for-the-badge&labelColor=1c1a14&logo=windows&logoColor=white">
  <img alt="Tested on PS5 system software 14.42" src="https://img.shields.io/badge/tested%20on-14.42-f0c75e?style=for-the-badge&labelColor=1c1a14">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-f0c75e?style=for-the-badge&labelColor=1c1a14&logo=python&logoColor=white">
</p>

<p align="center">A free, open-source save editor for <b>Black Myth: Wukong on PS5</b>.<br>
No jailbreak needed. Runs on your Windows PC.</p>

<p align="center"><a href="https://github.com/CH4M0D/wukong-save-editor/releases/latest"><img alt="Download for Windows" src="https://img.shields.io/badge/%E2%AC%87%20Download-for%20Windows-a3311f?style=for-the-badge&logo=windows&logoColor=white&labelColor=1c1a14"></a></p>

**Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)**

> **Unofficial.** Wukong Save Editor is a modified, unofficial version of Save Garage.
> It is not made or supported by NotHGM, so please don't ask the Save Garage team for help with it; open an
> [issue here](https://github.com/CH4M0D/wukong-save-editor/issues) instead.
> To support the people who made Save Garage: https://savegarage.dev/support

Not made, approved or endorsed by Game Science, Sony Interactive Entertainment, Rockstar Games or Take-Two Interactive.

![Editing a save: level, sparks, Will and stat pills](docs/screenshots/3-edit.png)

## ✨ What it does

- **Downloads** your Wukong saves from the PS5 to your PC through the PS5's own **Data Transfer** feature.
  Nothing is installed on the PS5.
- **Edits** a copy of a save:

  | Value | Range |
  |---|---|
  | Level (and EXP, kept in step with the level) | 1 to 342 |
  | Sparks (not spent yet) | 0 to 9,999 |
  | Will | 0 to 999,999,999 |
  | Stat pills used (these set max health, mana and stamina) | 0 to 99 each |
  | Items you already carry: medicines, herbs, materials, soaks, seeds | 0 to 999 each |

  Recipes, key and story items, and items the app doesn't know yet are shown but locked, so the story can't break.
- **Sends it back** into the same slot, or puts one slot's progress into another. Every slot you didn't pick goes
  back to the PS5 byte for byte as it was downloaded, and the app checks every file before it sends anything.
- Keeps an untouched copy of everything it downloads, on your PC.

Health, stamina and mana aren't stored in the save. The game works them out from your level and the stat pills
you've used, so change those.

## 🧰 What you need

- A **PS5** with Black Myth: Wukong and at least one save. Tested on system software **14.42**. Save Garage, which this
  app is based on, reports 14.40 working too.
- A **Windows 10 or 11 PC** on the **same network** as the PS5. A cable or 5 GHz Wi-Fi works best for sending back.
- A **[GarlicSaves](https://garlicsaves.com)** account (the free one works). GarlicSaves decrypts the save for you and encrypts it
  again for your account.
- **PS Plus** (strongly recommended), so you can back up your save to cloud storage first.

## 📦 Install

1. Download `WukongSaveEditor-<version>-windows-x64-setup.exe` from the
   [latest release](https://github.com/CH4M0D/wukong-save-editor/releases/latest).
2. Run it. The installer isn't code-signed yet, so Windows SmartScreen may say *"Windows protected your PC"*. Click
   **More info**, then **Run anyway**. To check your download, compare its SHA-256 with the `SHA256SUMS.txt` in the
   release (PowerShell: `Get-FileHash .\WukongSaveEditor-*-setup.exe`).
3. It installs for your Windows user only, with no administrator rights. Start **Wukong Save Editor** from the Start menu.
4. If Windows Firewall asks, allow it on **private networks**. The PS5 has to reach the app.

<a id="how-to-use-it"></a>

## 🎮 How to use it

![The start of the page: sign in, pick your PS5, download](docs/screenshots/1-start.png)

### 🛡️ Before you start (once)

1. **A spare slot (optional).** You can edit any slot, even your only save. For the first try you may want a slot you
   can lose: in Wukong, choose **New Game** from the title screen and play until it autosaves. Wukong puts it in a new
   slot (for example `ArchiveSaveFile2`) and leaves your current save alone.
2. **Back up.** With PS Plus: Settings › Saved Data and Game/App Settings › Saved Data (PS5) › Console Storage ›
   Upload to Cloud Storage › Black Myth: Wukong. Then turn off **Auto-Sync Saved Data** until you've checked the result.

### 1️⃣ Sign in to GarlicSaves

Click **Sign in**, open the link it shows and enter the code. The app uses your GarlicSaves account only to decrypt and
encrypt your save.

### 2️⃣ Pair with your PS5

Click **Find my PS5** (or type its IP address), then **Pair**. On the PS5 open **Settings › System › System Software ›
Data Transfer** and pick **"Wukong Save Editor Pairing"**. You only pair once.

### 3️⃣ Download your saves

Click **Download**. When the app asks, press the PS5's power button **briefly** (about one second, don't hold it).
The PS5 asks for this to allow the transfer. It takes a few minutes. Your saves on the PS5 aren't changed.

What the app is doing, and its log, stay in a panel at the bottom of the window. **Hide log** folds it away.

![Your saves, decrypted on the PC, with the log panel at the bottom](docs/screenshots/7-log.png)

**Your own pictures (optional):** put your own PS5 screenshots (`.jpg`, `.png` or `.webp`) in the `theme` folder inside
the app's data folder (`%LOCALAPPDATA%\WukongSaveEditor\theme` on Windows). The first one fills the header, the rest
go between the steps. The app ships no game pictures.

### 4️⃣ Edit

Click **Values** next to a save, change what you want, and click **Save edits to a copy**. The downloaded save is
never changed. **Undo all edits** puts the copy back. Type in **Search items** to find an item by name, number or
type.

![Searching the items: herbs, with one changed](docs/screenshots/4-items.png)

### 5️⃣ Pick the slot your edits go into

**Same slot:** pick the slot you edited in **both** lists (for example from `ArchiveSaveFile1` into
`ArchiveSaveFile1`), tick **use my edited copy**, and click **Put progress into this slot**. Its own edited copy goes
back into it. This works for any slot, even your only save.

**Another slot:** pick a save in **From** and a spare slot in **into**. The spare slot gets that save's progress, and
the save you picked in **From** goes back *as downloaded*.

The table shows what will go back: the slot you picked *changed*, everything else *as downloaded*. **Undo** puts the
slot back as it was downloaded.

![Step 5: one slot gets the progress, everything else goes back as downloaded](docs/screenshots/5-send.png)

### 6️⃣ Send it back

1. Click **Get ready to send**. GarlicSaves encrypts the changed slot for your account.
2. On the PS5, delete Wukong's saved data: Settings › Saved Data and Game/App Settings › Saved Data (PS5) › Console
   Storage › Delete › Black Myth: Wukong. The PS5 only takes saves back when none are on it, and it deletes them all
   together. You uploaded a backup before you started.
3. **Don't start Wukong now.** It would make a new save, and then the PS5 says there's nothing to receive.
4. Click **Send to PS5**. On the PS5 open **Data Transfer** and pick **"Wukong Save Editor"**. Tick **User data** only,
   never Console Settings.
5. **Don't press the PS5's power button while it sends.** The app presses it for the sending side. Pressing it on the
   PS5 puts it in rest mode and ends the transfer.
6. When every file has arrived, the PS5 restarts. Load the slot you edited, play until the game saves, then load it
   again.

![The send-back steps, as the app shows them](docs/screenshots/6-send-steps.png)

## 🩹 Troubleshooting

| Problem | What to do |
|---|---|
| The PS5 can't find the app when pairing | Same network for both, no guest Wi-Fi or VPN. Windows network set to **Private**, app allowed through the firewall, **Network discovery** on. A phone hotspot for both is a quick test. More in [docs/transfer-network.md](docs/transfer-network.md). |
| The PS5 says there's nothing to receive | Wukong's saved data must be deleted on the PS5 first, and Wukong must not be started before the send. |
| The send stops partway | Use a cable or 5 GHz Wi-Fi, keep the PS5 awake, and don't touch its power button. Then send again. |
| GarlicSaves is slow or busy | The job waits for GarlicSaves. Try again later. |
| Something else | Open an [issue](https://github.com/CH4M0D/wukong-save-editor/issues) with the app's version and the job's **Details** log. Remove your PSN name and IP addresses from it first. |

## ⚠️ Warnings

- Editing saves may break Sony's terms of service. Use it for **single-player saves only** and at your own risk.
- Black Myth: Wukong has no manual saves. Back up to PS Plus cloud storage before you send anything back.
- Values far above what the game would ever give can have side effects. Going over the carry limit of an item, for
  example, can stop you picking up or buying more of it.

## 🔒 Privacy

The app runs on your PC and talks to your PS5 over your home network. The only online service it uses is
GarlicSaves: it sends GarlicSaves the save images to decrypt and encrypt, signed in with your own account, and names
itself `WukongSaveEditor` there. Save Garage's own online services, its automatic updater and the third-party Velocity
failover are switched off. There are no analytics and no tracking. The report the app can make for bug reports leaves out your account
ID and your PS5's address.

## 🧑‍💻 Run from source

Needs Python 3.10 or newer and curl.

```
git clone https://github.com/CH4M0D/wukong-save-editor.git
cd wukong-save-editor
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python engine\main.py --open
```

Tests: `.venv\Scripts\python -m pip install -r requirements-dev.txt`, then
`.venv\Scripts\python -m pytest -q tests/test_wse_brand.py tests/test_wse_phase2.py tests/test_wse_phase3.py tests/test_wse_phase4.py tests/test_wse_phase5.py`.
The save format is described in [docs/wukong-save-format.md](docs/wukong-save-format.md). [docs/README.md](docs/README.md)
lists the rest of the docs.

## 🔀 Differences from Save Garage

- Edits **Black Myth: Wukong** instead of GTA VI, on a small page of its own. Save Garage's GTA VI features are
  switched off (their code stays in the source, unused, so fixes from Save Garage still merge), and its GTA VI artwork,
  screenshots, banner and logo are removed.
- Its own name, icon and data folder: it never shares Save Garage's settings, GarlicSaves sign-in, pairing or backups.
- It names itself to GarlicSaves as `WukongSaveEditor`, never as Save Garage.
- The automatic updater (which installs official Save Garage releases), Save Garage's hosted services and the
  Velocity failover are off. New versions are on this repository's [releases](https://github.com/CH4M0D/wukong-save-editor/releases).
- The PS5 lists it as **"Wukong Save Editor"** when it sends a save back. Pairing still shows **"Save Garage
  Pairing"**: that name is fixed in the transfer code, which this app reuses unchanged.
- No "Sponsor" button: this project asks for no money.

## 🙏 Credits

This app exists because of other people's work. Thank you all.

| Who | What |
|---|---|
| **[Save Garage](https://github.com/NotHGM/save-garage)** by [NotHGM](https://github.com/NotHGM) and contributors | The whole app this is built on: the PS5 Data Transfer flow, the GarlicSaves client, the local engine and the Windows app. Support it at https://savegarage.dev/support |
| **[GarlicTransfer](https://github.com/earthonion/GarlicTransfer)** by [earthonion](https://github.com/earthonion) | The PS5 Data Transfer code (`vendor/poc`) and the GarlicSaves sign-in flow. |
| **[GarlicSaves](https://garlicsaves.com)** | Decrypts and re-encrypts PS5 saves and provides the Data Transfer keys. |
| **[gta6-save-editor](https://github.com/CoreyLyu76/gta6-save-editor)** by [CoreyLyu76](https://github.com/CoreyLyu76) | Where Save Garage started: the local service and the GarlicSaves client. |
| **[WukongMM](https://github.com/aloneGtz/WukongMM)** contributors (MIT) | Research into the Wukong save format: checksum, XOR key, field paths, and item ID ranges. |
| **[black-myth-wukong-save-editor](https://github.com/ltkien0105/black-myth-wukong-save-editor)** by [ltkien0105](https://github.com/ltkien0105) (MIT) | The level/EXP table, notes on stat pills, relics and spirits, and the item names and types. |

Everyone else Save Garage credits (its contributors, translators, researchers, and the libraries and services it uses)
is listed in full in [CREDITS.md](CREDITS.md) and in the app's **Credits and licence** view.

## 📜 Licence

Free software under the GNU GPL v3 with the additional terms in [NOTICE](NOTICE) (section 7); see [LICENSE](LICENSE).
Save Garage © 2026 NotHGM and contributors. Save Garage's original README is kept in
[docs/UPSTREAM_README.md](docs/UPSTREAM_README.md).

Black Myth: Wukong is a trademark of its owners. PlayStation and PS5 are trademarks of Sony Interactive Entertainment.
This project is not affiliated with either.

<p align="center"><img src="docs/art/footer.png" width="100%" alt=""></p>
