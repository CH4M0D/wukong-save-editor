# Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
# GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Phase 1a (docs/WORK_PLAN.md): what makes this fork Wukong Save Editor and keeps it apart from Save Garage.

- Our own name and User-Agent to GarlicSaves, never Save Garage's (CLAUDE.md).
- Our own data folder, so the two apps never share a sign-in, a pairing, settings or a staged update.
- The updater (it installs official Save Garage releases) never checks or installs anything.
- Save Garage's hosted services (relay, backup, pool, waiting line) and the third-party Velocity failover are off.
- The exact attribution line and the "unofficial" notice in the README, the footer and the Credits view.

Phase 1b (clean-up):
- No GTA VI artwork and no Save Garage logo left in the tree; our own icon.
- Save Garage's GTA VI features switched off in the engine (WUKONG_API), our page's API all answered.
- The PS5 lists us as Wukong Save Editor when sending; the desktop app, installer, release workflow (no Save Garage
  signing) and firewall rules carry our name; no Sponsor button."""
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
        self.assertEqual(brand.user_agent('1.2.3'), 'WukongSaveEditor/1.2.3')            # Save Garage's shape, our name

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
        self.assertEqual(app.brand.VERSION, '1.0.4')

    def test_sign_in_step_shows_priority(self):
        """1.0.4: a GarlicSaves Priority pass shows as a label next to "Signed in as", with its end time when known."""
        app, now = self.app, 1_800_000_000
        kept = {'supporter': True, 'until': now + 3600.0, 'at': now - 60.0, 'username': 'player'}
        a = {'username': 'player', 'kept': kept}
        self.assertEqual(app.priority_until(a, now), now + 3600)
        self.assertIsNone(app.priority_until(a, now + 7200))                          # over
        self.assertIsNone(app.priority_until(dict(a, username='other'), now))         # kept for another account
        self.assertIsNone(app.priority_until({'username': 'player', 'kept': dict(kept, supporter=False)}, now))
        self.assertIsNone(app.priority_until(None, now))
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        self.assertIn("'priorityUntil': priority_until(a) if prio is True else None", src)
        html = (ROOT / 'ui-lite' / 'index.html').read_text('utf-8')
        self.assertIn('<span id="garlic-prio" class="chip" hidden></span>', html)
        js = (ROOT / 'ui-lite' / 'app.js').read_text('utf-8')
        self.assertIn("const prio = g.signedIn && !g.refused && g.priority === true;", js)
        self.assertIn("'Priority until '", js)
        css = (ROOT / 'ui-lite' / 'style.css').read_text('utf-8')
        self.assertIn('.chip[hidden] { display: none; }', css)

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
    """GTA VI artwork is Rockstar's (CLAUDE.md): not in the masthead or the Credits view (Phase 1a); the files
    themselves are gone since Phase 1b (NoGtaArtLeft)."""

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


def tracked(*paths):
    """The files git tracks under paths (the whole tree without), relative, with forward slashes."""
    import subprocess
    try:
        out = subprocess.run(['git', 'ls-files', '--', *paths], cwd=ROOT, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        raise unittest.SkipTest('git is needed to list the tracked files')
    return [f for f in out.stdout.splitlines() if (ROOT / f).exists()]


class NoGtaArtLeft(unittest.TestCase):
    PICTURES = ('.webp', '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.avif', '.svg', '.ico', '.icns')
    OURS = {'assets/icon.svg', 'assets/icon.ico', 'assets/icon.icns', 'ui-lite/icon.svg', 'ui-lite/hero.svg',
            'desktop/windows/src/WukongSaveEditor.Desktop/Assets/app.ico',
            'desktop/windows/src/WukongSaveEditor.Desktop/Assets/icon-256.png'} | {
            'assets/icon-%d.png' % n for n in (16, 32, 48, 64, 128, 256, 512)} | {
            'docs/screenshots/%s.png' % n for n in ('1-start', '3-edit', '4-items', '5-send', '6-send-steps', '7-log')} | {
            'docs/art/%s.%s' % (n, e) for n in ('banner', 'footer') for e in ('svg', 'png')}
    # docs/screenshots: the README's, of our own page on made-up saves (Phase 6), never a GTA VI or Save Garage picture

    def test_only_our_own_pictures(self):
        pictures = {f for f in tracked() if f.lower().endswith(self.PICTURES) and not f.startswith('tests/')}
        self.assertEqual(pictures - self.OURS, set())

    def test_our_icon(self):
        icon = (ROOT / 'assets' / 'icon.svg').read_text('utf-8')
        self.assertIn("Wukong Save Editor icon (GPL-3.0, this project's own drawing)", icon)
        self.assertEqual((ROOT / 'ui-lite' / 'icon.svg').read_text('utf-8'), icon)
        self.assertEqual((ROOT / 'desktop/windows/src/WukongSaveEditor.Desktop/Assets/app.ico').read_bytes(),
                         (ROOT / 'assets' / 'icon.ico').read_bytes())

    def test_notice_says_so(self):
        notice = (ROOT / 'NOTICE').read_text('utf-8')
        self.assertIn('removed it\nall (Phase 1b, 20 Dec 2026): this copy contains no GTA VI artwork.', notice)
        self.assertIn('ADDITIONAL TERMS (GNU General Public License version 3, section 7)', notice)   # terms kept


class GtaFeaturesOff(unittest.TestCase):
    def setUp(self):
        import app
        from test_wse_phase2 import request
        self.app, self.request = app, request

    def test_gta_api_refused(self):
        for method, path in (('GET', '/api/xbox/status'), ('GET', '/api/vodka/status'), ('GET', '/api/platform/status'),
                             ('GET', '/api/offline-backups'), ('POST', '/api/patch'), ('POST', '/api/local-open'),
                             ('POST', '/api/garage/buildpreset-preview'), ('POST', '/api/xbox-cloud/start'),
                             ('POST', '/api/outfit-art'), ('POST', '/api/local-enc/inspect')):
            code, _, body = self.request(method, path, {})
            self.assertEqual((code, body), (404, b'{"error": "not_in_this_build"}'), path)

    def test_our_api_answered(self):
        code, _, _ = self.request('GET', '/api/state')
        self.assertEqual(code, 200)
        code, _, body = self.request('POST', '/api/wukong/edit', {})
        self.assertNotIn(b'not_in_this_build', body)

    def test_page_uses_only_this_builds_api(self):
        import re
        js = (ROOT / 'ui-lite' / 'app.js').read_text('utf-8')
        used = set(re.findall(r"""['`](/api/[a-zA-Z0-9/_-]+)""", js))
        self.assertGreater(len(used), 20)
        self.assertEqual(used - self.app.WUKONG_API, set())
        for cs in (ROOT / 'desktop/windows/src/WukongSaveEditor.Desktop').glob('*.cs'):
            self.assertEqual(set(re.findall(r'"(/api/[a-zA-Z0-9/_-]+)', cs.read_text('utf-8'))) - self.app.WUKONG_API,
                             set(), cs.name)

    def test_gta_build_keeps_everything(self):
        with patch.object(brand, 'GAME', 'gta'):
            self.assertTrue(self.app.in_this_build('/api/xbox/status'))
        self.assertFalse(self.app.in_this_build('/api/xbox/status'))
        self.assertTrue(self.app.in_this_build('/index.html'))


class OurNameEverywhere(unittest.TestCase):
    def test_missing_files_page_is_ours(self):
        import pagecheck
        html = pagecheck.page(['app.js'])
        self.assertIn('<title>Wukong Save Editor</title>', html)
        self.assertIn('https://github.com/CH4M0D/wukong-save-editor/releases', html)
        for theirs in ('Save Garage', 'savegarage.dev', 'NotHGM'):
            self.assertNotIn(theirs, html)

    def test_ps5_lists_us_when_sending(self):
        self.assertEqual(brand.TRANSFER_NAME, 'Wukong Save Editor')
        name = brand.TRANSFER_NAME.encode('ascii')                 # vendor/poc dt_source: 1-32 printable ASCII
        self.assertTrue(1 <= len(name) <= 32 and all(0x20 <= b < 0x7F for b in name))
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        self.assertIn('"DT_HOST_NAME": brand.TRANSFER_NAME,', src)
        self.assertNotIn('"DT_HOST_NAME": "Save Garage"', src)
        html = (ROOT / 'ui-lite' / 'index.html').read_text('utf-8')
        self.assertIn('pick “Wukong Save Editor”', html)
        self.assertIn('“Wukong Save Editor Pairing”', html)
        self.assertNotIn('Save Garage Pairing', html)
        js = (ROOT / 'ui-lite' / 'app.js').read_text('utf-8')
        self.assertNotIn('Save Garage Pairing', js)
        self.assertNotIn('pick “Save Garage”', js)
        self.assertIn('“Wukong Save Editor”', js)                      # the send's own reminder

    def test_ps5_lists_us_when_pairing(self):
        # vendor/poc's dt_pair, unchanged, run under our name (engine/wukongpair.py, user's choice 26 Dec 2026)
        import json
        sys.path.insert(0, str(ROOT / 'vendor'))
        import wukongpair
        from poc import dt_pair
        self.assertEqual(brand.PAIR_NAME, 'Wukong Save Editor Pairing')
        self.assertEqual(dt_pair.HOST_NAME, b'Save Garage Pairing')              # vendor/poc as it is
        with patch.object(dt_pair, 'HOST_NAME', dt_pair.HOST_NAME), patch.object(dt_pair, 'emit', dt_pair.emit):
            wukongpair.install()
            self.assertEqual(dt_pair.HOST_NAME, b'Wukong Save Editor Pairing')
            reply = dt_pair.discovery_reply(b'SRCH', '192.168.1.2', '14420001', 1004)    # what the PS5 lists
            self.assertIn(b'\nhost-name:Wukong Save Editor Pairing\n', reply)
            out = []
            with patch('builtins.print', lambda *a, **k: out.append(a[0])):
                dt_pair.emit('status', message='Pairing listener ready. Select Save Garage Pairing on the PS5.')
            self.assertEqual(json.loads(out[0])['message'],
                             'Pairing listener ready. Select Wukong Save Editor Pairing on the PS5.')
        src = (ROOT / 'engine' / 'app.py').read_text('utf-8')
        self.assertIn("spawn(['wukongpair' if brand.GAME == 'wukong' else 'poc.dt_pair', '-']", src)

    def test_start_line(self):
        self.assertEqual(brand.START_LINE, 'Wukong Save Editor running: ')
        self.assertIn('print(brand.START_LINE + url, flush=True)', (ROOT / 'engine' / 'app.py').read_text('utf-8'))
        watch = (ROOT / 'desktop/windows/src/WukongSaveEditor.Desktop/StartWatch.cs').read_text('utf-8')
        self.assertIn('private const string Running = "Wukong Save Editor running: ";', watch)

    def test_desktop_and_build_files_renamed(self):
        import re
        allowed = re.compile(r'SAVEGARAGE_[A-Z_]+|X-SaveGarage-Token')
        for f in tracked('desktop', 'scripts', '.github'):
            text = allowed.sub('', (ROOT / f).read_text('utf-8', errors='replace'))
            self.assertNotIn('SaveGarage', text, f)
            if f.startswith('desktop/'):                 # .github's templates name Save Garage only to say it isn't us
                self.assertNotIn('Save Garage', text.replace('Save Garage\'s', '').replace('(Save Garage)', ''), f)
        self.assertFalse((ROOT / '.github' / 'FUNDING.yml').exists())          # no Sponsor button
        nsi = (ROOT / 'desktop/windows/installer/WukongSaveEditor.nsi').read_text('utf-8')
        self.assertIn('!define SITE "https://github.com/CH4M0D/wukong-save-editor"', nsi)
        self.assertNotIn('savegarage.dev', nsi)
        self.assertNotIn('"Publisher" "NotHGM"', nsi)
        self.assertNotIn('Edit your GTA VI', nsi)
        flow = (ROOT / '.github/workflows/windows-release.yml').read_text('utf-8')
        self.assertNotIn('\n  sign:', flow)                     # Save Garage's SignPath signing: never reused
        self.assertNotIn('SIGNPATH_API_TOKEN', flow)

    def test_installer_compares_our_version(self):
        # 1.0.0's setup compared the engine's version in app\build.json (1.65.0) with its own (1.0.0), took the
        # installed copy for newer and kept its old app\ folder: the new window ran the old engine and page
        import re
        nsi = (ROOT / 'desktop/windows/installer/WukongSaveEditor.nsi').read_text('utf-8')
        body = nsi.split('Function ${UN}sgAppVersion', 1)[1].split('FunctionEnd', 1)[0]
        self.assertIn('\'"appVersion": "\'', body)
        self.assertNotIn('\'"version": "\'', body)
        self.assertNotIn('sgEngineVersion', nsi)
        decide = nsi.split("; what's installed already", 1)[1].split('${VersionCompare}', 1)[0]
        self.assertIn('Call sgAppVersion', decide)
        self.assertNotIn('ReadRegStr', decide)              # earlier setups wrote the engine's version in DisplayVersion
        assemble = (ROOT / 'desktop/windows/tools/assemble.py').read_text('utf-8')
        self.assertIn("'appVersion': app_version", assemble)
        self.assertIn("(app / 'engine' / 'brand.py')", assemble)
        flow = (ROOT / '.github/workflows/windows-release.yml').read_text('utf-8')
        self.assertIn("['appVersion']", flow)               # setup's VERSION is ours too
        desk = ROOT / 'desktop/windows/src/WukongSaveEditor.Desktop'
        self.assertIn('<Version>%s</Version>' % brand.VERSION, (desk / 'WukongSaveEditor.Desktop.csproj').read_text('utf-8'))
        self.assertIn('version="%s.0"' % brand.VERSION, (desk / 'app.manifest').read_text('utf-8'))
        self.assertRegex(brand.VERSION, r'^\d+\.\d+\.\d+$')
        self.assertIn('version: %s\n' % brand.VERSION, (ROOT / 'CITATION.cff').read_text('utf-8'))

    def test_firewall_rules(self):
        import winfirewall
        self.assertTrue(winfirewall.RULE_TCP.startswith('Wukong Save Editor PS5 '))
        self.assertTrue(winfirewall.RULE_UDP_PUBLIC.startswith('Wukong Save Editor PS5 '))
        self.assertIn('Save Garage PS5', winfirewall.OLD_PREFIXES)    # rules made before Phase 1b still count


if __name__ == '__main__':
    unittest.main()
