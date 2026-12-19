# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Everything that makes this fork Wukong Save Editor rather than Save Garage, in one place.

Wukong Save Editor is a modified, unofficial version of Save Garage. It is not made or supported by NotHGM. The rest of
the engine reads its name, its data folder, how it identifies itself to GarlicSaves, and which of Save Garage's own
online services it may use from here, so a merge from upstream touches as few lines of theirs as possible."""
import re

APP_NAME = 'Wukong Save Editor'
APP_ID = 'WukongSaveEditor'                 # no spaces: the User-Agent product token and the data folder name
VERSION = '0.1.0'                           # our own version; engine/app.py's VERSION stays upstream's (see below)
# The fork's own repository. None until the user's GitHub fork exists (docs/WORK_PLAN.md, Phase 0); the User-Agent then
# carries no URL rather than pointing at Save Garage's.
PROJECT_URL = None

# The licence's attribution line (NOTICE, section 7). Shown unchanged in the README, the app footer and the Credits view.
ATTRIBUTION = 'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)'
UNOFFICIAL = ('Wukong Save Editor is a modified, unofficial version of Save Garage. '
              'It is not made or supported by NotHGM.')
SG_SUPPORT_URL = 'https://savegarage.dev/support'     # Save Garage's own support page: linked as it is, never repointed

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

_VERSION_RE = re.compile(r'[0-9A-Za-z.+-]{1,32}')


def user_agent(version=VERSION):
    """Our User-Agent for GarlicSaves and any other service: 'WukongSaveEditor/<version>', with the project URL once
    there is one. Never Save Garage's. Nothing about the user or the computer."""
    v = str(version or '')
    token = '%s/%s' % (APP_ID, v) if _VERSION_RE.fullmatch(v) else APP_ID
    return '%s (+%s)' % (token, PROJECT_URL) if PROJECT_URL else token
