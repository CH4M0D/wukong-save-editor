# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Everything that makes this fork Wukong Save Editor rather than Save Garage, in one place.

Wukong Save Editor is a modified, unofficial version of Save Garage. It is not made or supported by NotHGM. The rest of
the engine reads its name, its data folder, how it identifies itself to GarlicSaves, and which of Save Garage's own
online services it may use from here, so a merge from upstream touches as few lines of theirs as possible."""
import os
import re

APP_NAME = 'Wukong Save Editor'
APP_ID = 'WukongSaveEditor'                 # no spaces: the User-Agent product token and the data folder name
VERSION = '1.0.2'                           # our own version; engine/app.py's VERSION stays upstream's (see below)
# The fork's own repository (public since the first release, Phase 6): the installer's links and the page shown when
# the page's files are missing (pagecheck). Never Save Garage's.
PROJECT_URL = 'https://github.com/CH4M0D/wukong-save-editor'
RELEASES_URL = PROJECT_URL + '/releases'

# The licence's attribution line (NOTICE, section 7). Shown unchanged in the README, the app footer and the Credits view.
ATTRIBUTION = 'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)'
UNOFFICIAL = ('Wukong Save Editor is a modified, unofficial version of Save Garage. '
              'It is not made or supported by NotHGM.')
SG_SUPPORT_URL = 'https://savegarage.dev/support'     # Save Garage's own support page: linked as it is, never repointed

# The name the PS5 lists in Data Transfer when this app sends a save back (DT_HOST_NAME of vendor/poc's dt_source: 1 to
# 32 printable ASCII characters). Upstream sends 'Save Garage'.
TRANSFER_NAME = APP_NAME
# The name the PS5 lists in Data Transfer while pairing. vendor/poc's dt_pair has "Save Garage Pairing" built in; the
# Wukong build runs it through engine/wukongpair.py, which sets this name (the same host-name line as TRANSFER_NAME,
# 1 to 32 printable ASCII characters) without changing vendor/poc (user's choice, 26 Dec 2026).
PAIR_NAME = APP_NAME + ' Pairing'
# The line the engine prints once it serves the page; the desktop window waits for it (StartWatch.cs).
START_LINE = APP_NAME + ' running: '

# The per-user data folder of a packaged build. Never Save Garage's own ('SaveGarage'): the two apps must not share
# settings, a GarlicSaves sign-in, a PS5 pairing or backups.
DATA_DIR_NAME = APP_ID

# The automatic updater installs official Save Garage releases (engine/updater.py, engine/bootstrap.py). Off until we
# publish our own signed releases (docs/WORK_PLAN.md, Phase 1b / 6).
UPDATES_ENABLED = False

# Save Garage's own hosted services: the key relay and backup service, the volunteer PS5 pool and the waiting line at
# savegarage.dev. Off until NotHGM says forks may use them (docs/WORK_PLAN.md, open questions).
SG_HOSTED_SERVICES = False

# The Velocity failover (engine/velocity.py) sends a save to a third-party service (api.vty.dev) when GarlicSaves is
# busy. Upstream has it on by default; here it is off until the user chooses otherwise.
VELOCITY_FAILOVER = False

# Sending a save back to the PS5 (POST /api/upload). Off in phases 1 to 4, which were read-only towards the console
# (CLAUDE.md). On since Phase 5, after the user said so and the first send-backs worked on their PS5 (20 Dec 2026).
# Off again refuses every send (send_disabled) and nothing else changes.
SEND_TO_PS5 = True

# The game this build edits. 'wukong': Black Myth: Wukong on PS5 (wukongtitles, wukongsave). 'gta' keeps Save Garage's
# GTA VI handling, which stays in the tree, disconnected, so upstream fixes still merge. WSE_TEST_GAME=gta is for the
# test run only: upstream's tests (GTA VI saves, GTA page) run against the code they were written for, and the fork's
# own tests (tests/test_wse_*.py) run in a separate pass without it (tests/conftest.py). Nothing else reads it.
GAME = 'gta' if os.environ.get('WSE_TEST_GAME') == 'gta' else 'wukong'
GAME_NAME = 'Black Myth: Wukong' if GAME == 'wukong' else 'Grand Theft Auto VI'

# The web page the engine serves: 'ui-lite' (our small page, Phase 2) or 'ui' (Save Garage's full GTA VI page).
UI_DIR = 'ui-lite' if GAME == 'wukong' else 'ui'


def titles_module():
    """The module that says which PS5 title IDs are the game's: wukongtitles, or upstream's gtatitles."""
    if GAME == 'wukong':
        import wukongtitles
        return wukongtitles
    import gtatitles
    return gtatitles


_VERSION_RE = re.compile(r'[0-9A-Za-z.+-]{1,32}')


def user_agent(version=VERSION):
    """Our User-Agent for GarlicSaves and any other service: 'WukongSaveEditor/<version>', the same shape as Save
    Garage's own 'SaveGarage/<version>' (GarlicSaves sees nothing new but the name; upstream's tests check that shape).
    Never Save Garage's. Nothing about the user or the computer."""
    v = str(version or '')
    return '%s/%s' % (APP_ID, v) if _VERSION_RE.fullmatch(v) else APP_ID
