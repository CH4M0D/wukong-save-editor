# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Phase 1a (docs/WORK_PLAN.md): what makes this fork Wukong Save Editor and keeps it apart from Save Garage.

- Our own name and User-Agent to GarlicSaves, never Save Garage's (CLAUDE.md).
- Our own data folder, so the two apps never share a sign-in, a pairing, settings or a staged update.
- The updater (it installs official Save Garage releases) never checks or installs anything.
- Save Garage's hosted services (relay, backup, pool, waiting line) and the third-party Velocity failover are off.
- The exact attribution line and the "unofficial" notice in the README, the footer and the Credits view."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

import brand      # noqa: E402
import garlic     # noqa: E402
import updater    # noqa: E402

ATTRIBUTION = 'Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)'
UNOFFICIAL = 'Wukong Save Editor is a modified, unofficial version of Save Garage. It is not made or supported by NotHGM.'


def visible_text(html):
    """The text of an HTML fragment with its tags taken out, whitespace folded (what a reader sees)."""
    import re
    return ' '.join(re.sub(r'<[^>]+>', '', html).split())


class Identity(unittest.TestCase):
    def test_attribution_constant_is_exact(self):
        self.assertEqual(brand.ATTRIBUTION, ATTRIBUTION)
        self.assertEqual(brand.UNOFFICIAL, UNOFFICIAL)
        self.assertEqual(brand.SG_SUPPORT_URL, 'https://savegarage.dev/support')

    def test_user_agent_is_ours(self):
        for ua in (brand.user_agent(), garlic.user_agent('1.2.3'), garlic.user_agent(None), garlic.USER_AGENT):
            self.assertTrue(ua.startswith('WukongSaveEditor'), ua)
            self.assertNotIn('SaveGarage', ua)
            self.assertNotIn('save-garage', ua)
        self.assertEqual(garlic.user_agent('1.2.3').split(' ')[0], 'WukongSaveEditor/1.2.3')
        self.assertEqual(garlic.user_agent('bad version!'), 'WukongSaveEditor')

    def test_client_header_and_device_name_are_ours(self):
        g = garlic.Garlic.__new__(garlic.Garlic)
        g.user_agent = garlic.user_agent('0.1.0')
        self.assertEqual(g.client_header(), 'X-Client: WukongSaveEditor/0.1.0')
        g.user_agent = 'SaveGarage/1.65.0 (+https://github.com/NotHGM/save-garage)'   # never passed on as it is
        self.assertEqual(g.client_header(), 'X-Client: WukongSaveEditor')
        self.assertEqual(garlic.DEVICE_NAME, 'Wukong Save Editor')

    def test_velocity_user_agent_is_ours(self):
        import velocity
        v = velocity.VelocityCrypt(version='0.1.0')
        self.assertEqual(v.user_agent, 'WukongSaveEditor-Velocity/0.1.0')


class DataFolder(unittest.TestCase):
    def test_never_save_garages_folder(self):
        self.assertEqual(brand.DATA_DIR_NAME, 'WukongSaveEditor')
        with patch.dict(os.environ, {'LOCALAPPDATA': r'C:\Users\x\AppData\Local'}):
            for plat in ('windows', 'macos', 'linux'):
                d = updater.data_dir('/somewhere', True, platform=plat)
                self.assertEqual(d.name, 'WukongSaveEditor', plat)
        self.assertEqual(updater.data_dir('/somewhere', False), Path('/somewhere') / 'data')


class AppSwitches(unittest.TestCase):
    """The fork's switches as engine/app.py applies them (imports the app, as tests/test_backup_service.py does)."""

    @classmethod
    def setUpClass(cls):
        import app
        cls.app = app

    def test_defaults(self):
        self.assertFalse(brand.UPDATES_ENABLED)
        self.assertFalse(brand.SG_HOSTED_SERVICES)
        self.assertFalse(brand.VELOCITY_FAILOVER)

    def test_data_folder_and_user_agent(self):
        app = self.app
        self.assertNotEqual(app.DATA.name, 'SaveGarage')
        if app.DESKTOP:
            self.assertEqual(app.DATA.name, 'WukongSaveEditor')
        self.assertTrue(app.G.user_agent.startswith('WukongSaveEditor/'))

    def test_updater_never_runs(self):
        app = self.app
        self.assertFalse(app.UPDATER.auto)
        self.assertIsNone(app.UPDATER.thread)                       # importing the app started no check
        # main() isn't run here: its guard around UPDATER.start() is checked in the source
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        self.assertIn('    if brand.UPDATES_ENABLED:                       # Wukong Save Editor: never checks', src)
        main_src = (ROOT / 'engine' / 'main.py').read_text('utf-8')
        self.assertIn('if brand.UPDATES_ENABLED:', main_src)       # the update step (bootstrap.run) is skipped

    def test_hosted_services_off_even_when_opted_in(self):
        app = self.app
        with patch.dict(app.CFG, {app.POOL_SETTING: {'keys': True, 'crypt': True}, app.LINE_SETTING: True}), \
                patch.dict(os.environ, {'SAVEGARAGE_QUEUE': '1'}):
            self.assertFalse(app.pool_keys_allowed())
            self.assertFalse(app.pool_crypt_allowed())
            self.assertFalse(app.line_on())
        with patch('relayworker.load_token', return_value='0' * 64):    # even with a release token
            self.assertIsNone(app._relay_keys())
            self.assertIsNone(app._backup_service())

    def test_page_gets_no_update_row_and_our_version(self):
        app = self.app
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        self.assertIn("s['update'] = update_state() if brand.UPDATES_ENABLED else None", src)
        self.assertIn("s['app'] = {'name': brand.APP_NAME, 'version': brand.VERSION}", src)
        js = (ROOT / 'ui' / 'app.js').read_text('utf-8')
        self.assertIn("if (!u) { setHidden(box, true); return; }", js)          # upstream: no state.update, no row
        self.assertIn("if (!u || window.SG_DEMO) { setHidden(pill, true); return; }", js)
        self.assertIn("if (S.state && S.state.update === null) { toast(", js)  # Help's Check for updates
        self.assertIn("Version ${st.app.version} (based on Save Garage ${st.version})", js)
        self.assertEqual(app.brand.VERSION, '0.1.0')

    def test_velocity_failover_off(self):
        with patch.dict(os.environ, {'SAVEGARAGE_VELOCITY': 'on'}):
            self.assertFalse(self.app.velocity_failover_on())
            self.assertIsNone(self.app._velocity_crypt())


class Attribution(unittest.TestCase):
    def test_readme(self):
        readme = (ROOT / 'README.md').read_text('utf-8')
        self.assertIn(ATTRIBUTION, readme)
        self.assertIn('modified, unofficial version of Save Garage', readme)
        self.assertIn('not made or supported by', readme)
        self.assertIn('https://savegarage.dev/support', readme)
        self.assertIn('CREDITS.md', readme)
        self.assertTrue((ROOT / 'NOTICE').is_file())

    def test_footer(self):
        html = (ROOT / 'ui' / 'index.html').read_text('utf-8')
        foot = html[html.index('<footer'):html.index('</footer>')]
        text = visible_text(foot)
        self.assertIn(ATTRIBUTION, text)
        self.assertIn(UNOFFICIAL, text)
        self.assertIn('href="https://savegarage.dev/support"', foot)
        self.assertNotIn('savegarage.dev/vip', foot)
        self.assertIn('<title>Wukong Save Editor</title>', html)
        self.assertNotIn('art/wordmark.svg', html)                 # never Save Garage's logo for our app
        self.assertNotIn('href="art/icon.svg"', html)
        for pill in ('discord-pill', 'support-pill', 'vip-pill'):  # Save Garage's own Discord, tips and VIP: hidden
            tag = html[html.index('id="%s"' % pill) - 40:html.index('id="%s"' % pill) + 40]
            self.assertIn(' hidden', tag, pill)

    def test_credits_view(self):
        js = (ROOT / 'ui' / 'app.js').read_text('utf-8')
        view = js[js.index('  function viewCredits() {'):]
        view = view[:view.index('<div class="credits">')]
        self.assertIn("Based on Save Garage by NotHGM (${outLink('https://github.com/NotHGM/save-garage', "
                      "'https://github.com/NotHGM/save-garage')})", view)
        self.assertIn(UNOFFICIAL, view)
        self.assertIn("outLink('https://savegarage.dev/support'", view)


class NoGtaArtShown(unittest.TestCase):
    """GTA VI artwork is Rockstar's (CLAUDE.md): not in the masthead or the Credits view. The files themselves go with
    the GTA screens in Phase 1b."""

    def test_masthead(self):
        html = (ROOT / 'ui' / 'index.html').read_text('utf-8')
        self.assertIn('<div class="mast-art" aria-hidden="true" hidden>', html)
        js = (ROOT / 'ui' / 'app.js').read_text('utf-8')
        self.assertIn('  const NO_GTA_ART = true;', js)
        body = js[js.index('  function mastArt(step) {'):]
        self.assertTrue(body.split('\n')[1].strip().startswith('if (NO_GTA_ART) return;'))

    def test_credits_keep_the_names_not_the_pictures(self):
        js = (ROOT / 'ui' / 'app.js').read_text('utf-8')
        view = js[js.index('  function viewCredits() {'):js.index('<section aria-labelledby="cr-missions">')]
        self.assertIn("${NO_GTA_ART ? '' : `<img src=\"art/${kind}/", view)
        self.assertIn("${NO_GTA_ART ? '' : CREDIT_ART.map(", view)
        self.assertIn('ART.credits.weapons', view)                         # the credits themselves stay


if __name__ == '__main__':
    unittest.main()
