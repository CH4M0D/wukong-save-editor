// Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
// GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// The small page (Phases 2-3): sign in to GarlicSaves, pair the PS5, download and decrypt the Wukong saves, and read what
// is in them. It talks only to the local engine's /api (docs/API.md). Nothing here sends anything to the PS5.
'use strict';
(() => {
  const $ = (id) => document.getElementById(id);
  const show = (el, on) => { (typeof el === 'string' ? $(el) : el).hidden = !on; };
  const text = (id, t) => { $(id).textContent = t == null ? '' : String(t); };
  let st = null;            // the last /api/state
  let busy = false;         // a button's request under way
  let consoles = [];        // the last Find my PS5 answer
  let openFiles = null;     // the save whose files are listed
  let reportText = '';

  const STAGE = {
    starting: 'Starting',
    pair_waiting_console: 'Waiting for the PS5: open Data Transfer and pick “Save Garage Pairing”',
    pair_reading: 'Reading the pairing request', pair_key_retry: 'Pick “Save Garage Pairing” on the PS5 again',
    paired: 'Paired', connecting: 'Connecting to your PS5', key_retry: 'The key service was slow, trying again',
    key_rate_wait: 'GarlicSaves asked us to slow down; waiting a moment before asking again',
    key_queue_wait: 'Waiting in the GarlicSaves queue', key_gate: 'Waiting for GarlicSaves',
    need_power: 'Press the PS5 power button', reading_list: 'Reading the save list',
    choose_account: 'Choose the PS5 account', downloading: 'Downloading your saves', decrypting: 'Decrypting your save',
    ready: 'Your saves are downloaded',
  };
  const ERRORS = {
    not_signed_in: 'Sign in to GarlicSaves first (step 1).',
    not_paired: 'Pair the PS5 first (step 2).',
    no_console: 'Choose your PS5 first (step 2).',
    console_not_found: 'No PS5 answered at that address. Check the PS5 is on and on the same network.',
    no_gta_save: 'The PS5 sent no Black Myth: Wukong save. Check that you have played and saved Wukong on this PS5 account, then try again. If it keeps happening, send the Details below to the developer: the game may use a title ID this app doesn’t know yet.',
    busy: 'Something else is running. Wait for it to finish, or Cancel it.',
    cancelled: 'Stopped.',
    send_disabled: 'Sending to the PS5 is turned off in this version.',
    key_timeout: 'GarlicSaves didn’t send the transfer keys in time. Try again in a few minutes.',
    key_rate_limited: 'GarlicSaves is limiting requests from your sign-in. Wait a while, then try again.',
    garlic_unavailable: 'GarlicSaves is busy or down right now. Try again later.',
    garlic_unreachable: 'GarlicSaves can’t be reached from this computer. Check the internet connection.',
    decrypt_failed: 'GarlicSaves couldn’t decrypt the save. Your downloaded copy is kept; you can decrypt again later.',
    save_layout_changed: 'The save was decrypted, but the app couldn’t read it. Please send the report to the developer.',
    story_slots_empty: 'The saves the PS5 sent are empty.',
    selection_changed: 'The download changed. The page has been refreshed.',
    internal: 'Something went wrong inside the app.',
  };
  const KIND = {
    gvas: 'Unreal Engine save (GVAS)', zlib: 'zlib-compressed data', gzip: 'gzip data', zeros: 'all zeros',
    'high-entropy': 'scrambled (encrypted or compressed)', text: 'text', empty: 'empty', unknown: 'not known yet',
  };

  async function api(path, body) {
    const opt = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
    const r = await fetch(path, opt);
    let data = null;
    try { data = await r.json(); } catch (e) { data = null; }
    if (!r.ok) {
      const err = new Error((data && data.error) || ('HTTP ' + r.status));
      err.code = data && data.error; err.detail = data && data.detail;
      throw err;
    }
    return data;
  }

  function errorText(code, detail) {
    // vendor/poc's check before a download: the PS5 now reports another system software version (an update) or ID
    if (/console identity changed/i.test(detail || '')) {
      return 'Your PS5’s system software changed since you chose it (after an update, for example), so it has to be ' +
        'paired again. In step 2, type its IP address and click “Use this address”, then Pair, then Download.\n' + detail;
    }
    const known = ERRORS[code];
    return (known || ('Problem: ' + (code || 'unknown'))) + (detail ? '\n' + detail : '');
  }

  async function act(fn) {
    if (busy) return;
    busy = true; render();
    try { await fn(); } catch (e) { toast(e.code ? errorText(e.code, e.detail) : e.message); }
    busy = false;
    await poll();
  }

  function toast(msg) {
    const el = $('job-error');
    $('s-job').hidden = false;
    el.textContent = msg; el.hidden = false;
  }

  function fmtSize(n) {
    if (n == null) return '';
    if (n < 1024) return n + ' B';
    if (n < 1048576) return (n / 1024).toFixed(1) + ' KiB';
    return (n / 1048576).toFixed(2) + ' MiB';
  }
  function fmtTime(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleString();
  }
  function el(tag, props, kids) {
    const e = document.createElement(tag);
    Object.assign(e, props || {});
    for (const k of kids || []) e.append(k);
    return e;
  }

  // ---------- rendering ----------
  function render() {
    if (!st) return;
    const g = st.garlic || {};
    const si = g.signin || {};
    const job = st.job || {};
    const running = job.status === 'running';
    text('version', st.app ? `Version ${st.app.version} (based on Save Garage ${st.version})` : '');

    // 1. GarlicSaves
    let gs;
    if (g.signedIn) gs = 'Signed in' + (g.username ? ' as ' + g.username : '') + '.' + (g.refused ? ' GarlicSaves turned the sign-in down: sign in again.' : '');
    else if (si.status === 'waiting') gs = 'Waiting for you to approve the sign-in on GarlicSaves…';
    else if (si.status === 'starting' || si.status === 'cooling') gs = 'Asking GarlicSaves for a code…';
    else if (si.status === 'error') gs = 'Sign-in didn’t work (' + si.error + '). Try again.';
    else gs = 'Not signed in.';
    text('garlic-status', gs);
    $('garlic-status').className = g.signedIn && !g.refused ? 'ok' : '';
    const waiting = si.status === 'waiting' && si.code && si.link;
    show('garlic-code', waiting);
    if (waiting) {
      $('garlic-link').href = si.link; text('garlic-link', si.link);
      text('garlic-user-code', si.code);
      text('garlic-expires', si.expiresIn ? `The code works for ${Math.ceil(si.expiresIn / 60)} more minute(s).` : '');
    }
    show('btn-signin', !g.signedIn || g.refused);
    $('btn-signin').disabled = busy || ['starting', 'waiting', 'cooling'].includes(si.status);
    show('btn-signin-cancel', ['starting', 'waiting', 'cooling'].includes(si.status));
    show('btn-signout', g.signedIn && g.here !== false);
    $('btn-signout').disabled = busy || g.inUse || running;

    // 2. PS5
    const c = st.console;
    text('console-status', c ? `Chosen: ${c.name || 'PS5'} at ${c.host}` + (c.firmware ? ` (system software ${fwText(c.firmware)})` : '') +
      (c.sameSubnet === false ? '. Note: it looks like it is on another network.' : '') : 'No PS5 chosen yet.');
    const list = $('consoles');
    list.replaceChildren(...consoles.filter((x) => !c || x.host !== c.host).map((x) => el('li', {}, [
      el('span', { textContent: `${x.name || 'PS5'} · ${x.host}` }),
      button('Use this PS5', () => act(async () => { await api('/api/console', { host: x.host }); consoles = []; })),
    ])));
    show('pair-box', !!c);
    if (c) {
      text('pair-status', st.paired ? 'Paired with this PS5.' : st.pairingStatus === 'previous'
        ? 'Paired before, for older PS5 system software. Pair again.' : 'Not paired yet.');
      $('pair-status').className = st.paired ? 'ok' : '';
      show('pair-steps', !st.paired);
      show('btn-pair', !st.paired);
      $('btn-pair').disabled = busy || running || !g.signedIn;
      show('btn-forget', st.paired);
      $('btn-forget').disabled = busy || running;
    }
    $('btn-find').disabled = $('btn-host').disabled = busy || running;

    // 3. Download
    $('btn-download').disabled = busy || running || !c || !st.paired || !g.signedIn;
    show('btn-retry-decrypt', !running && !!c && job.kind === 'download' && job.status === 'error' &&
      ['decrypt_failed', 'garlic_unavailable', 'garlic_unreachable', 'decrypt_bad'].includes((job.error || {}).code));

    renderPending(running);
    renderLocal(running);
    renderJob(job, running);
    renderSaves();
    show('btn-quit', !!st.canQuit);
  }

  // a download on this computer that isn't decrypted yet (GET /api/pending-decrypt): decrypted again without the PS5
  // (POST /api/retry-decrypt). Asked for at most every 10 s, only while nothing runs and nothing is open.
  let pending = null, pendingAt = 0;
  function renderPending(running) {
    const want = !!st.console && !st.hasSession && !running;
    if (want && Date.now() - pendingAt > 10000) {
      pendingAt = Date.now();
      api('/api/pending-decrypt').then((r) => { pending = r.pending; renderPending(false); }).catch(() => {});
    }
    const p = want && pending;
    show('pending', !!p);
    if (p) {
      text('pending-text', `A download from ${dateText(p.date)} is on this computer and isn’t decrypted yet ` +
        `(${p.decryptedCount} of ${p.slotCount} saves decrypted).`);
      $('btn-pending').disabled = busy;
    }
  }
  function dateText(d) {        // "20261219-232917" -> local date and time
    const m = /^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})$/.exec(String(d));
    return m ? new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]).toLocaleString() : String(d);
  }

  function fwText(fw) {
    // the PS5 reports e.g. "14400005": 14.40
    const m = /^(\d{2})(\d{2})/.exec(String(fw));
    return m ? `${+m[1]}.${m[2]}` : fw;
  }

  function button(label, onClick, ghost) {
    const b = el('button', { textContent: label, className: ghost ? 'ghost' : '' });
    b.addEventListener('click', onClick);
    b.disabled = busy;
    return b;
  }

  function renderJob(job, running) {
    if (!job.kind) { return; }
    show('s-job', true);
    const kind = { pair: 'Pairing', download: 'Download', redecrypt: 'Decrypt' }[job.kind] || job.kind;
    text('job-title', kind + (running ? '' : job.status === 'error' ? ': stopped' : job.status === 'done' ? ': done' : ''));
    text('job-stage', running ? (STAGE[job.stage] || job.stage || '') + (job.stageElapsed ? ` (${job.stageElapsed} s)` : '') :
      job.status === 'done' ? 'Done.' : '');
    show('job-power', running && (job.needPower || job.stage === 'need_power'));
    const accounts = running && job.stage === 'choose_account' ? (job.accounts || []) : [];
    show('job-accounts', accounts.length > 0);
    $('accounts').replaceChildren(...accounts.map((a) => el('li', {}, [
      el('span', { textContent: `${a.name || a.id}` + (a.title ? ` · ${a.title}` : '') + (a.savedAt ? ` · saved ${fmtTime(a.savedAt)}` : '') }),
      button('This one', () => act(() => api('/api/choose-account', { owner: a.id, title: a.title }))),
    ])));
    const p = job.progress;
    show('job-progress', running && !!(p && p.total));
    if (p && p.total) { $('job-progress').max = p.total; $('job-progress').value = p.files || 0; }
    if (job.status === 'error' && job.error) {
      $('job-error').textContent = errorText(job.error.code, job.error.detail);
      show('job-error', true);
    } else if (running) {
      show('job-error', false);
    }
    show('btn-cancel', running);
    text('job-log', (job.log || []).map(logLine).join('\n'));
  }

  // a job log entry: {t: Unix time, m: the line} (engine/app.py log())
  function logLine(e) {
    if (!e || typeof e !== 'object') return String(e);
    const d = new Date((e.t || 0) * 1000);
    return (isNaN(d) || !e.t ? '' : d.toLocaleTimeString() + '  ') + (e.m == null ? '' : e.m);
  }

  function slotStatus(s) {
    if (!s.decrypt) return 'Decrypted';
    if (s.decrypt === 'waiting') return 'Not decrypted yet';
    if (s.decrypt === 'queued') return 'Waiting to decrypt…';
    if (s.decrypt === 'running') {
      const i = s.decryptInfo || {};
      return 'Decrypting…' + (i.position ? ` (position ${i.position} in the queue)` : '');
    }
    if (s.decrypt === 'failed') return 'Decrypt failed: ' + errorText((s.decryptError || {}).code).split('\n')[0];
    return s.decrypt;
  }

  function renderSaves() {
    const slots = st.slots || [];
    show('s-saves', !!st.hasSession && slots.length + (st.skipped || []).length > 0);
    if (!st.hasSession) return;
    const tc = st.titleCopy || {};
    text('saves-meta', `${slots.length} save(s)` + (tc.title ? ` · title ID ${tc.title}` : '') +
      (st.user && st.user.name ? ` · PS5 account ${st.user.name}` : ''));
    $('slots').replaceChildren(...slots.map((s) => {
      const label = s.label || String(s.file).replace(/^sdimg_/, '');
      const acts = el('td');
      if (!s.decrypt) {
        if (/^ArchiveSaveFile/.test(label)) acts.append(button('Values', () => act(() => showValues(s.file))), ' ');
        acts.append(button('Files', () => { openFiles = s.file; renderFiles(); }, true));
        const a = el('a', { textContent: 'Export', href: '/api/wukong/export?file=' + encodeURIComponent(s.file), title: 'Save this save’s own files as a zip' });
        acts.append(' ', a);
      } else if (s.decrypt === 'waiting' || s.decrypt === 'failed' || s.decryptStale) {
        acts.append(button(s.decrypt === 'waiting' ? 'Decrypt' : 'Try again', () => act(() =>
          api('/api/decrypt-slot', { file: s.file, selectionId: st.selectionId, retry: s.decrypt !== 'waiting' })), true));
      }
      return el('tr', {}, [
        el('td', { textContent: label + (s.subtitle ? ` (${s.subtitle})` : '') }),
        el('td', { textContent: fmtTime(s.savedAt) }),
        el('td', { textContent: slotStatus(s) }),
        el('td', { className: 'mono', textContent: s.decrypt ? '' : `${s.main || '(none)'}${s.size != null ? ' · ' + fmtSize(s.size) : ''}` +
          (s.innerFound === false ? ' · ue4savegame.dpx.sav not found' : '') }),
        acts,
      ]);
    }));
    const sk = st.skipped || [];
    text('skipped', sk.length ? 'Left out: ' + sk.map((x) => `${String(x.file).replace(/^sdimg_/, '')} (${x.why})`).join(', ') : '');
    renderFiles();
  }

  function renderFiles() {
    const s = (st.slots || []).find((x) => x.file === openFiles && !x.decrypt);
    show('files', !!s);
    if (!s) return;
    text('files-title', 'Files in ' + (s.label || s.file));
    $('files-body').replaceChildren(...(s.files || []).map((f) => el('tr', {}, [
      el('td', { textContent: f.path }), el('td', { textContent: fmtSize(f.size) }),
      el('td', { textContent: (KIND[f.kind] || f.kind) + (f.magic ? ` · “${f.magic}”` : '') }),
      el('td', { textContent: f.head }),
    ])));
  }

  // Phase 3: what a decrypted game save holds, read-only (GET /api/wukong/values, engine/wukongformat.py)
  function fmtNum(n) { return n == null ? '' : Number(n).toLocaleString(); }
  function fmtHours(sec) { return sec == null ? '' : `${Math.floor(sec / 3600)} h ${Math.floor(sec % 3600 / 60)} min`; }
  async function showValues(file, download) {
    const r = await api('/api/wukong/values?file=' + encodeURIComponent(file) +
      (download ? '&download=' + encodeURIComponent(download) : ''));
    const v = r.values, h = v.header || {}, c = v.checks || {};
    const unlocked = (v.relics || []).reduce((n, x) => n + x.unlocked, 0);
    const rows = [
      ['Level', fmtNum(v.level)],
      ['Will', fmtNum(v.will)],
      ['Sparks (not spent yet)', fmtNum(v.sparks)],
      ['EXP in this level', fmtNum(v.xp)],
      ['EXP in total', fmtNum(v.xpTotal)],
      ['Playthrough', v.playthrough > 1 ? `New Game+ ${v.playthrough - 1}` : 'First playthrough'],
      ['Play time', fmtHours(v.playSeconds)],
      ['Stat pills used', (v.statPills || []).map((p) => `${p.id} × ${p.used}`).join(', ') || 'none'],
      ['Spirits', fmtNum((v.spirits || []).length)],
      ['Relics found', `${(v.relics || []).length} (${unlocked} upgrades unlocked)`],
      ['Talents learned', fmtNum((v.talents || []).length)],
      ['Items', fmtNum((v.items || []).length)],
      ['Last saved', h.savedAt ? new Date(h.savedAt * 1000).toLocaleString() : ''],
      ['Game build', `${h.buildSaved} (save created on build ${h.buildCreated})`],
    ];
    text('values-title', 'What ' + r.label + ' holds' + (download ? ` (download from ${dateText(download.split('/')[1])})` : ''));
    $('values-body').replaceChildren(...rows.map(([k, val]) => el('tr', {}, [el('th', { textContent: k }), el('td', { textContent: val })])));
    const bad = [['checksum', 'the checksum doesn’t match'], ['levelInRange', 'the level is outside 1–342'],
      ['xpMatchesLevel', 'the EXP doesn’t match the level'], ['xpBelowNext', 'the EXP is above this level’s']]
      .filter(([k]) => !c[k]).map(([, t]) => t);
    text('values-checks', bad.length ? 'Warning: ' + bad.join('; ') + '. Please send the report to the developer.'
      : 'Checks passed: the checksum matches, and the EXP matches the level.');
    text('items-title', `Items (${(v.items || []).length}, by ID; names come later)`);
    $('items-body').replaceChildren(...(v.items || []).map((x) => el('tr', {}, [
      el('td', { className: 'mono', textContent: x.id }), el('td', { textContent: fmtNum(x.count) }), el('td', { textContent: fmtNum(x.stored) }),
    ])));
    show('s-values', true);
    $('s-values').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // downloads kept on this computer (GET /api/wukong/downloads), any PS5, read without the PS5; asked for at most every
  // 30 s and not while a job runs
  let locals = null, localsAt = 0;
  function renderLocal(running) {
    if (!running && Date.now() - localsAt > 30000) {
      localsAt = Date.now();
      api('/api/wukong/downloads').then((r) => { locals = r.downloads || []; renderLocal(true); }).catch(() => {});
    }
    show('s-local', !!(locals && locals.length));
    if (!locals) return;
    $('local-body').replaceChildren(...locals.map((d) => {
      const cell = el('td');
      for (const s of d.saves) cell.append(button(s.label, () => act(() => showValues(s.file, d.id)), true), ' ');
      if (!d.saves.length) cell.textContent = 'Not decrypted yet';
      return el('tr', {}, [el('td', { textContent: dateText(d.date) }), el('td', { textContent: d.console }), cell]);
    }));
  }

  // ---------- polling ----------
  let timer = null;
  async function poll() {
    clearTimeout(timer);
    try {
      st = await api('/api/state');
      show('offline', false);
      render();
    } catch (e) {
      show('offline', true);
    }
    const fast = st && ((st.job || {}).status === 'running' || ['starting', 'waiting', 'cooling'].includes(((st.garlic || {}).signin || {}).status) ||
      (st.slots || []).some((s) => s.decrypt === 'queued' || s.decrypt === 'running'));
    timer = setTimeout(poll, fast ? 1000 : 4000);
  }

  // ---------- buttons ----------
  function on(id, fn) { $(id).addEventListener('click', fn); }
  on('btn-signin', () => act(() => api('/api/signin', {})));
  on('btn-signin-cancel', () => act(() => api('/api/signin/cancel', {})));
  on('btn-signout', () => act(() => api('/api/signout', {})));
  on('btn-find', () => act(async () => {
    text('console-status', 'Looking for PS5 consoles on the network…');
    const r = await api('/api/discover', {});
    consoles = r.consoles || [];
    if (!consoles.length) toast('No PS5 found. Check it is on (not in rest mode) and on the same network, or type its IP address (PS5: Settings › Network › Connection Status).');
    else if (consoles.length === 1 && !(st && st.console)) await api('/api/console', { host: consoles[0].host });
  }));
  on('btn-host', () => act(async () => {
    const host = $('host').value.trim();
    if (!host) throw new Error('Type the PS5’s IP address first.');
    await api('/api/console', { host });
  }));
  on('btn-pair', () => act(() => api('/api/pair', {})));
  on('btn-forget', () => act(() => api('/api/pair/forget', {})));
  on('btn-download', () => act(() => { show('job-error', false); return api('/api/download', {}); }));
  on('btn-retry-decrypt', () => act(() => api('/api/retry-decrypt', {})));
  on('btn-pending', () => act(() => { pending = null; return api('/api/retry-decrypt', {}); }));
  on('btn-cancel', () => act(() => api('/api/cancel', {})));
  on('btn-quit', () => act(async () => { await api('/api/quit', {}); document.body.textContent = 'Wukong Save Editor has closed. You can close this window.'; }));
  on('btn-report', () => act(async () => {
    const r = await api('/api/wukong/report');
    reportText = JSON.stringify(r, null, 2);
    text('report', reportText);
    show('report', true); show('btn-report-save', true); show('btn-report-copy', true);
  }));
  on('btn-report-save', () => {
    const a = el('a', { href: URL.createObjectURL(new Blob([reportText], { type: 'application/json' })), download: 'wukong-report.json' });
    document.body.append(a); a.click(); a.remove();
  });
  on('btn-report-copy', async () => {
    try { await navigator.clipboard.writeText(reportText); $('btn-report-copy').textContent = 'Copied'; } catch (e) { /* select it by hand */ }
  });
  $('credits').addEventListener('toggle', async () => {
    if (!$('credits').open || $('credits-text').dataset.loaded) return;
    try {
      const r = await api('/api/wukong/credits');
      text('credits-text', [r.notice, r.credits].filter(Boolean).join('\n\n────────\n\n'));
      $('credits-text').dataset.loaded = '1';
    } catch (e) { text('credits-text', 'NOTICE and CREDITS.md are in the app’s folder.'); }
  });

  poll();
})();
