/* ---------- Impostazioni › squadra › Emoji ----------
   Emoji della squadra avversaria nel testo del Matchday. Riga "Emoji" nella pagina della squadra,
   pagina 'emoji': in alto quella scelta, poi le consigliate (le più simili al logo) e tutti i pack.
   La scelta va in team_overrides/emoji.json (repo degli asset) e vince su quella automatica. */
const emoSheets = {};          // pack -> griglia {sprite, cell, cols, items}

const emoTeamPayload = T => ({name:T.team.name, display_name:T.team.display_name || '', override_key:T.key || '',
  aliases:T.team.aliases || []});

// Dati emoji della squadra aperta (T.emo): emoji in uso, automatica, consigliate, pack.
function emoLoadTeam(T, force = false) {
  if (!T || T.isNew || !T.team || (T.emo && !force)) return Promise.resolve();
  return setPost({action:'emoji_team', team:emoTeamPayload(T)})
    .then(body => { T.emo = body; })
    .catch(() => { T.emo = {error:true}; })
    .finally(() => { if (setTeam === T && ['team', 'emoji'].includes(setStack[setStack.length - 1])) renderSetPage(); });
}

function emoSheet(pack) {
  if (emoSheets[pack]) return Promise.resolve(emoSheets[pack]);
  return setPost({action:'emoji_pack', pack}).then(s => { emoSheets[pack] = s; return s; });
}

// Una emoji presa dalla griglia del pack: posizione dentro l'immagine unica.
function emoCellStyle(sheet, n) {
  const cols = sheet.cols, rows = Math.max(1, Math.ceil(sheet.items.length / cols));
  const x = cols > 1 ? (n % cols) / (cols - 1) * 100 : 0, y = rows > 1 ? Math.floor(n / cols) / (rows - 1) * 100 : 0;
  return `background-image:url('${sheet.sprite}');background-size:${cols * 100}% ${rows * 100}%;background-position:${x}% ${y}%`;
}
const emoImg = (cell, size) => cell && (cell.thumb || cell.style)
  ? `<span class="emo-th" style="width:${size}px;height:${size}px;${cell.thumb ? `background-image:url('${cell.thumb}')` : cell.style}"></span>`
  : `<span class="emo-th emo-vs" style="width:${size}px;height:${size}px;font-size:${Math.round(size * .8)}px">🆚</span>`;
const emoSame = (a, b) => !!a && !!b && a.pack === b.pack && a.index === b.index;

// Valore della riga "Emoji" nella pagina della squadra.
function emoRowValue(T) {
  if (!T.emo) return '…';
  if (T.emo.error) return 'Non disponibile';
  return emoImg(T.emo.current, 28);
}

// Apre la pagina: false se i dati non ci sono ancora (li ricarica).
function emoOpen() {
  const T = setTeam, E = T.emo;
  if (!E || E.error) { emoLoadTeam(T, true); return false; }
  const cur = E.current;
  setDraft = {sel:cur, none:!cur, pack:(cur && cur.pack) || (E.auto && E.auto.pack) || (E.packs[0] || {}).pack};
  return true;
}

// Riga stile Impostazioni: emoji, nome, valore grigio e spunta se è quella scelta.
const emoRow = (cell, label, value, on, attrs) =>
  `<button type="button" class="sp-item emo-row" ${attrs}>${emoImg(cell, 30)}<span>${setEsc(label)}</span>
    <span class="sp-v">${setEsc(value)}</span><span class="emo-ck">${on ? '✓' : ''}</span></button>`;

function emoRender() {
  const page = setStack[setStack.length - 1];
  const box = $('setPage'), T = setTeam, E = T.emo, D = setDraft;
  const sel = D.none ? null : D.sel;
  const packName = pack => (E.packs.find(p => p.pack === pack) || {}).name || pack;

  if (page === 'emoji-pack') {            // tutte le emoji di un pack, in griglia
    const sheet = emoSheets[D.pack];
    let grid = '<div class="set-empty">Carico…</div>';
    if (sheet) {
      grid = '<div class="sp-list emo-grid">' + sheet.items.map((e, n) =>
        `<button type="button" class="emo-cell${sel && sel.pack === D.pack && sel.index === e.index ? ' on' : ''}" data-emo="pick" data-n="${n}" aria-label="Emoji ${e.index}">
          <span class="emo-th" style="width:38px;height:38px;${emoCellStyle(sheet, n)}"></span></button>`).join('') + '</div>';
    } else emoSheet(D.pack).then(() => { if (setDraft === D) renderSetPage(); })
      .catch(err => { if ($('setErr')) $('setErr').textContent = err.message; });
    box.innerHTML = spNav(packName(D.pack)) + `<div class="sp-body emo-page">
      ${grid}<p class="sp-note">Tocca un'emoji per sceglierla.</p><div id="setErr" class="sp-err"></div></div>`;
    return;
  }

  const cur = E.current;
  const changed = D.none ? !!cur || !E.manual : !emoSame(D.sel, cur);
  const sugg = [];
  [sel, E.auto, ...E.suggest].forEach(c => { if (c && !sugg.some(x => emoSame(x, c))) sugg.push(c); });
  const tag = c => [emoSame(c, E.auto) ? 'Automatica' : '', `n. ${c.index}`].filter(Boolean).join(' · ');
  const rows = sugg.map(c => emoRow(c, c.name, tag(c), emoSame(sel, c),
    `data-emo="sugg" data-pack="${setEsc(c.pack)}" data-index="${c.index}"`)).join('');
  const packs = E.packs.map(p => `<button type="button" class="sp-item" data-emo="pack" data-pack="${setEsc(p.pack)}">
      <span>${setEsc(p.name)}</span><span class="sp-v">${p.count || ''}</span><span class="sp-chev">›</span></button>`).join('');
  const keep = box.querySelector('.emo-page') && page === D.shownPage ? box.querySelector('.emo-page').scrollTop : 0;
  D.shownPage = page;
  box.innerHTML = spNav('Emoji', {save:true, cancel:true, saveOff:!changed}) + `<div class="sp-body emo-page">
    <div class="sp-hero">${emoImg(sel, 64)}<p>${D.none ? 'Nel testo del Matchday resta 🆚' : 'Accanto al nome nel testo del Matchday'}</p></div>
    <div class="sp-lbl">Consigliate</div>
    <div class="sp-list">${rows}${emoRow(null, 'Nessuna emoji', '', D.none, 'data-emo="none"')}</div>
    <p class="sp-note">Le più simili al logo della squadra.</p>
    <div class="sp-lbl">Tutti i pack</div>
    <div class="sp-list">${packs}</div>
    ${E.manual ? '<div class="sp-list emo-acts"><button type="button" class="sp-item sp-act" data-emo="reset">Ripristina la scelta automatica</button></div>' : ''}
    <div id="setErr" class="sp-err"></div></div>`;
  box.querySelector('.emo-page').scrollTop = keep;
}

async function emoSave(change) {
  const T = setTeam;
  setBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'emoji_save', emoji:{key:T.emo.key, name:setShownName(T), ...change}});
    setBusy = false;
    haptic('success');
    if (body.remote) setToast('Salvato.'); else setToast(`Salvato solo per questa sessione: ${body.warning || 'GitHub non raggiungibile'}.`, true);
    await emoLoadTeam(T, true);
    spPop();
  } catch (ex) {
    setBusy = false; renderSetPage();
    if ($('setErr')) $('setErr').textContent = ex.message || String(ex);
    haptic('error');
  }
}
function emoOnSave() {
  const D = setDraft;
  if (D.none) emoSave({none:true});
  else if (D.sel) emoSave({pack:D.sel.pack, index:D.sel.index});
}

function initEmoji() {
  $('setPage').addEventListener('click', ev => {
    const page = setStack[setStack.length - 1];
    if (page !== 'emoji' && page !== 'emoji-pack') return;
    const btn = ev.target.closest('[data-emo]');
    if (!btn || setBusy) return;
    const act = btn.dataset.emo, D = setDraft, E = setTeam.emo;
    haptic('select');
    if (act === 'sugg') {
      const c = [D.sel, E.auto, ...E.suggest].find(x => x && x.pack === btn.dataset.pack && x.index === Number(btn.dataset.index));
      if (c) { D.sel = c; D.none = false; }
    } else if (act === 'pick') {        // scelta dalla griglia: torna alla pagina Emoji con la spunta
      const sheet = emoSheets[D.pack], n = Number(btn.dataset.n);
      const name = (E.packs.find(p => p.pack === D.pack) || {}).name || D.pack;
      D.sel = {pack:D.pack, name, index:sheet.items[n].index, style:emoCellStyle(sheet, n)}; D.none = false;
      setStack.pop();
    } else if (act === 'pack') { D.pack = btn.dataset.pack; setStack.push('emoji-pack'); }
    else if (act === 'none') { D.none = true; D.sel = null; }
    else if (act === 'reset') { emoSave({reset:true}); return; }
    renderSetPage();
  });
}
document.addEventListener('DOMContentLoaded', () => { if ($('setPage')) initEmoji(); });

/* ---------- Impostazioni › Emoji del canale ----------
   Tutte le emoji personalizzate dei testi Telegram, una riga per emoji con dove si usa. Se ne cambi una
   (dal JR Pack) vale ovunque: grafiche, News, fonti, dichiarazioni. In alto "Aggiorna JR Pack" rilegge
   il pack da Telegram subito (di solito lo fa da solo ogni mattina). */
let cheList = null, cheQ = '', chePick = null, cheBusy = false;

async function openChannelEmoji() {
  haptic('select');
  setTeam = null; setDraft = null; setStack = ['che']; cheQ = '';
  renderSetPage();
  try { cheList = (await setPost({action:'channel_emoji'})).emoji || []; }
  catch (err) { setToast(err.message || 'Non caricato.', true); }
  if (setStack[setStack.length - 1] === 'che') renderSetPage();
}

const cheFace = (r, size) => r.thumb
  ? `<span class="emo-th nsrc-face" style="width:${size}px;height:${size}px;background-image:url('${r.thumb}')"></span>`
  : `<span class="nsrc-face nsrc-k" style="width:${size}px;height:${size}px;font-size:${Math.round(size * .6)}px">${setEsc(r.fallback || '•')}</span>`;

function cheRows() {
  const q = cheQ.trim().toLowerCase();
  const rows = (cheList || []).map((r, i) => ({r, i}))
    .filter(({r}) => !q || (r.label + ' ' + r.fallback + ' ' + r.uses.join(' ')).toLowerCase().includes(q));
  if (!rows.length) return xtraEmpty('Nessuna emoji.');
  let html = '', sec = null;
  rows.forEach(({r, i}) => {
    if (r.section !== sec) {
      if (sec !== null) html += '</div>';
      sec = r.section;
      html += `<div class="sp-lbl">${setEsc(sec)}</div><div class="sp-list nsrc-list">`;
    }
    html += `<button type="button" class="sp-item nsrc-row" data-sp="che-open" data-i="${i}">${cheFace(r, 30)}
      <span class="sp-two">${setEsc(r.label)}${r.manual ? ' <span class="che-mod">cambiata</span>' : ''}<small>${setEsc(r.uses.join(' · '))}</small></span><span class="sp-chev">›</span></button>`;
  });
  return html + '</div>';
}

function cheRender(page) {
  const box = $('setPage');
  if (page === 'che') {
    box.innerHTML = spNav('Emoji del canale') + `<div class="sp-body">
      <p class="sp-note">Le emoji che ImageGEN mette nei testi Telegram. Cambiane una e vale in tutti i punti scritti sotto il nome.</p>
      <div class="sp-list"><button type="button" class="sp-item" data-sp="che-refresh" ${cheBusy ? 'disabled' : ''}><span>${cheBusy ? 'Aggiorno il JR Pack…' : 'Aggiorna JR Pack'}</span><span class="sp-chev">↻</span></button></div>
      <label class="sp-search">${spIco('search', 20)}<input id="cheQ" type="text" placeholder="Cerca: DAZN, Serie A, 🆙…" autocomplete="off" spellcheck="false" value="${setEsc(cheQ)}"></label>
      <div id="cheRows">${cheList ? cheRows() : xtraEmpty('Carico…')}</div></div>`;
    $('cheQ').addEventListener('input', () => { cheQ = $('cheQ').value; $('cheRows').innerHTML = cheRows(); });
    return;
  }
  const r = cheList[chePick];
  box.innerHTML = spNav(r.label) + `<div class="sp-body">
    <div class="sp-list"><div class="sp-item">${cheFace(r, 38)}<span class="sp-two">${r.manual ? 'Cambiata' : 'Quella di base'}<small>Usata in: ${setEsc(r.uses.join(', '))}</small></span></div></div>
    <div class="sp-lbl">Scegli dal JR Pack</div>
    <div id="cheGrid" class="emo-grid">${xtraEmpty('Carico…')}</div>
    ${r.manual ? `<button type="button" class="sp-danger" data-sp="che-reset" ${cheBusy ? 'disabled' : ''}>Torna com’era</button>` : ''}
    <div id="setErr" class="sp-err"></div></div>`;
  emoSheet('AroundJuventus').then(sheet => {
    const grid = $('cheGrid');
    if (!grid) return;
    grid.innerHTML = sheet.items.map((e, n) =>
      `<button type="button" class="emo-cell${e.index === r.index ? ' on' : ''}" data-sp="che-cell" data-n="${n}" aria-label="Emoji ${e.index}">
        <span class="emo-th" style="width:38px;height:38px;${emoCellStyle(sheet, n)}"></span></button>`).join('');
  }).catch(err => { if ($('cheGrid')) $('cheGrid').innerHTML = xtraEmpty(setEsc(err.message || 'Pack non disponibile.')); });
}

async function cheSave(emoji) {
  if (cheBusy) return;
  cheBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'channel_emoji_save', emoji});
    cheList = body.emoji || cheList;
    cheBusy = false;
    setStack = ['che']; renderSetPage();
    setToast(body.warning ? `Salvata solo qui: ${body.warning}` : (emoji.reset ? 'Tornata com’era' : 'Salvata ovunque'), !!body.warning);
  } catch (err) {
    cheBusy = false; renderSetPage();
    if ($('setErr')) $('setErr').textContent = err.message || 'Salvataggio non riuscito.';
  }
}

async function cheRefresh() {
  if (cheBusy) return;
  cheBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'emoji_pack_refresh'});
    delete emoSheets.AroundJuventus;                       // griglia nuova alla prossima apertura
    cheList = (await setPost({action:'channel_emoji'})).emoji || cheList;
    setToast(!body.changed ? `JR Pack già aggiornato (${body.count} emoji)`
      : body.warning ? `JR Pack aggiornato solo qui: ${body.warning}` : `JR Pack aggiornato: ${body.count} emoji (prima ${body.before})`, !!body.warning);
  } catch (err) { setToast(err.message || 'Aggiornamento non riuscito.', true); }
  cheBusy = false;
  if (setStack[setStack.length - 1] === 'che') renderSetPage();
}

function cheAct(act, btn) {
  if (act === 'che-refresh') { haptic('select'); cheRefresh(); return; }
  if (act === 'che-open') { haptic('select'); chePick = Number(btn.dataset.i); setStack.push('che-pick'); renderSetPage(); return; }
  if (act === 'che-reset') { cheSave({id:cheList[chePick].id, reset:true}); return; }
  if (act === 'che-cell') {
    const sheet = emoSheets.AroundJuventus, e = sheet && sheet.items[Number(btn.dataset.n)];
    if (e) { haptic('select'); cheSave({id:cheList[chePick].id, index:e.index}); }
  }
}

/* ---------- Impostazioni › Log ----------
   Stato ed errori di ImageGEN (sessione aperta, salvataggi, invii, avvisi), anche delle sessioni
   passate (imagegen/log.json, ultimi 30 giorni). Nella chat del bot restano solo grafiche e testi.
   Tocchi una riga con dettagli: dove è nato l'errore, cosa si stava facendo, il run di GitHub. */
let logRows = null, logOnlyWarn = false, logOpen = -1;

// Errori JavaScript della mini app: nel Log anche loro (al massimo 20 per sessione, li limita il servizio).
(() => {
  let sent = 0;
  const report = (text, where) => {
    if (sent >= 20 || typeof session === 'undefined' || !session) return;
    sent += 1;
    const page = (typeof setStack !== 'undefined' && setStack.length) ? setStack[setStack.length - 1] : (document.body.dataset.view || '');
    setPost({action:'log_client', error:{text:String(text || '').slice(0, 300), where:String(where || '').slice(0, 200),
      page:String(page || ''), ua:navigator.userAgent}}).catch(() => {});
  };
  window.addEventListener('error', e => {
    if (!e.message) return;                       // immagine che non carica: non è un errore del codice
    report(e.message, `${String(e.filename || '').split('/').pop()}:${e.lineno || 0}:${e.colno || 0}`);
  });
  window.addEventListener('unhandledrejection', e => {
    const r = e.reason;
    const text = r && r.message ? r.message : String(r);
    if (/fetch|network|load failed|abort/i.test(text)) return;   // rete o tunnel: lo dice già il messaggio a schermo
    report(text, r && r.stack ? String(r.stack).split('\n').slice(0, 3).join(' · ') : '');
  });
})();

async function openLog() {
  haptic('select');
  setTeam = null; setDraft = null; setStack = ['log'];
  renderSetPage();
  try { logRows = (await setPost({action:'log'})).rows || []; }
  catch (err) { setToast(err.message || 'Non caricato.', true); }
  if (setStack[setStack.length - 1] === 'log') renderSetPage();
}

const logDay = t => {
  const d = new Date(t), today = new Date(), y = new Date(Date.now() - 864e5);
  if (isNaN(d)) return '';
  if (d.toDateString() === today.toDateString()) return 'Oggi';
  if (d.toDateString() === y.toDateString()) return 'Ieri';
  return d.toLocaleDateString('it-IT', {weekday:'long', day:'numeric', month:'long'});
};

function logList() {
  const rows = (logRows || []).filter(r => !logOnlyWarn || r.level !== 'INFO');
  if (!rows.length) return xtraEmpty(logOnlyWarn ? 'Nessun avviso. Tutto a posto.' : 'Ancora niente nel log.');
  let html = '', day = null;
  rows.forEach((r, i) => {
    const d = logDay(r.t);
    if (d !== day) {
      if (day !== null) html += '</div>';
      day = d;
      html += `<div class="sp-lbl">${setEsc(d)}</div><div class="sp-list log-list">`;
    }
    const time = String(r.t || '').slice(11, 16), more = r.detail || r.run, open = more && logOpen === i;
    html += `<div class="log-row log-${setEsc(String(r.level || '').toLowerCase())}${more ? ' log-more' : ''}"${more ? ` data-sp="log-x" data-i="${i}"` : ''}>
      <span class="log-t">${setEsc(time)}</span>
      <span class="log-b"><b>${setEsc(r.area || '')}</b>${setEsc(r.text || '')}${more && !open ? ' <i>›</i>' : ''}
      ${open ? `<pre class="log-d">${setEsc(r.detail || '')}</pre><span class="log-acts">
        <button type="button" class="ig-seg" data-sp="log-copy" data-i="${i}">Copia</button>
        ${r.run ? `<button type="button" class="ig-seg" data-sp="log-run" data-i="${i}">Apri run</button>` : ''}</span>` : ''}</span></div>`;
  });
  return html + '</div>';
}

function logRender() {
  const box = $('setPage');
  const warns = (logRows || []).filter(r => r.level !== 'INFO').length;
  box.innerHTML = spNav('Log') + `<div class="sp-body">
    <p class="sp-note">Cosa è successo in ImageGEN negli ultimi 30 giorni: errori, avvisi, salvataggi, invii. Tocca una riga con › per i dettagli.</p>
    <div class="ig-labels">${[[false, 'Tutto'], [true, `Avvisi ed errori${warns ? ` (${warns})` : ''}`]].map(([v, l]) =>
      `<button type="button" class="ig-seg${logOnlyWarn === v ? ' selected' : ''}" data-sp="log-f" data-v="${v ? 1 : 0}">${l}</button>`).join('')}</div>
    <div id="logRows">${logRows ? logList() : xtraEmpty('Carico…')}</div></div>`;
}

function logShown() { return (logRows || []).filter(r => !logOnlyWarn || r.level !== 'INFO'); }

async function logAct(act, btn) {
  const r = logShown()[Number(btn.dataset.i)];
  if (act === 'log-f') { logOnlyWarn = btn.dataset.v === '1'; logOpen = -1; haptic('select'); renderSetPage(); }
  else if (act === 'log-x') { const i = Number(btn.dataset.i); logOpen = logOpen === i ? -1 : i; haptic('select'); renderSetPage(); }
  else if (act === 'log-copy' && r) {
    // Riga completa da incollare a chi deve sistemare il problema.
    const text = [`${r.t} ${r.level} ${r.area} | ${r.text}`, r.detail, r.run].filter(Boolean).join('\n');
    try { await navigator.clipboard.writeText(text); setToast('Copiato.'); haptic('success'); }
    catch (_) { setToast('Copia non riuscita.', true); }
  }
  else if (act === 'log-run' && r && r.run) { if (tg && tg.openLink) tg.openLink(r.run); else window.open(r.run, '_blank', 'noopener'); }
}
