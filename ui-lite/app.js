// Wukong Save Editor - a modified version of Save Garage (Copyright (C) 2026 NotHGM and contributors).
// GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// The small page (Phases 2-5): sign in to GarlicSaves, pair the PS5, download and decrypt the Wukong saves, read and edit
// them, and put a save (its own edits, or another slot's progress) into a slot ready to send. It talks only to the local engine's /api
// (docs/API.md). The PS5 gets something only through Send to PS5, which the engine refuses while sending is off.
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
    pair_waiting_console: 'Waiting for the PS5: open Data Transfer and pick “Wukong Save Editor Pairing”',
    pair_reading: 'Reading the pairing request', pair_key_retry: 'Pick “Wukong Save Editor Pairing” on the PS5 again',
    paired: 'Paired', connecting: 'Connecting to your PS5', key_retry: 'The key service was slow, trying again',
    key_rate_wait: 'GarlicSaves asked us to slow down; waiting a moment before asking again',
    key_queue_wait: 'Waiting in the GarlicSaves queue', key_gate: 'Waiting for GarlicSaves',
    need_power: 'Press the PS5 power button', reading_list: 'Reading the save list',
    choose_account: 'Choose the PS5 account', downloading: 'Downloading your saves', decrypting: 'Decrypting your save',
    ready: 'Your saves are downloaded',
    preparing: 'Checking the backup of your download', importing: 'Putting the new slot in the transfer',
    encrypting: 'GarlicSaves is encrypting the slot for your account', send_ready: 'Ready to send',
    ready_to_upload: 'Ready to send', waiting_console: 'Waiting for the PS5: open Data Transfer and pick this computer',
    console_connected: 'The PS5 is connected', transferring: 'Sending to the PS5', waiting_receipts: 'Waiting for the PS5 to confirm',
    uploaded: 'Sent',
  };
  const ERRORS = {
    not_signed_in: 'Sign in to GarlicSaves first (step 1).',
    not_paired: 'Pair the PS5 first (step 2).',
    no_console: 'Choose your PS5 first (step 2).',
    console_not_found: 'No PS5 answered at that address. Check the PS5 is on and on the same network.',
    no_gta_save: 'The PS5 sent no Black Myth: Wukong save. Check that you have played and saved Wukong on this PS5 account, then try again. If it keeps happening, send the log below to the developer: the game may use a title ID this app doesn’t know yet.',
    busy: 'Something else is running. Wait for it to finish, or Cancel it.',
    cancelled: 'Stopped.',
    send_disabled: 'Sending to the PS5 is turned off in this version.',
    key_timeout: 'GarlicSaves didn’t send the transfer keys in time. Try again in a few minutes.',
    key_rate_limited: 'GarlicSaves is limiting requests from your sign-in{until}. Wait, then try again.',
    garlic_unavailable: 'GarlicSaves is busy or down right now. Try again later.',
    garlic_unreachable: 'GarlicSaves can’t be reached from this computer. Check the internet connection.',
    decrypt_failed: 'GarlicSaves couldn’t decrypt the save. Your downloaded copy is kept; you can decrypt again later.',
    save_layout_changed: 'The save was decrypted, but the app couldn’t read it. Please send the report to the developer.',
    story_slots_empty: 'The saves the PS5 sent are empty.',
    selection_changed: 'The download changed. The page has been refreshed.',
    internal: 'Something went wrong inside the app.',
    no_session: 'Download your saves first (step 3).',
    bad_slot: 'Pick a game save in both lists (the same one twice sends its own edits back).',
    no_edited_copy: 'That slot has no edited copy yet: open it, change values, and click “Save edits to a copy” first.',
    no_slot: 'That save isn’t in this download.',
    target_has_more_progress: 'That slot has as much play time as the save you are putting in, or more, so it isn’t written over. Pick the spare slot.',
    other_account: 'The two saves are from different PS5 accounts.',
    protected_save: 'That is your real save (progress was copied from it before), so it is never written over.',
    not_a_game_save: 'That file isn’t a game save.',
    bad_source: 'The save you are copying has a wrong checksum, so it isn’t used.',
    bad_target: 'The slot’s own save has a wrong checksum, so it isn’t replaced.',
    verify_failed: 'The new slot didn’t pass its checks, so nothing was written. Please tell the developer.',
    incomplete_backup: 'The untouched copy of your download isn’t complete, so nothing is prepared or sent.',
    nothing_to_upload: 'Nothing has changed yet: put your progress into a slot first.',
    // sending back (engine/app.py job_upload): short, with what to do next
    key_service_busy: 'GarlicSaves can’t give the transfer keys right now{until}. Nothing was sent. Don’t delete anything on the PS5 yet.',
    send_keys_late: 'GarlicSaves didn’t give the transfer keys in time{until}, so the PS5 gave up. Nothing was sent. Try again later.',
    upload_unconfirmed: 'Every file reached the PS5, but it didn’t confirm. Load the game: if your edits aren’t there, use a steadier network (cable, 5 GHz Wi-Fi or both on a phone hotspot) and send again.',
    upload_incomplete: 'The PS5 stopped part way. Use a steadier network (cable, 5 GHz Wi-Fi or both on a phone hotspot) and send again.',
    upload_stalled: 'The transfer stalled. Use a steadier network (cable, 5 GHz Wi-Fi or both on a phone hotspot) and send again.',
    upload_failed: 'The send didn’t finish. Check the log below, then send again.',
    upload_no_ps5: 'The PS5 didn’t connect. On the PS5: Data Transfer › “Wukong Save Editor”, on the same network as this PC.',
    console_settings_ticked: 'Console Settings was ticked on the PS5. Tick User data only, then send again.',
    send_permission: 'Windows blocked the PS5’s connection. Allow Wukong Save Editor through the firewall, then send again.',
  };
  // what the PS5 is waiting on during a send (state.job.hint), in the log panel
  const HINTS = {
    upload_save_on_ps5: 'The PS5 still has Wukong saved data, so it has nothing to receive. Delete it (Saved Data › Console Storage › Delete), keep Auto-Sync off, then pick “Wukong Save Editor” again.',
    upload_overwrite_rejected: 'The PS5 didn’t take the save over the one it has. Delete Wukong’s saved data on the PS5, then pick “Wukong Save Editor” again.',
    upload_no_files_yet: 'The PS5 stopped before the first file. Pick “Wukong Save Editor” on the PS5 again.',
    upload_no_files_unsupported: 'The PS5 stopped before the first file. Pick “Wukong Save Editor” on the PS5 again.',
    ipv6_data_unreached: 'The PS5 can’t reach this PC over IPv6. Try both on a phone hotspot.',
    ipv6_no_global: 'This network gives this PC no IPv6 address the PS5 can use. Try both on a phone hotspot.',
    ipv4_no_ipv6: 'This network gives this PC no IPv6 address the PS5 can use. Try both on a phone hotspot.',
    ipv4_fallback: 'Trying IPv4 for the data. Pick “Wukong Save Editor” on the PS5 again.',
  };
  const KEY_WHY = { limited: 'GarlicSaves is limiting your sign-in', unreachable: 'GarlicSaves can’t be reached from this PC' };
  // "at 4:02 PM" from a number of seconds, for a wait GarlicSaves announced
  function clockIn(sec) {
    return new Date(Date.now() + sec * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  }
  function untilText(detail) {
    const all = [...String(detail || '').matchAll(/(\d+)\s*s\b/g)].map((m) => +m[1]).filter((n) => n >= 60);
    return all.length ? ` (try again after ${clockIn(Math.max(...all))})` : '';
  }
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
    const known = ERRORS[code] && ERRORS[code].replace('{until}', untilText(detail));
    return (known || ('Problem: ' + (code || 'unknown'))) + (detail ? '\n' + detail : '');
  }

  async function act(fn) {
    if (busy) return;
    busy = true; show('job-error', false); render();
    try { await fn(); } catch (e) { toast(e.code ? errorText(e.code, e.detail) : e.message); }
    busy = false;
    await poll();
  }

  function toast(msg) {
    const el = $('job-error');
    $('s-job').hidden = false;
    el.textContent = msg; el.hidden = false;
    fitDock();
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
    // GarlicSaves Priority (a supporter pass): its jobs skip the free queue. Shown only when GarlicSaves said so.
    const prio = g.signedIn && !g.refused && g.priority === true;
    show('garlic-prio', prio);
    if (prio) {
      text('garlic-prio', g.priorityUntil ? 'Priority until ' + new Date(g.priorityUntil * 1000).toLocaleString([], {
        day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : 'Priority');
      $('garlic-prio').title = 'Your GarlicSaves pass: jobs skip the free queue.';
    }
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
    renderSend(running, job);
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
    const kind = { pair: 'Pairing', download: 'Download', redecrypt: 'Decrypt', 'send-prep': 'Get ready to send',
      upload: 'Send to PS5', restore: 'Undo' }[job.kind] || job.kind;
    text('job-title', kind + (running ? '' : job.status === 'error' ? ': stopped' : job.status === 'done' ? ': done' : ''));
    text('job-stage', running ? (STAGE[job.stage] || job.stage || '') + (job.stageElapsed ? ` (${job.stageElapsed} s)` : '') :
      job.status === 'done' ? 'Done.' : '');
    // a download asks for the PS5's power button; a send never does (the app presses the sending side's)
    show('job-power', running && job.kind !== 'upload' && (job.needPower || job.stage === 'need_power'));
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
    const h = job.hint, hint = running && (HINTS[typeof h === 'string' ? h : h && h.code] ||
      (job.kind === 'upload' && job.keyBusy ? 'GarlicSaves is slow or limiting your sign-in: the PS5 may give up. If it does, try later.' : ''));
    text('job-hint', hint || ''); show('job-hint', !!hint);
    const log = $('job-log'), atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 24;
    const lines = (job.log || []).map(logLine).join('\n');
    if (log.textContent !== lines) { log.textContent = lines; if (atEnd) log.scrollTop = log.scrollHeight; }
    fitDock();
  }
  // the docked panel (#s-job) covers the bottom of the window: the page gets that much room below its end, and the
  // edit buttons stay just above it (--dock)
  function fitDock() {
    const h = $('s-job').hidden ? 0 : $('s-job').offsetHeight;
    document.body.style.paddingBottom = (h + 16) + 'px';
    document.documentElement.style.setProperty('--dock', h + 'px');
  }
  let logOpen = true;
  try { logOpen = localStorage.getItem('wse.log') !== 'hidden'; } catch (e) { /* storage off: shown */ }
  function setLog(open) {
    logOpen = open;
    $('s-job').classList.toggle('collapsed', !open);
    text('btn-log', open ? 'Hide log' : 'Show log');
    try { localStorage.setItem('wse.log', open ? 'shown' : 'hidden'); } catch (e) { /* not kept */ }
    if (open) $('job-log').scrollTop = $('job-log').scrollHeight;
    fitDock();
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

  // Phases 3-4: what a decrypted game save holds (GET /api/wukong/values, engine/wukongformat.py), and its edits, saved
  // to a copy beside the download (POST /api/wukong/edit, engine/wukongedit.py). Nothing here sends anything to the PS5.
  function fmtNum(n) { return n == null ? '' : Number(n).toLocaleString(); }
  function fmtHours(sec) { return sec == null ? '' : `${Math.floor(sec / 3600)} h ${Math.floor(sec % 3600 / 60)} min`; }
  let shown = null;             // {file, download, r}: the save in the panel
  const EDIT_ERRORS = {
    out_of_range: 'A value is outside what the game allows', bad_value: 'A value isn’t a whole number',
    not_in_save: 'That item isn’t in the save', not_editable: 'That item is locked: recipes and story items can’t be changed', no_changes: 'Nothing differs from the save as downloaded',
    verify_failed: 'The edited copy didn’t pass its checks, so it wasn’t saved. Please tell the developer',
    bad_source: 'This save’s checksum is wrong, so it isn’t edited', no_slot: 'That save isn’t on this computer any more',
  };
  const CATEGORY_TEXT = { Medicines: 'Medicines', Ingredients: 'Herbs (ingredients)', Materials: 'Materials',
    Soaks: 'Soaks (for wine)', Seeds: 'Seeds', Formulas: 'Formulas (recipes)', 'Key items': 'Key and story items',
    Other: 'Other' };
  function numInput(id, value, min, max, original) {
    const i = el('input', { type: 'number', className: 'num', id, value: String(value), min: String(min), max: String(max), step: '1' });
    i.dataset.original = String(original);
    const mark = () => i.classList.toggle('changed', i.value !== String(original));
    i.addEventListener('input', mark); mark();
    return i;
  }
  function maxXp(lim, level) { return level >= 1 && level < lim.level[1] ? lim.xpToNext[level - 1] - 1 : 0; }

  async function showValues(file, download) {
    const r = await api('/api/wukong/values?file=' + encodeURIComponent(file) +
      (download ? '&download=' + encodeURIComponent(download) : ''));
    shown = { file, download, r };
    renderValues();
    show('s-values', true);
    $('s-values').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function renderValues() {
    const { r, download } = shown;
    const v = r.values, e = r.edited && r.edited.values, cur = e || v, lim = r.limits, h = v.header || {}, c = v.checks || {};
    const unlocked = (v.relics || []).reduce((n, x) => n + x.unlocked, 0);
    const inp = {
      level: numInput('ed-level', cur.level, lim.level[0], lim.level[1], v.level),
      xp: numInput('ed-xp', cur.xp, 0, maxXp(lim, cur.level), v.xp),
      sparks: numInput('ed-sparks', cur.sparks, lim.sparks[0], lim.sparks[1], v.sparks),
      will: numInput('ed-will', cur.will, lim.will[0], lim.will[1], v.will),
    };
    inp.level.addEventListener('input', () => {      // a lower level holds less EXP: lowered with it, as the engine does
      const m = maxXp(lim, Number(inp.level.value));
      inp.xp.max = String(m);
      if (Number(inp.xp.value) > m) { inp.xp.value = String(m); inp.xp.dispatchEvent(new Event('input')); }
    });
    const rows = [
      ['Level', fmtNum(v.level), inp.level],
      ['EXP in this level', fmtNum(v.xp), inp.xp],
      ['EXP in total', fmtNum(v.xpTotal), e ? fmtNum(e.xpTotal) + ' (set to match the level)' : 'set to match the level'],
      ['Sparks (not spent yet)', fmtNum(v.sparks), inp.sparks],
      ['Will', fmtNum(v.will), inp.will],
      ['Playthrough', v.playthrough > 1 ? `New Game+ ${v.playthrough - 1}` : 'First playthrough'],
      ['Play time', fmtHours(v.playSeconds)],
      ['Spirits', fmtNum((v.spirits || []).length)],
      ['Relics found', `${(v.relics || []).length} (${unlocked} upgrades unlocked)`],
      ['Talents learned', fmtNum((v.talents || []).length)],
      ['Last saved', h.savedAt ? new Date(h.savedAt * 1000).toLocaleString() : ''],
      ['Game build', `${h.buildSaved} (save created on build ${h.buildCreated})`],
    ];
    text('values-title', r.label + (download ? ` · download from ${dateText(download.split('/')[1])}` : ''));
    $('values-body').replaceChildren(...rows.map(([k, a, b]) => el('tr', {}, [
      el('th', { textContent: k }), el('td', { textContent: a }), b instanceof Node ? el('td', {}, [b]) : el('td', { textContent: b || '' }),
    ])));
    const bad = [['checksum', 'the checksum doesn’t match'], ['levelInRange', 'the level is outside 1–342'],
      ['xpMatchesLevel', 'the EXP doesn’t match the level'], ['xpBelowNext', 'the EXP is above this level’s']]
      .filter(([k]) => !c[k]).map(([, t]) => t);
    text('values-checks', bad.length ? 'Warning: ' + bad.join('; ') + '. Please send the report to the developer.'
      : 'Checks passed: the checksum matches, and the EXP matches the level.');
    const curPills = Object.fromEntries((cur.statPills || []).map((p) => [p.id, p.used]));
    const names = r.itemInfo || {};
    const nameCell = (id) => el('td', { className: 'name' }, [(names[id] || {}).name || `Item ${id}`, ' ',
      el('span', { className: 'idtag', textContent: '#' + id })]);
    $('pills-body').replaceChildren(...(v.statPills || []).map((p) => {
      const info = (r.statPillInfo || {})[p.id];
      const raises = info ? info.stat + (info.each ? ` (+${info.each} each)` : '') : 'not known yet';
      const i = numInput('ed-pill-' + p.id, curPills[p.id], lim.pill[0], lim.pill[1], p.used);
      i.dataset.pill = p.id;
      return el('tr', {}, [nameCell(p.id), el('td', { className: 'name', textContent: raises }),
        el('td', { textContent: fmtNum(p.used) }), el('td', {}, [i])]);
    }));
    // items grouped by type (r.categories, in order); recipes, story items and unknown ones are shown but locked
    const curItems = Object.fromEntries((cur.items || []).map((x) => [x.id, x.count]));
    const items = v.items || [];
    const groups = (r.categories || []).map((c) => [c, items.filter((x) => ((names[x.id] || {}).category || 'Other') === c)])
      .filter(([, list]) => list.length);
    const locked = items.filter((x) => !(names[x.id] || {}).editable).length;
    text('items-title', `Items (${items.length}: ${items.length - locked} you can change, ${locked} locked)`);
    $('items-body').replaceChildren(...groups.flatMap(([c, list]) => {
      const open = (names[list[0].id] || {}).editable;
      const head = el('tr', { className: 'group' }, [el('th', { colSpan: 4,
        textContent: `${CATEGORY_TEXT[c] || c} (${list.length})` + (open ? '' : ': locked') })]);
      return [head, ...list.map((x) => {
        let edit;
        if (open) {
          edit = numInput('ed-item-' + x.id, curItems[x.id], lim.item[0], Math.max(lim.item[1], x.count), x.count);
          edit.dataset.item = x.id;
        } else {
          edit = el('span', { className: 'hint', textContent: 'locked' });
        }
        const row = el('tr', { className: 'item' }, [nameCell(x.id), el('td', { textContent: fmtNum(x.count) }),
          el('td', { textContent: fmtNum(x.stored) }), el('td', {}, [edit])]);
        row.dataset.find = `${(names[x.id] || {}).name || ''} ${x.id} ${CATEGORY_TEXT[c] || c}`.toLowerCase();
        return row;
      })];
    }));
    findItems();
    const ed = r.edited;
    text('edit-status', ed ? `Edited copy saved ${new Date(ed.madeAt * 1000).toLocaleString()}. Changed: ${Object.keys(ed.changes || {}).join(', ')}.`
      : 'No edits yet.');
    show('btn-edit-reset', !!ed);
    const a = $('edit-export');
    show(a, !!ed);
    a.href = '/api/wukong/edit/export?file=' + encodeURIComponent(shown.file) + (download ? '&download=' + encodeURIComponent(download) : '');
    show('edit-error', false);
  }

  // the item search: rows whose name, number or type has every word typed; a type's heading only while it has some
  function findItems() {
    const words = $('item-search').value.toLowerCase().split(/\s+/).filter(Boolean);
    let head = null, inGroup = 0, found = 0, all = 0;
    const closeGroup = () => { if (head) show(head, inGroup > 0); };
    for (const tr of $('items-body').children) {
      if (tr.classList.contains('group')) { closeGroup(); head = tr; inGroup = 0; continue; }
      const hit = words.every((w) => tr.dataset.find.includes(w));
      show(tr, hit); all++;
      if (hit) { inGroup++; found++; }
    }
    closeGroup();
    text('item-found', words.length ? `${found} of ${all}` : '');
  }
  $('item-search').addEventListener('input', () => { $('items').open = true; findItems(); });

  function editChanges() {
    const v = shown.r.values, out = {};
    const n = (id) => { const x = $(id).value.trim(); return x === '' ? NaN : Number(x); };
    for (const k of ['level', 'xp', 'sparks', 'will']) {
      const val = n('ed-' + k);
      if (!Number.isInteger(val)) throw new Error(`“${k}” must be a whole number.`);
      out[k] = val;
    }
    out.statPills = {}; out.items = {};
    for (const i of $('pills-body').querySelectorAll('input')) out.statPills[i.dataset.pill] = Number(i.value);
    for (const i of $('items-body').querySelectorAll('input')) out.items[i.dataset.item] = Number(i.value);
    // the engine keeps only what differs from the save as downloaded; whole edits each time (not added to the last)
    for (const [k, list, f] of [['statPills', v.statPills, 'used'], ['items', v.items, 'count']]) {
      for (const x of list) if (out[k][x.id] === x[f]) delete out[k][x.id];
    }
    return out;
  }
  async function editAction(fn) {
    if (busy) return;
    busy = true; show('edit-error', false);
    $('btn-edit-save').disabled = $('btn-edit-reset').disabled = true;     // one save at a time
    try { shown.r = await fn(); renderValues(); } catch (err) {
      const m = err.code ? (EDIT_ERRORS[err.code] || errorText(err.code)) + (err.detail ? ` (${err.detail})` : '') : err.message;
      text('edit-error', m); show('edit-error', true);
    }
    $('btn-edit-save').disabled = $('btn-edit-reset').disabled = false;
    busy = false;
  }
  on('btn-edit-save', () => editAction(() => api('/api/wukong/edit', { file: shown.file, download: shown.download || null, changes: editChanges() })));
  on('btn-edit-reset', () => editAction(() => api('/api/wukong/edit/reset', { file: shown.file, download: shown.download || null })));

  // Phase 5: a save's progress put into a spare slot (POST /api/wukong/copy-to-slot), undone with POST /api/restore, the
  // transfer checked image by image (GET /api/wukong/send-check, read again only when a job ends or after a change),
  // encrypted by GarlicSaves (POST /api/send-prep) and sent (POST /api/upload, refused while sending is off)
  let sendCheck = null, sendKey = '';
  // GET /api/key-check: whether GarlicSaves can give the transfer keys now (asked when the send gets ready and when
  // Send to PS5 is clicked, never on a timer)
  let keys = null, keyKey = '';
  async function checkKeys() {
    try { keys = await api('/api/key-check'); } catch (e) { keys = null; }
    return keys;
  }
  function keyText(k) {
    return (KEY_WHY[k.why] || 'GarlicSaves can’t give the transfer keys right now') +
      (k.seconds ? ` (try again after ${clockIn(k.seconds)}).` : '.');
  }
  const GOES_BACK = { unchanged: 'As downloaded', changed: 'Changed (new slot)', waiting: 'Changed, waiting to be encrypted',
    not_changed: 'Should be changed but isn’t', differs: 'DIFFERS from the download', missing: 'Missing' };
  function refreshSend() {
    return api('/api/wukong/send-check').then((r) => { sendCheck = r; renderSend(false, (st && st.job) || {}); })
      .catch(() => { sendCheck = null; });
  }
  function renderSend(running, job) {
    const on = !!st.hasSession && !st.localEdit;
    show('s-send', on);
    if (!on) { sendCheck = null; return; }
    // read again when a job ends or a save finishes decrypting (a decrypt on demand isn't a job)
    const key = `${st.selectionId}:${job.id}:${job.status}:` + (st.slots || []).map((s) => s.file + '=' + (s.decrypt || 'ok')).join(',');
    if (!running && key !== sendKey) { sendKey = key; refreshSend(); return; }
    const r = sendCheck;
    if (!r) return;
    const saves = r.saves || [];
    for (const [id, pick] of [['copy-from', 0], ['copy-to', 1]]) {
      const sel = $(id), was = sel.value;
      if (sel.options.length !== saves.length) {
        sel.replaceChildren(...saves.map((x) => el('option', { value: x.file, textContent: x.label })));
        // from: slot 1 if there is one; into: the newest other slot, or the same one when it is the only save
        sel.value = ((pick === 0 ? saves.find((x) => /File1$/.test(x.file)) : saves.slice().reverse().find((x) => !/File1$/.test(x.file)))
          || saves[0] || {}).file || '';
      } else if (was) sel.value = was;
    }
    const copies = r.copies || [];
    text('copy-status', copies.length ? copies.map((c) => `${c.toFile.replace(/^sdimg_/, '')} holds ` +
      (c.fromFile === c.toFile ? 'its own edited copy' : `the progress of ${c.fromFile.replace(/^sdimg_/, '')}${c.edited ? ' (edited)' : ''}`) +
      `: level ${c.from.level}, ${fmtHours(c.from.playSeconds)} played` +
      `${c.slotIdKept ? '' : ' (with the slot ID copied too)'}.`).join(' ') : 'No slot changed yet.');
    show('btn-undo-copy', copies.length > 0);
    $('btn-copy').disabled = busy || running || !saves.length;          // one slot: its own edits back into it
    $('btn-undo-copy').disabled = busy || running;
    $('send-images').replaceChildren(...(r.images || []).map((i) => el('tr', {}, [
      el('td', { textContent: i.label }),
      el('td', { textContent: GOES_BACK[i.status] || i.status, className: ['differs', 'missing', 'not_changed'].includes(i.status) ? 'bad' : '' }),
      el('td', { textContent: fmtSize(i.size) }),
      el('td', { textContent: i.pfsMagic && i.wholeBlocks ? 'Yes' : 'NO' }),
    ])));
    const probs = (r.problems || []).concat((r.warnings || []).map((w) => 'Note: ' + w));
    text('send-problems', probs.join('\n')); show('send-problems', probs.length > 0);
    if (probs.length) $('send-images').closest('details').open = true;
    const g = st.garlic || {};
    if (r.ok && !running && keyKey !== sendKey) { keyKey = sendKey; checkKeys().then(() => renderSend(false, (st && st.job) || {})); }
    $('btn-prep').disabled = busy || running || !(r.waiting || []).length || !g.signedIn;
    $('btn-send').disabled = busy || running || !r.sendEnabled || !r.ok || !copies.length;
    text('send-status', !r.sendEnabled ? 'Sending to the PS5 is off in this version. Nothing has been sent.'
      : !copies.length ? 'First: Put progress into this slot.' : !r.ok ? 'Next: Get ready to send.'
        : keys && !keys.ready ? keyText(keys) + ' Don’t delete anything on the PS5 yet.'
          : 'Ready: back up, delete Wukong’s saved data on the PS5, then send.');
    $('send-status').className = r.ok && keys && !keys.ready ? 'bad' : '';
  }
  on('btn-copy', () => act(async () => {
    sendCheck = await api('/api/wukong/copy-to-slot', { from: $('copy-from').value, to: $('copy-to').value, edited: $('copy-edited').checked });
  }));
  on('btn-undo-copy', () => act(async () => {
    for (const c of (sendCheck && sendCheck.copies) || []) await api('/api/restore', { slot: c.toFile });
  }));
  on('btn-prep', () => act(() => api('/api/send-prep', {})));
  on('btn-send', () => act(async () => {
    const k = await checkKeys();
    if (k && !k.ready) throw new Error(keyText(k) + ' Nothing was sent.');
    if (!window.confirm('Send to the PS5 now?\n\n• Wukong’s saved data is deleted on the PS5, and you have a backup.\n' +
      '• PS5: Data Transfer › “Wukong Save Editor”, User data only.\n• Don’t press the PS5’s power button.')) return;
    await api('/api/upload', {});
  }));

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
  on('btn-log', () => setLog(!logOpen));
  setLog(logOpen);
  window.addEventListener('resize', fitDock);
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

  // the player's own pictures (GET /api/wukong/theme, engine/wukongtheme.py): one in the header, the others on the
  // bands between the steps. The app ships none: they are what the player put in the data folder's theme/ folder.
  async function theme() {
    let r;
    try { r = await api('/api/wukong/theme'); } catch (e) { return; }
    const pics = (r.pictures || []).map((n) => '/api/wukong/theme/picture?name=' + encodeURIComponent(n));
    text('theme-hint', pics.length
      ? `Pictures: ${pics.length} from ${r.folder}`
      : `Add your own Wukong pictures (for example your PS5 screenshots): put .jpg, .png or .webp files in ${r.folder}, then reload this page.`);
    if (!pics.length) return;
    const start = Math.floor(Math.random() * pics.length);
    const pick = (i) => pics[(start + i) % pics.length];
    const hero = $('hero');
    hero.classList.add('photo');
    hero.style.backgroundImage = `linear-gradient(90deg, rgba(18,14,10,.94) 0%, rgba(18,14,10,.72) 45%, rgba(18,14,10,.15) 100%), url("${pick(0)}")`;
    document.querySelectorAll('.band').forEach((b, i) => {
      b.style.backgroundImage = `linear-gradient(0deg, rgba(18,14,10,.55), rgba(18,14,10,0) 60%), url("${pick(i + 1)}")`;
      b.hidden = false;
    });
  }

  theme();
  poll();
})();
