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
  // La griglia arriva come data URI (anche 2 MB): diventa un indirizzo blob: corto, così le 1000 celle
  // non ripetono l'immagine intera nel loro stile.
  return setPost({action:'emoji_pack', pack}, 90000).then(async s => {
    try { s.sprite = URL.createObjectURL(await (await fetch(s.sprite)).blob()); } catch (_) { /* resta il data URI */ }
    emoSheets[pack] = s; return s;
  });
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

/* ---------- Emoji dei pack del canale: scelta e animazioni ----------
   Fonti delle News ed Emoji del canale scelgono da JR Pack e RestrictedEmoji (schede sopra la griglia).
   Le emoji animate si muovono come su Telegram: il servizio dà il Lottie (.tgs) o il video (.webm) e qui
   si animano solo quelle sullo schermo (lottie-web si scarica la prima volta che serve). */
let chPacks = [{pack:'AroundJuventus', name:'JR Pack'}], chTab = 'AroundJuventus';
const chAnimData = {};        // id -> {t, d} | null (statica)
let chLottie = null;

// Faccina di una riga: miniatura ferma (che poi si anima) o il simbolo di riserva.
const chFace = (id, thumb, fallback, size) => thumb
  ? `<span class="emo-th nsrc-face ch-face" data-anim="${setEsc(id || '')}" style="width:${size}px;height:${size}px;background-image:url('${thumb}')"></span>`
  : `<span class="nsrc-face nsrc-k" style="width:${size}px;height:${size}px;font-size:${Math.round(size * .6)}px">${setEsc(fallback || '•')}</span>`;

function chLoadLottie() {
  if (window.lottie) return Promise.resolve(window.lottie);
  if (!chLottie) chLottie = new Promise((ok, ko) => {
    const s = document.createElement('script');
    s.src = 'https://cdnjs.cloudflare.com/ajax/libs/lottie-web/5.12.2/lottie_light.min.js';
    s.onload = () => ok(window.lottie); s.onerror = () => { chLottie = null; ko(new Error('lottie')); };
    document.head.appendChild(s);
  });
  return chLottie;
}

function chPlay(el, a) {
  if (!a || !el.isConnected || el.dataset.playing) return;
  el.dataset.playing = '1';
  if (a.t === 'webm') {
    el.innerHTML = `<video src="${a.d}" autoplay loop muted playsinline></video>`;
    el.style.backgroundImage = 'none';
    return;
  }
  chLoadLottie().then(lottie => {
    if (!el.isConnected) return;
    lottie.loadAnimation({container:el, renderer:'svg', loop:true, autoplay:true, animationData:JSON.parse(a.d)});
    el.style.backgroundImage = 'none';
  }).catch(() => { delete el.dataset.playing; });
}

// Anima le faccine di `root` quando entrano nello schermo (richieste a gruppi, una volta per id).
let chObs = null, chWait = new Map(), chTimer = 0;
function chAnimate(root) {
  if (!root || !('IntersectionObserver' in window)) return;
  if (!chObs) chObs = new IntersectionObserver(entries => entries.forEach(e => {
    if (!e.isIntersecting) return;
    chObs.unobserve(e.target);
    const id = e.target.dataset.anim;
    if (id in chAnimData) { chPlay(e.target, chAnimData[id]); return; }
    if (!chWait.has(id)) chWait.set(id, []);
    chWait.get(id).push(e.target);
    clearTimeout(chTimer); chTimer = setTimeout(chFetch, 120);
  }), {rootMargin:'80px'});
  root.querySelectorAll('[data-anim]').forEach(el => { if (el.dataset.anim && !el.dataset.playing) chObs.observe(el); });
}
async function chFetch() {
  const wait = chWait; chWait = new Map();
  const ids = [...wait.keys()];
  for (let i = 0; i < ids.length; i += 60) {
    const part = ids.slice(i, i + 60);
    let anim = {};
    try { anim = (await setPost({action:'emoji_anim', ids:part})).anim || {}; } catch (_) { continue; }
    part.forEach(id => { chAnimData[id] = anim[id] || null; (wait.get(id) || []).forEach(el => chPlay(el, chAnimData[id])); });
  }
}

// Schede dei pack e griglia: `act` è l'azione delle celle (data-n, data-pack); `cur` = {pack, index} in uso.
function chPicker(boxId, act, cur) {
  const box = $(boxId);
  if (!box) return;
  if (!chPacks.some(p => p.pack === chTab)) chTab = chPacks[0].pack;
  const tabs = chPacks.length > 1 ? `<div class="ig-labels ch-tabs">${chPacks.map(p =>
    `<button type="button" class="ig-seg${p.pack === chTab ? ' selected' : ''}" data-sp="${act}-tab" data-pack="${setEsc(p.pack)}">${setEsc(p.name)}</button>`).join('')}</div>` : '';
  box.innerHTML = tabs + `<div class="emo-grid">${xtraEmpty('Carico…')}</div>`;
  const pack = chTab;
  emoSheet(pack).then(sheet => {
    const grid = box.querySelector('.emo-grid');
    if (!grid || pack !== chTab) return;
    grid.innerHTML = sheet.items.map((e, n) =>
      `<button type="button" class="emo-cell${cur && cur.pack === pack && e.index === cur.index ? ' on' : ''}" data-sp="${act}" data-pack="${setEsc(pack)}" data-n="${n}" aria-label="Emoji ${e.index}">
        <span class="emo-th" style="width:38px;height:38px;${emoCellStyle(sheet, n)}"></span></button>`).join('');
  }).catch(err => { const g = box.querySelector('.emo-grid'); if (g) g.innerHTML = xtraEmpty(setEsc(err.message || 'Pack non disponibile.')); });
}
const chCell = btn => {
  const sheet = emoSheets[btn.dataset.pack], n = Number(btn.dataset.n);
  return sheet && sheet.items[n] ? {pack:btn.dataset.pack, index:sheet.items[n].index, style:emoCellStyle(sheet, n)} : null;
};
const chPackNote = () => chPacks.map(p => `${p.name}${p.count ? ` (${p.count})` : ''}`).join(' · ');


/* ---------- Impostazioni › Emoji del canale ----------
   Le emoji personalizzate dei testi Telegram (non le fonti: quelle stanno in Fonti delle News), divise in
   Competizioni, Grafiche e didascalie, Bandiere (una riga per paese), Dichiarazioni ed Emoji del testo.
   Cambiarne una vale ovunque. "Aggiorna pack" rilegge JR Pack e RestrictedEmoji da Telegram. */
let cheList = null, cheQ = '', chePick = null, cheBusy = false, cheTab = 'g';
// Schede della pagina: Grafiche (competizioni, didascalie, dichiarazioni), Bandiere, Testo (emoji delle News).
const CHE_TABS = [['g', 'Grafiche', ['Competizioni', 'Grafiche e didascalie', 'Dichiarazioni']], ['b', 'Bandiere', ['Bandiere']],
  ['t', 'Testo', ['Emoji del testo']]];

async function openChannelEmojiAt(i) {
  await openChannelEmoji();
  if (cheList && cheList[i]) { chePick = i; setStack.push('che-pick'); renderSetPage(); }
}

async function openChannelEmoji() {
  haptic('select');
  setTeam = null; setDraft = null; setStack = ['che']; cheQ = ''; cheTab = 'g';
  renderSetPage();
  await cheLoad();
  if (setStack[setStack.length - 1] === 'che') renderSetPage();
}
async function cheLoad() {
  try {
    const body = await setPost({action:'channel_emoji'});
    cheList = body.emoji || [];
    if (body.packs && body.packs.length) chPacks = body.packs;
  } catch (err) { setToast(err.message || 'Non caricato.', true); }
}

const cheFace = (r, size) => chFace(r.current, r.thumb, r.fallback, size);

function cheRows() {
  const q = cheQ.trim().toLowerCase();
  const secs = (CHE_TABS.find(t => t[0] === cheTab) || CHE_TABS[0])[2];
  const rows = (cheList || []).map((r, i) => ({r, i}))
    .filter(({r}) => q ? (r.label + ' ' + r.fallback + ' ' + r.section).toLowerCase().includes(q) : secs.includes(r.section));
  if (!rows.length) return xtraEmpty('Nessuna emoji.');
  let html = '', sec = null;
  rows.forEach(({r, i}) => {
    if (r.section !== sec) {
      if (sec !== null) html += '</div>';
      sec = r.section;
      const n = rows.filter(x => x.r.section === sec).length;
      html += `<div class="sp-lbl">${setEsc(sec)} <span class="che-n">${n}</span></div>`
        + `<div class="${sec === 'Emoji del testo' ? 'che-tiles' : 'sp-list nsrc-list'}">`;
    }
    if (sec === 'Emoji del testo') {      // tante e corte: a griglia
      html += `<button type="button" class="che-tile${r.manual ? ' on' : ''}" data-sp="che-open" data-i="${i}" aria-label="${setEsc(r.label)}">
        ${cheFace(r, 34)}<small>${setEsc(r.fallback)}</small></button>`;
      return;
    }
    html += `<button type="button" class="sp-item nsrc-row" data-sp="che-open" data-i="${i}">${cheFace(r, 30)}
      <span class="sp-two">${setEsc(r.label)}${r.section === 'Bandiere' ? '' : `<small>${setEsc(r.fallback)}</small>`}</span>
      ${r.manual ? '<span class="che-mod">cambiata</span>' : ''}<span class="sp-chev">›</span></button>`;
  });
  return html + '</div>';
}

function cheRender(page) {
  const box = $('setPage');
  if (page === 'che') {
    const changed = (cheList || []).filter(r => r.manual).length;
    box.innerHTML = spNav('Emoji') + `<div class="sp-body">
      <div class="ig-labels che-tabs">${CHE_TABS.map(([k, l]) =>
        `<button type="button" class="ig-seg${cheTab === k ? ' selected' : ''}" data-sp="che-tab" data-k="${k}">${l}</button>`).join('')}</div>
      <label class="sp-search">${spIco('search', 20)}<input id="cheQ" type="text" placeholder="Cerca in tutte le emoji" autocomplete="off" spellcheck="false" value="${setEsc(cheQ)}"></label>
      <div id="cheRows">${cheList ? cheRows() : xtraEmpty('Carico…')}</div>
      <p class="sp-note">Cambiane una e cambia in tutti i post${changed ? ` (${changed} cambiat${changed > 1 ? 'e' : 'a'} da te)` : ''}. Le emoji delle fonti si scelgono dentro ogni fonte.</p>
      <div class="sp-list"><button type="button" class="sp-item" data-sp="che-refresh" ${cheBusy ? 'disabled' : ''}>
        <span class="sp-two">${cheBusy ? 'Aggiorno i pack…' : 'Aggiorna i pack da Telegram'}<small>${setEsc(chPackNote())}</small></span><span class="sp-chev">↻</span></button></div></div>`;
    $('cheQ').addEventListener('input', () => { cheQ = $('cheQ').value; $('cheRows').innerHTML = cheRows(); chAnimate($('cheRows')); });
    chAnimate(box);
    return;
  }
  const r = cheList[chePick];
  if (r.pack) chTab = r.pack;
  box.innerHTML = spNav(r.label) + `<div class="sp-body">
    <div class="sp-hero">${cheFace(r, 64)}<p>${r.manual ? 'Cambiata da te' : 'Quella di base'} · ${setEsc(r.section)}${r.ids.length > 1 ? ` · vale per tutte le ${r.ids.length} versioni` : ''}</p></div>
    <div class="sp-lbl">Scegli un'altra emoji</div>
    <div id="cheGrid"></div>
    ${r.manual ? `<button type="button" class="sp-danger" data-sp="che-reset" ${cheBusy ? 'disabled' : ''}>Torna a quella di base</button>` : ''}
    <div id="setErr" class="sp-err"></div></div>`;
  chPicker('cheGrid', 'che-cell', r);
  chAnimate(box);
}

async function cheSave(emoji) {
  if (cheBusy) return;
  const r = cheList[chePick];
  cheBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'channel_emoji_save', emoji:{ids:r.ids, label:r.label, ...emoji}});
    cheList = body.emoji || cheList;
    cheBusy = false;
    haptic('success');
    setStack = ['che']; renderSetPage();
    setToast(body.warning ? `Salvata solo qui: ${body.warning}` : (emoji.reset ? 'Tornata quella di base' : 'Salvata in tutti i post'), !!body.warning);
  } catch (err) {
    cheBusy = false; renderSetPage();
    if ($('setErr')) $('setErr').textContent = err.message || 'Salvataggio non riuscito.';
    haptic('error');
  }
}

async function cheRefresh() {
  if (cheBusy) return;
  cheBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'emoji_pack_refresh'}, 240000);   // pack grandi: anche qualche minuto
    (body.packs || []).forEach(p => { delete emoSheets[p.pack]; });   // griglie nuove alla prossima apertura
    await cheLoad();
    const bad = (body.packs || []).filter(p => p.error).map(p => p.name);
    const txt = (body.packs || []).filter(p => !p.error).map(p => `${p.name} ${p.count}${p.changed ? ` (prima ${p.before || 0})` : ''}`).join(', ');
    setToast(bad.length ? `Non letto: ${bad.join(', ')}` : body.warning ? `Aggiornati solo qui: ${body.warning}`
      : `${body.changed ? 'Aggiornati' : 'Già aggiornati'}: ${txt}`, !!(bad.length || body.warning));
  } catch (err) { setToast(err.message || 'Aggiornamento non riuscito.', true); }
  cheBusy = false;
  if (setStack[setStack.length - 1] === 'che') renderSetPage();
}

function cheAct(act, btn) {
  if (act === 'che-refresh') { haptic('select'); cheRefresh(); return; }
  if (act === 'che-tab') { haptic('select'); cheTab = btn.dataset.k; cheQ = ''; renderSetPage(); return; }
  if (act === 'che-open') { haptic('select'); chePick = Number(btn.dataset.i); setStack.push('che-pick'); renderSetPage(); return; }
  if (act === 'che-reset') { cheSave({reset:true}); return; }
  if (act === 'che-cell-tab') { haptic('select'); chTab = btn.dataset.pack; chPicker('cheGrid', 'che-cell', cheList[chePick]); return; }
  if (act === 'che-cell') { const c = chCell(btn); if (c) { haptic('select'); cheSave({pack:c.pack, index:c.index}); } }
}

/* ---------- Impostazioni › Log ----------
   Cosa è successo in ImageGEN negli ultimi 30 giorni, un riquadro per sessione (e uno per ogni run del
   workflow Emoji squadre): quando, quanti invii, avvisi ed errori. I problemi si vedono subito; tocchi il
   riquadro per tutte le righe e una riga con › per i dettagli (dove è nato l'errore, cosa si faceva, run). */
let logRows = null, logOnlyWarn = false, logOpen = -1, logShownGroups = new Set();

const LOG_AREAS = {SESSIONE:'Sessione', SALVATAGGIO:'Salvato', INVIO:'Invio', INVII:'Invii', AVVIO:'Avvio', DATI:'Dati',
  CLASSIFICA:'Classifica', TABELLONE:'Tabellone', RICHIESTA:'Richiesta', FOTO:'Foto', EMOJI:'Emoji', TUNNEL:'Collegamento',
  RISULTATI:'Risultati', INSTAGRAM:'Instagram', ANTEPRIMA:'Anteprima', MINIAPP:'Mini App', GRAFICA:'Grafica',
  CONDIVIDI:'Condividi', X:'X', THREADS:'Threads'};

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
  setTeam = null; setDraft = null; setStack = ['log']; logOpen = -1; logShownGroups = new Set();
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
const logTime = t => String(t || '').slice(11, 16);
const logBad = r => r.level !== 'INFO';

// Righe (già dalla più recente) a gruppi: stessa sessione, o stesso giorno per le righe vecchie senza sessione.
function logGroups() {
  const out = [];
  (logRows || []).forEach((r, i) => {
    const key = r.s || 'giorno-' + String(r.t || '').slice(0, 10);
    let g = out[out.length - 1];
    if (!g || g.key !== key) out.push(g = {key, rows:[], workflow:String(r.s || '').startsWith('workflow')});
    g.rows.push({r, i});
  });
  return out;
}

function logLine({r, i}) {
  const more = r.detail || r.run, open = more && logOpen === i;
  return `<div class="log-row log-${setEsc(String(r.level || '').toLowerCase())}${more ? ' log-more' : ''}"${more ? ` data-sp="log-x" data-i="${i}"` : ''}>
    <span class="log-t">${setEsc(logTime(r.t))}</span>
    <span class="log-b"><b>${setEsc(LOG_AREAS[r.area] || r.area || '')}</b>${setEsc(r.text || '')}${more && !open ? ' <i>›</i>' : ''}
    ${open ? `<pre class="log-d">${setEsc(r.detail || '')}</pre><span class="log-acts">
      <button type="button" class="ig-seg" data-sp="log-copy" data-i="${i}">Copia</button>
      ${r.run ? `<button type="button" class="ig-seg" data-sp="log-run" data-i="${i}">Apri run</button>` : ''}</span>` : ''}</span></div>`;
}

function logList() {
  // Solo avvisi ed errori: le righe normali (invii, salvataggi, GitHub) restano nel file ma qui non servono.
  const groups = logGroups().map(g => ({...g, rows:g.rows.filter(x => logBad(x.r))})).filter(g => g.rows.length);
  if (!groups.length) return xtraEmpty('Nessun problema negli ultimi 30 giorni. Tutto a posto. ✓');
  let html = '', day = null;
  groups.forEach((g, n) => {
    const last = g.rows[0].r, first = g.rows[g.rows.length - 1].r;
    const d = logDay(last.t);
    if (d !== day) { day = d; html += `<div class="sp-lbl">${setEsc(d)}</div>`; }
    const errs = g.rows.filter(x => x.r.level === 'ERROR').length, warns = g.rows.length - errs;
    const title = g.workflow ? 'Emoji squadre (automatico)' : 'Sessione';
    const stats = [errs && `${errs} error${errs > 1 ? 'i' : 'e'}`, warns && `${warns} avvis${warns > 1 ? 'i' : 'o'}`].filter(Boolean);
    html += `<div class="log-card${errs ? ' log-c-error' : ' log-c-warn'}">
      <div class="log-head"><span class="log-dot"></span><span class="sp-two">${title} · ${setEsc(logTime(first.t))}${first !== last ? '–' + setEsc(logTime(last.t)) : ''}
        <small>${setEsc(stats.join(' · '))}</small></span></div>
      <div class="log-list">${g.rows.map(logLine).join('')}</div></div>`;
  });
  return html;
}

function logRender() {
  const box = $('setPage');
  box.innerHTML = spNav('Problemi') + `<div class="sp-body">
    <p class="sp-note">Solo errori e avvisi degli ultimi 30 giorni, una sessione per riquadro. Tocca una riga con › per i dettagli da copiare.</p>
    <div id="logRows">${logRows ? logList() : xtraEmpty('Carico…')}</div></div>`;
}

async function logAct(act, btn) {
  const r = (logRows || [])[Number(btn.dataset.i)];
  if (act === 'log-f') { logOnlyWarn = btn.dataset.v === '1'; logOpen = -1; haptic('select'); renderSetPage(); }
  else if (act === 'log-g') {
    const k = btn.dataset.k, first = logGroups()[0];
    if (!logShownGroups.size && first && !logOnlyWarn) logShownGroups.add(first.key);   // la prima era aperta da sola
    if (logShownGroups.has(k)) logShownGroups.delete(k); else logShownGroups.add(k);
    if (!logShownGroups.size) logShownGroups.add('-');                                  // tutte chiuse davvero
    haptic('select'); renderSetPage();
  }
  else if (act === 'log-x') { const i = Number(btn.dataset.i); logOpen = logOpen === i ? -1 : i; haptic('select'); renderSetPage(); }
  else if (act === 'log-copy' && r) {
    // Riga completa da incollare a chi deve sistemare il problema.
    const text = [`${r.t} ${r.level} ${r.area} | ${r.text}`, r.detail, r.run].filter(Boolean).join('\n');
    try { await navigator.clipboard.writeText(text); setToast('Copiato.'); haptic('success'); }
    catch (_) { setToast('Copia non riuscita.', true); }
  }
  else if (act === 'log-run' && r && r.run) { if (tg && tg.openLink) tg.openLink(r.run); else window.open(r.run, '_blank', 'noopener'); }
}
