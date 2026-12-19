# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""1.56.0: a download decrypts one more save in the background (app.request_decrypt). A test that ends while one still
runs would have it finish during the next test, so each test waits for it to end."""
import os
import sys

import pytest

# 1.57.0: no test asks savegarage.dev for the 3D models' grant (engine/assetgrant.py), even in a checkout that has a
# relay.token; tests/test_assetgate_157.py gives the engine its own asker.
os.environ.setdefault('SAVEGARAGE_ASSET_GRANT_URL', 'off')


@pytest.fixture(autouse=True)
def _no_save_left_decrypting():
    yield
    app = sys.modules.get('app')
    if app is not None and hasattr(app, 'decrypts_idle'):
        app.decrypts_idle(10)


# Wukong Save Editor: engine/brand.py keeps sending to the PS5 off until Phase 5 (POST /api/upload and job_upload refuse
# with send_disabled). Upstream's send-back tests drive fake consoles, so they run with it on; the fork's own tests
# (test_wse_*.py) see the real setting.
@pytest.fixture(autouse=True)
def _upstream_send_on(request, monkeypatch):
    if os.path.basename(str(request.fspath)).startswith('test_wse_'):
        yield
        return
    engine = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
    if engine not in sys.path:
        sys.path.append(engine)                 # after the test's own paths, so nothing else is imported differently
    import brand
    monkeypatch.setattr(brand, 'SEND_TO_PS5', True)
    yield


# Wukong Save Editor: two passes (CLAUDE.md). With WSE_TEST_GAME=gta the engine runs Save Garage's GTA VI handling
# (engine/brand.py), which upstream's tests are written for, and the fork's own tests are skipped; without it the fork's
# own tests check the Wukong build as users get it.
def pytest_collection_modifyitems(config, items):
    if os.environ.get('WSE_TEST_GAME') != 'gta':
        return
    skip = pytest.mark.skip(reason='the Wukong build is tested in the pass without WSE_TEST_GAME')
    for item in items:
        if os.path.basename(str(item.fspath)).startswith('test_wse_'):
            item.add_marker(skip)
