/* Mini App ImageGen JR. File caricati in ordine da index.html: l'ordine conta. */
/* ---------- Barra in alto stile Apple ---------- */
// Passaggi fatti di una sola scelta: si va avanti toccando la riga, quindi niente "Fine".
const NAV_AUTO = new Set(['tablecomp','tableview','competition','side','kit','jrratio','jrstyle','calmonth','pose','moment','mdpick','sentlist','igsent','igtg','igphr','iqpick','iqmode','bdplayer','awplayer','bdmode','awkind','goaltype','natkind']);
function syncNav() {
  const home = document.body.classList.contains('home-mode');
  const screenName = previewMode ? 'preview' : (home ? 'home' : flow[flowIndex]);
  document.body.classList.toggle('preview-mode', !!previewMode);
  const screen = document.querySelector(`[data-screen="${screenName}"]`);
  const h1 = screen && screen.querySelector('h1');
  $('navTitle').textContent = home ? '' : (previewMode ? 'Anteprima' : (h1 ? h1.textContent.trim() : stepTitle(screenName)));
  const req = currentRequest();
  const opp = selectedTeam ? displayTeamName(selectedTeam.name) : '';
  const sub = home || !req || LIVE ? '' : req.title + (opp ? ` · ${opp}` : '');
  $('navSub').textContent = sub === $('navTitle').textContent ? '' : sub;   // niente "Ultimi invii / Ultimi invii"
  const back = $('backButton');
  $('closeWorkflowButton').hidden = !home;
  $('navBack').hidden = home || LIVE && !previewMode && flowIndex === 0;
  $('navBack').disabled = back.disabled;
  $('navBackText').textContent = !home && !previewMode && flowIndex === 0 && !LIVE ? 'Home' : '';
  const next = $('nextButton');
  const busyLabel = /…/.test(next.textContent) ? next.textContent.replace(/[›✓]/g, '').trim() : '';
  $('navDone').hidden = home || !!previewMode || NAV_AUTO.has(screenName);
  $('navDone').disabled = next.disabled;
  // Ultimo passaggio: niente "Fine" in alto, tasto giallo "Anteprima" in basso (come "Invia").
  const lastStep = !home && !previewMode && isLastStep() && !NAV_AUTO.has(screenName);
  document.body.classList.toggle('last-step', lastStep);
  if (lastStep) $('navDone').hidden = true;
  $('navDone').textContent = busyLabel || 'Fine';
  document.querySelectorAll('textarea.field-input').forEach(el => { if (el.offsetParent) fitTextarea(el); });
  document.querySelectorAll('#navTools .nav-tools-g').forEach(g => g.classList.toggle('on', g.dataset.for === screenName && !home));
}

// I campi di testo lunghi si allungano col contenuto (anche quando il testo arriva da Gazzetta/Sky o dal sito).
function fitTextarea(el) {
  el.style.height = 'auto';                                   // nascosto: resta l'altezza minima
  if (el.offsetParent) el.style.height = el.scrollHeight + 2 + 'px';
}
function initTextareas() {
  document.querySelectorAll('textarea.field-input').forEach(el => {
    el.addEventListener('input', () => fitTextarea(el));
    const desc = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value');
    Object.defineProperty(el, 'value', {get() { return desc.get.call(this); },
      set(v) { desc.set.call(this, v); requestAnimationFrame(() => fitTextarea(el)); }});
  });
}

function initNav() {
  initTextareas();
  document.querySelectorAll('.ios-in[type=date], .ios-in[type=time]').forEach(el =>
    el.addEventListener('click', () => { try { el.showPicker(); } catch (_) {} }));
  // Icone e tasti in alto delle schermate (A mano, Scegli foto, Modifica, Svuota…) vanno nella barra.
  document.querySelectorAll('[data-screen] .photo-head, [data-screen] .cal-head').forEach(head => {
    const group = document.createElement('span');
    group.className = 'nav-tools-g';
    group.dataset.for = head.closest('[data-screen]').dataset.screen;
    [...head.children].filter(el => el.tagName !== 'H1' && !el.classList.contains('eyebrow')).forEach(el => group.appendChild(el));
    if (group.children.length) $('navTools').appendChild(group);
  });
  $('navBack').addEventListener('click', () => $('backButton').click());
  $('navDone').addEventListener('click', () => $('nextButton').click());
  const watch = new MutationObserver(syncNav);
  ['nextButton', 'backButton'].forEach(id => watch.observe($(id), {attributes:true, childList:true, characterData:true, subtree:true}));
  syncNav();
}

/* ---------- Impostazioni › Squadre e loghi ---------- */
// Correzioni salvate dal servizio nel repo degli asset (team_overrides/): valgono anche per LiveScore.
// Ogni squadra del catalogo porta: override_key/override (correzioni), aliases_fclogo (nomi originali),
// display_name (nome scelto), logo_custom + logo_fclogo (logo caricato e originale), manual (squadra nuova).
let espnTeams = [];
let espnTeamsJob = null;
let setEdit = null;     // stato del pannello aperto
let setToastTimer = 0;

function setToast(text, warn=false) {
  const el = $('setToast');
  el.textContent = text;
  el.classList.toggle('warn', warn);
  el.classList.add('show');
  clearTimeout(setToastTimer);
  setToastTimer = setTimeout(() => el.classList.remove('show'), warn ? 6000 : 2400);
}

async function loadEspnTeams() {
  if (LIVE || !directBase || !session || espnTeams.length || espnTeamsJob) return espnTeamsJob;
  espnTeamsJob = netFetch(`${directBase}/espnteams?session=${encodeURIComponent(session)}`, {}, 20000)
    .then(r => r.json()).then(body => { if (body && body.ok) espnTeams = body.teams || []; })
    .catch(() => {}).finally(() => {
      espnTeamsJob = null;
      if ($('setOv').classList.contains('open')) { renderSetList(); setMenuBadge(); markSetSeen(); } else updateSetBadge();
    });
  return espnTeamsJob;
}

// Nomi ESPN del calendario Juventus che non portano a nessuna squadra (niente logo).
const unmatchedEspn = () => teamsLoaded ? espnTeams.filter(t => !findTeamByName(t.name)) : [];

// Numerino della ⚙: solo le squadre senza logo mai viste. Aprendo le Impostazioni diventano "viste"
// (ricordate su questo telefono); la lista "Da sistemare" le mostra comunque tutte.
const SET_SEEN_KEY = 'imagegen.settings.seen';
function setSeen() {
  try { return new Set(JSON.parse(localStorage.getItem(SET_SEEN_KEY) || '[]')); } catch (_) { return new Set(); }
}
function markSetSeen() {
  const seen = setSeen();
  unmatchedEspn().forEach(x => seen.add(norm(x.name)));
  try { localStorage.setItem(SET_SEEN_KEY, JSON.stringify([...seen].slice(-300))); } catch (_) {}
  updateSetBadge();
}

function updateSetBadge() {
  const seen = setSeen();
  const n = unmatchedEspn().filter(x => !seen.has(norm(x.name))).length;
  const b = $('setBadge');
  b.hidden = !n;
  b.textContent = n > 9 ? '9+' : String(n);
}

function openSettings() {
  haptic('select');
  $('setQ').value = '';
  setFindQ = '';
  loadTeamNames();
  $('setOv').classList.add('open');
  showSetView('menu');
  renderSetList();
  markSetSeen();
  loadEspnTeams();
}
const closeSettings = () => { closeSetSheet(); $('setOv').classList.remove('open'); };

// Prima pagina: ricerca su tutto, quattro riquadri (Squadre, Fonti, Testi, Emoji) e tre righe sotto.
let setView = 'menu', setFindQ = '';
const SET_TILES = [
  ['Squadre', 'Logo, nome, emoji', 'shield', () => { haptic('select'); showSetView('teams'); }],
  ['Fonti', 'News e Instagram', 'news', () => hubOpen('hub-src')],
  ['Testi', 'Messaggi, frasi, TV', 'chat', () => hubOpen('hub-txt')],
  ['Emoji', 'Canale e bandiere', 'smile', () => openChannelEmoji()],
];
// Pagine con dentro più voci: [nome, riga grigia, apri].
const SET_HUBS = {
  'hub-src': ['Fonti', [['Fonti delle News', 'Giornalisti e giornali della riga 📲: nome, X, emoji', () => openSources()],
                        ['Nomi Instagram', 'Profili per le citazioni IG', () => openXtra('ign')]]],
  'hub-txt': ['Testi', [['Messaggi', 'I testi che partono con ogni grafica', () => openMessages()],
                        ['Frasi pronte', 'Testi da riusare nelle grafiche', () => openXtra('phr')],
                        ['Canale TV del Matchday', 'Dove si vede la partita', () => openXtra('tv')]]],
};
function hubOpen(hub) {
  haptic('select');
  setTeam = null; setDraft = null; setStack = [hub];
  renderSetPage();
}
// Apre una pagina dalla pagina-gruppo: tornando indietro si torna al gruppo.
function hubGo(hub, n) {
  SET_HUBS[hub][1][n][2]();
  setStack.unshift(hub);
}
function hubRender(page) {
  const [title, rows] = SET_HUBS[page];
  $('setPage').innerHTML = spNav(title) + `<div class="sp-body"><div class="sp-list">${rows.map(([t, sub], n) =>
    `<button type="button" class="sp-item" data-sp="hub-go" data-n="${n}"><span class="sp-two">${setEsc(t)}<small>${setEsc(sub)}</small></span><span class="sp-chev">›</span></button>`).join('')}</div></div>`;
}

function renderSetMenu() {
  const box = $('setMenu');
  const n = unmatchedEspn().length;
  box.innerHTML = `<label class="cal-search set-search set-find">${spIco('search', 18)}<input id="setFindQ" type="text" placeholder="Cerca squadra, fonte, emoji…" autocomplete="off" autocapitalize="words" spellcheck="false" value="${setEsc(setFindQ)}"></label>
    <div id="setFound"></div>
    <div id="setHome"${setFindQ.trim() ? ' hidden' : ''}>
      <div class="set-tiles">${SET_TILES.map(([t, sub, ic], k) => `<button type="button" class="set-tile" data-k="${k}">${spIco(ic, 24)}
        <span><b>${t}${k === 0 && n ? `<i class="set-bdg">${n}</i>` : ''}</b><small>${sub}</small></span></button>`).join('')}</div>
      <div class="set-card">
        <button type="button" class="set-mi" data-r="sent"><span class="set-ic">${spIco('clock', 21)}</span><span class="set-mt"><b>Ultimi invii</b></span><span class="chev">›</span></button>
        <button type="button" class="set-mi" data-r="col"><span class="set-ic">${spIco('drop', 21)}</span><span class="set-mt"><b>Colori delle grafiche</b></span><span class="chev">›</span></button>
        <button type="button" class="set-mi" data-r="log"><span class="set-ic">${spIco('alert', 21)}</span><span class="set-mt"><b>Problemi</b></span><span class="set-cnt" id="setProbN" hidden></span><span class="chev">›</span></button>
      </div>
    </div>`;
  box.querySelectorAll('.set-tile').forEach(b => b.addEventListener('click', () => SET_TILES[Number(b.dataset.k)][3]()));
  box.querySelector('[data-r="sent"]').addEventListener('click', () => { closeSettings(); openRequest(REQUESTS.find(r => r.id === 'sent')); });
  box.querySelector('[data-r="col"]').addEventListener('click', () => openXtra('col'));
  box.querySelector('[data-r="log"]').addEventListener('click', openLog);
  const q = $('setFindQ');
  q.addEventListener('input', () => { setFindQ = q.value; $('setHome').hidden = !!setFindQ.trim(); setFindRender(); });
  setFindRender();
  setProbCount();
}

// Numero delle squadre da sistemare sul riquadro Squadre (senza ridisegnare la pagina: la ricerca resta com'è).
function setMenuBadge() {
  const b = $('setMenu').querySelector('.set-tile[data-k="0"] b');
  if (!b) return;
  const n = unmatchedEspn().length;
  b.innerHTML = `Squadre${n ? `<i class="set-bdg">${n}</i>` : ''}`;
}

// Numero dei problemi delle ultime 24 ore accanto a "Problemi".
function setProbCount() {
  setPost({action:'log'}).then(b => {
    logRows = b.rows || [];
    const day = Date.now() - 864e5;
    const k = logRows.filter(r => r.level !== 'INFO' && new Date(r.t).getTime() > day).length;
    const el = $('setProbN');
    if (el) { el.hidden = !k; el.textContent = k; }
  }).catch(() => {});
}

// Ricerca della pagina iniziale: squadre (subito), fonti ed emoji (caricate la prima volta che si cerca).
let setFindLoading = false;
function setFindRender() {
  const box = $('setFound'), q = norm(setFindQ);
  if (!box) return;
  box.innerHTML = '';
  if (!q) return;
  if ((!srcList || !cheList) && !setFindLoading) {
    setFindLoading = true;
    Promise.all([srcList ? null : setPost({action:'news_sources'}).then(b => { srcList = b.sources || []; if (b.packs && b.packs.length) chPacks = b.packs; }),
                 cheList ? null : setPost({action:'channel_emoji'}).then(b => { cheList = b.emoji || []; if (b.packs && b.packs.length) chPacks = b.packs; })])
      .catch(() => {}).finally(() => { setFindLoading = false; if (setView === 'menu') setFindRender(); });
  }
  const group = (title, items) => {
    if (!items.length) return;
    const h = document.createElement('div'); h.className = 'set-grp'; h.textContent = title; box.appendChild(h);
    const card = document.createElement('div'); card.className = 'set-card'; box.appendChild(card);
    items.forEach(([face, label, sub, open]) => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'set-mi';
      b.innerHTML = `<span class="set-ic"></span><span class="set-mt"><b></b><small></small></span><span class="chev">›</span>`;
      if (typeof face === 'function') face(b.firstChild); else b.firstChild.innerHTML = face;
      b.querySelector('b').textContent = label;
      b.querySelector('small').textContent = sub;
      b.addEventListener('click', open);
      card.appendChild(b);
    });
  };
  group('Squadre', searchTeams(teams, setFindQ).slice(0, 6).map(t => [el => { el.classList.add('logo'); fillLogo(el, t); },
    displayTeamName(t.name), changesText(t) || 'Logo, nome, hashtag, emoji', () => openTeamSheet(t)]));
  group('Fonti', (srcList || []).map((r, i) => ({r, i})).filter(({r}) => norm(r.name + ' ' + r.x).includes(q)).slice(0, 6)
    .map(({r, i}) => [srcFace(r.thumb, r.kind, 26, r.id), r.name, `${r.kind} ${r.x}`, () => { openSourcesAt(i); }]));
  group('Emoji', (cheList || []).map((r, i) => ({r, i})).filter(({r}) => norm(r.label + ' ' + r.section).includes(q)).slice(0, 8)
    .map(({r, i}) => [cheFace(r, 26), r.label, r.section, () => { openChannelEmojiAt(i); }]));
  if (!box.children.length) box.innerHTML = xtraEmpty(setFindLoading ? 'Cerco…' : 'Niente trovato.');
  else chAnimate(box);
}
function showSetView(view) {
  setView = view;
  const teamsView = view === 'teams';
  $('setMenu').hidden = teamsView;
  $('setTeams').hidden = !teamsView;
  $('setTitle').textContent = teamsView ? 'Squadre' : 'Impostazioni';
  $('setBack').querySelector('span').textContent = teamsView ? 'Indietro' : 'Home';
  if (teamsView) renderSetList(); else renderSetMenu();
}

// Riga dell'elenco: logo (o cerchio vuoto per i nomi ESPN senza squadra), nome e una riga grigia.
function setRow(team, title, sub) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'set-row';
  b.innerHTML = `${team ? '<span class="logo"></span>' : '<span class="set-ph"></span>'}<div><div class="t"></div><div class="s"></div></div><span class="chev">›</span>`;
  if (team) fillLogo(b.querySelector('.logo'), team);
  b.querySelector('.t').textContent = title;
  b.querySelector('.s').textContent = sub;
  return b;
}

const customAliases = team => (team.override && team.override.aliases) || [];
// Cosa hai cambiato, in una riga: "Logo · Nome · 1 nome ESPN".
function changesText(team) {
  if (team.manual) return 'Aggiunta da te';
  const n = customAliases(team).length;
  return [team.logo_custom ? 'Logo' : '', team.display_name ? 'Nome' : '', team.override && team.override.tag ? 'Hashtag' : '',
    n ? `${n} nome ESPN${n > 1 ? ' in più' : ''}` : '']
    .filter(Boolean).join(' · ');
}

// Senza ricerca: solo "Da sistemare" e "Modificate" (se ci sono). Con la ricerca: tutto.
function renderSetList() {
  const box = $('setList');
  box.innerHTML = '';
  const q = $('setQ').value;
  const qn = norm(q);
  const grp = text => { const d = document.createElement('div'); d.className = 'set-grp'; d.textContent = text; box.appendChild(d); };
  const empty = text => { const d = document.createElement('div'); d.className = 'set-empty'; d.textContent = text; box.appendChild(d); };
  const missing = unmatchedEspn().filter(x => !qn || norm(x.name).includes(qn));
  const modified = teams.filter(x => x.override_key);
  const addMissing = () => missing.forEach(x => {
    const r = setRow(null, x.name, 'Senza logo · nome ESPN');
    r.addEventListener('click', () => openFixSheet(x.name));
    box.appendChild(r);
  });
  // Squadre senza logo (solo nome e hashtag di LiveScore): si trovano solo cercando.
  const noLogo = () => (teamNames || []).filter(r => !findTeamByName(r.espn));
  const addNames = list => list.forEach(r => box.appendChild(nmRow(r)));
  const addTeams = list => list.forEach(team => {
    const r = setRow(team, displayTeamName(team.name), team.override_key ? changesText(team) : (customAliases(team)[0] || ''));
    r.addEventListener('click', () => openTeamSheet(team));
    box.appendChild(r);
  });
  if (qn) {
    const found = searchTeams(teams, q);
    const names = noLogo().filter(r => [r.espn, r.name, r.tag].some(v => norm(v).includes(qn))).slice(0, 40);
    if (missing.length) { grp('Da sistemare'); addMissing(); }
    if (found.length) { grp('Squadre'); addTeams(found); }
    if (names.length) { grp('Senza logo'); addNames(names); }
    if (!missing.length && !found.length && !names.length) {
      empty(teamNamesJob ? 'Cerco…' : 'Nessuna squadra trovata.');
      if (!teamNamesJob) {
        const b = setRow(null, `Aggiungi “${q.trim()}”`, 'Nome ESPN nuovo: nome mostrato e hashtag');
        b.classList.add('nm');
        b.addEventListener('click', () => openNameSheet(null, q.trim()));
        box.appendChild(b);
      }
    }
    return;
  }
  const namesMine = noLogo().filter(r => r.custom);
  if (missing.length) { grp('Da sistemare'); addMissing(); }
  else if (espnTeamsJob) empty('Controllo il calendario ESPN…');
  if (modified.length || namesMine.length) { grp('Modificate'); addTeams(modified); addNames(namesMine); }
  if (!missing.length && !modified.length && !namesMine.length && !espnTeamsJob)
    empty('Tutto a posto. Cerca una squadra per cambiarne logo, nome o hashtag.');
}

/* --- pannello: modifica squadra --- */

/* --- pannello: nome ESPN senza squadra --- */


// Logo mostrato ora nel pannello: caricato (anteprima), originale fclogo (dopo "Torna a fclogo") o attuale.

// Posizione dello stemma nel quadrato (percentuali): frame = {x, y, s} come nel servizio.
function frameStyle(frame, aspect) {
  const f = frame || {x:0, y:0, s:1};
  const w = aspect >= 1 ? f.s : f.s * aspect, h = aspect >= 1 ? f.s / aspect : f.s;
  return `left:${(50 + (f.x - w / 2) * 100).toFixed(2)}%;top:${(50 + (f.y - h / 2) * 100).toFixed(2)}%;width:${(w * 100).toFixed(2)}%;height:${(h * 100).toFixed(2)}%`;
}

// Blocco logo: riquadro 1:1 come i PNG fclogo, che è anche l'editor (si trascina quando c'è un logo
// nuovo o "Sposta" su quello salvato) + una riga di icone: carica, cerca su fclogo, link, usa.

function bindEditor(e) {
  const box = $('setEdBox');
  if (!box) return;
  const img = $('setEdImg');
  const paint = () => {
    img.setAttribute('style', `--m:url('${e.preview}');${frameStyle(e.frame, e.aspect)}`);
    $('setEdV').classList.toggle('on', e.frame.x === 0);
    $('setEdH').classList.toggle('on', e.frame.y === 0);
  };
  const clamp = v => Math.max(-0.5, Math.min(0.5, v));
  const hold = snapHold();                                     // centro: solo tenendo fermo il dito (07-foto-post.js)
  const pts = new Map();
  let start = null;
  const begin = () => {
    const p = [...pts.values()];
    start = {x:e.frame.x, y:e.frame.y, s:e.frame.s, cx:p.reduce((a, q) => a + q.x, 0) / p.length, cy:p.reduce((a, q) => a + q.y, 0) / p.length,
             d:p.length > 1 ? Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) : 0};
  };
  box.addEventListener('pointerdown', ev => { if (ev.target.closest('.set-ed-c')) return; try { box.setPointerCapture(ev.pointerId); } catch (_) {} pts.set(ev.pointerId, {x:ev.clientX, y:ev.clientY}); begin(); });
  box.addEventListener('pointermove', ev => {
    if (!pts.has(ev.pointerId) || !start) return;
    pts.set(ev.pointerId, {x:ev.clientX, y:ev.clientY});
    const p = [...pts.values()], size = box.getBoundingClientRect().width;
    const cx = p.reduce((a, q) => a + q.x, 0) / p.length, cy = p.reduce((a, q) => a + q.y, 0) / p.length;
    const was = [e.frame.x === 0, e.frame.y === 0];
    const {pos, hit} = hold.at([start.x + (cx - start.cx) / size, start.y + (cy - start.cy) / size], [0, 0], [0.012, 0.012]);
    e.frame.x = clamp(pos[0]);
    e.frame.y = clamp(pos[1]);
    if ((hit[0] && !was[0]) || (hit[1] && !was[1])) haptic('select');
    if (p.length > 1 && start.d) e.frame.s = Math.max(0.3, Math.min(1.1, start.s * Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) / start.d));
    e.moved = true;
    paint();
  });
  const end = ev => { pts.delete(ev.pointerId); if (pts.size) begin(); else { start = null; hold.end(); } };
  box.addEventListener('pointerup', end);
  box.addEventListener('pointercancel', end);
  paint();
}





// Nome ESPN senza squadra: selettore piccolo "Nuova squadra | Già nel catalogo".


async function setPost(payload, timeout = 45000) {
  const r = await netFetch(`${directBase}/settings`, {
    method:'POST', headers:{'Content-Type':'application/json','X-ImageGEN-Session':session},
    body:JSON.stringify({v:1, session, ...payload})
  }, timeout);
  const body = await r.json().catch(() => ({}));
  if (!r.ok || !body.ok) throw new Error(body.error || 'Operazione non riuscita.');
  return body;
}

// Aggiorna l'elenco squadre con la riga rimandata dal servizio (o la toglie se la squadra nuova è stata eliminata).
function applySavedTeam(key, row) {
  const same = t => (key && t.override_key === key) || (row && !row.manual && norm(t.name) === norm(row.name));
  const i = teams.findIndex(same);
  if (row) { if (i >= 0) teams[i] = row; else teams.push(row); }
  else if (i >= 0) teams.splice(i, 1);
  resolveTeamAliases();
  saveCatalogCache();
  updateSetBadge();
  if (selectedTeam && row && norm(selectedTeam.name) === norm(row.name)) selectedTeam = row;
}



/* --- Squadre e loghi: pagine una dentro l'altra (stile Impostazioni Apple) ---
   Pila di pagine sopra l'elenco: team → logo / name / espn; fix → new (→ logo/name/espn) / link.
   Ogni pagina con "Salva" salva subito sul servizio; la squadra nuova si crea con "Crea squadra". */
let setStack = [];      // pagine aperte, l'ultima è quella visibile
let setTeam = null;     // squadra aperta (o bozza della squadra nuova)
let setDraft = null;    // modifiche della pagina Logo / Nome / Nomi ESPN aperta
let setBusy = false;

const SP_ICONS = {
  phone:'<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
  search:'<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
  undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
  link:'<path d="M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.07 0l-3 3a5 5 0 0 0 7.07 7.07l1.5-1.5"/>',
  lock:'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  target:'<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/><path d="M12 1v4M12 19v4M1 12h4M19 12h4"/>',
  move:'<path d="M12 2v20M2 12h20M12 2l-3 3M12 2l3 3M12 22l-3-3M12 22l3-3M2 12l3-3M2 12l3 3M22 12l-3-3M22 12l-3 3"/>',
  chev:'<path d="M15 5l-7 7 7 7"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  chat:'<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
  news:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h10M7 12h10M7 16h6"/>',
  smile:'<circle cx="12" cy="12" r="9"/><path d="M8.5 14.5a4.5 4.5 0 0 0 7 0"/><path d="M9 9.5h.01M15 9.5h.01"/>',
  tv:'<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M8 21h8M12 18v3"/>',
  shield:'<path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z"/>',
  quote:'<path d="M7 7h4v4c0 3-1.5 5-4 6M15 7h4v4c0 3-1.5 5-4 6"/>',
  drop:'<path d="M12 3s7 7.5 7 12a7 7 0 0 1-14 0c0-4.5 7-12 7-12z"/>',
  at:'<circle cx="12" cy="12" r="4"/><path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8"/>',
  alert:'<path d="M12 3l9.5 17h-19z"/><path d="M12 10v4M12 17.5h.01"/>'
};
const spIco = (name, size=24) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${SP_ICONS[name]}</svg>`;
function setEsc(text) { const d = document.createElement('div'); d.textContent = String(text ?? ''); return d.innerHTML; }

// Stato della squadra aperta, ricavato dalla riga del catalogo (con le correzioni già applicate).
function teamState(team) {
  return {
    team, isNew:false, manual:!!team.manual, key:team.override_key || '', base:team.manual ? null : team.name,
    custom:team.display_name || '', nameOrig:team.manual ? team.name : baseDisplayName(team.name),
    locked:team.manual ? [] : [...new Set([team.name, ...(team.aliases_fclogo || team.aliases || [])])],
    aliases:customAliases(team).slice(), hasCustom:!!team.logo_custom,
    tag:(team.override && team.override.tag) || '', tagOrig:baseTagOf(team),
    current:team.logo || '', fclogo:team.logo_custom ? (team.logo_fclogo || '') : (team.manual ? '' : (team.logo || ''))
  };
}
const setShownName = T => T.isNew ? T.custom || T.espn : (T.custom || T.nameOrig);

function openTeamSheet(team) {
  haptic('select');
  setTeam = teamState(team);
  setStack = ['team'];
  renderSetPage();
  // Il pacchetto ha solo miniature: logo nitido dal servizio.
  const T = setTeam;
  emoLoadTeam(T);
  setPost({action:'logo_current', name:team.name}).then(r => {
    if (setTeam !== T) return;
    if (r.current) T.current = r.current;
    if (r.fclogo) T.fclogo = r.fclogo;
    renderSetPage();
  }).catch(() => {});
}

function openFixSheet(espnName) {
  haptic('select');
  setTeam = {espn:espnName};
  setStack = ['fix'];
  renderSetPage();
}

function closeSetSheet() {
  setStack = []; setTeam = null; setDraft = null;
  $('setPage').hidden = true;
  $('setPage').innerHTML = '';
}

function spPush(page) {
  haptic('select');
  const T = setTeam;
  if (page === 'logo') setDraft = {logo:'keep', preview:'', aspect:1, frame:null, repos:false, moved:false,
    ...(T.isNew && T.pending ? {logo:T.pending.logo, preview:T.pending.preview, aspect:T.pending.aspect, frame:{...T.pending.frame}} : {})};
  if (page === 'name') setDraft = {name:setShownName(T)};
  if (page === 'tag') setDraft = {tag:T.tag || ''};
  if (page === 'espn') setDraft = {aliases:T.aliases.slice(), adding:false};
  if (page === 'link') setDraft = {q:''};
  if (page === 'emoji' && !emoOpen()) return;
  setStack.push(page);
  renderSetPage();
}
function spPop() {
  if (['emoji-pack', 'src-emoji'].includes(setStack.pop())) { renderSetPage(); return; }   // la scelta in corso resta
  setDraft = null;
  if (!setStack.length) { closeSetSheet(); renderSetList(); return; }
  renderSetPage();
}

function spNav(title, {save=false, cancel=false, saveLabel='Salva', saveOff=false, plus=''}={}) {
  const left = cancel ? '<button type="button" class="sp-l" data-sp="back">Annulla</button>'
    : `<button type="button" class="sp-l sp-back" data-sp="back">${spIco('chev', 22)}<span>Indietro</span></button>`;
  const right = save ? `<button type="button" class="sp-r" data-sp="save" ${saveOff || setBusy ? 'disabled' : ''}>${setBusy ? '…' : saveLabel}</button>` : plus ? `<button type="button" class="sp-r sp-plus" data-sp="${plus}" aria-label="Aggiungi">${spIco('plus', 24)}</button>` : '<span></span>';
  return `<div class="sp-nav">${left}<b>${setEsc(title)}</b>${right}</div>`;
}
const spRow = (label, value, page, warn=false) =>
  `<button type="button" class="sp-item" data-go="${page}"><span>${label}</span><span class="sp-v${warn ? ' warn' : ''}">${value}</span><span class="sp-chev">›</span></button>`;
const spLogo = (uri, size) => uri
  ? `<span class="sp-logo" style="width:${size}px;height:${size}px;--m:url('${uri}')"></span>`
  : `<span class="sp-ph" style="width:${size}px;height:${size}px"></span>`;

function renderSetPage() {
  const page = setStack[setStack.length - 1];
  const box = $('setPage');
  if (!page) { box.hidden = true; return; }
  box.hidden = false;
  if (page.startsWith('emoji')) { emoRender(); return; }
  if (page.startsWith('msg')) { msgRender(page); return; }
  if (page.startsWith('src')) { srcRender(page); return; }
  if (page.startsWith('che')) { cheRender(page); return; }
  if (page === 'log') { logRender(); return; }
  if (SET_HUBS[page]) { hubRender(page); return; }
  if (XTRA_PAGES.has(page)) { xtraRender(page); return; }
  const T = setTeam, D = setDraft;
  let html = '';
  if (page === 'team' || page === 'new') {
    const isNew = page === 'new';
    const logo = isNew ? (T.pending ? T.pending.preview : '') : T.current;
    const nEspn = isNew ? T.aliases.length : T.locked.length + T.aliases.length;
    const sub = isNew ? (T.pending ? 'Pronta da creare' : 'Manca solo il logo')
      : T.manual ? 'Aggiunta da te' : (T.key ? 'Modificata da te' : 'Dal catalogo fclogo');
    const F = tfForm(T);
    html = spNav(isNew ? 'Nuova squadra' : setShownName(T), isNew ? {} : {save:true, saveOff:!tfChanged(T)}) + `<div class="sp-body">
      <button type="button" class="sp-hero tf-hero" data-go="logo">${isNew && T.pending ? `<span class="sp-sq">${frameLogo(T.pending)}</span>` : spLogo(logo, 92)}
        <p>${isNew && !T.pending ? '<b class="warn">Tocca qui per aggiungere il logo</b>' : `Tocca il logo per cambiarlo · ${sub}`}</p></button>
      <div class="sp-list">
        <label class="tf-field"><small>Nome</small><input id="tfName" type="text" maxlength="40" autocomplete="off" autocapitalize="words" spellcheck="false" value="${setEsc(F.name)}" placeholder="${setEsc(isNew ? T.espn : T.nameOrig)}"></label>
        <label class="tf-field"><small>Hashtag</small><span class="tf-hash">#<input id="tfTag" type="text" maxlength="30" autocomplete="off" autocapitalize="off" spellcheck="false" value="${setEsc(F.tag)}" placeholder="${setEsc(T.tagOrig || '')}"></span></label>
        ${isNew ? '' : spRow('Emoji', emoRowValue(T), 'emoji')}
      </div>
      <div class="sp-lbl">Nomi ESPN</div>
      <div class="sp-list tf-chips">${(T.locked || []).map(a => `<span class="tf-chip">${setEsc(a)}</span>`).join('')}${F.aliases.map((a, i) =>
        `<span class="tf-chip mine">${setEsc(a)}<button type="button" data-sp="tf-rm" data-i="${i}" aria-label="Togli ${setEsc(a)}">×</button></span>`).join('')}
        ${F.adding ? `<span class="tf-chip tf-new"><input id="tfAlias" type="text" maxlength="40" placeholder="Nome come lo scrive ESPN" autocomplete="off" spellcheck="false" list="tfAliasList"><button type="button" data-sp="tf-add-ok">Aggiungi</button></span>
          <datalist id="tfAliasList">${unmatchedEspn().map(x => `<option value="${setEsc(x.name)}">`).join('')}</datalist>`
          : '<button type="button" class="tf-chip tf-add" data-sp="tf-add">+ Aggiungi</button>'}</div>
      <p class="sp-note">Se ESPN scrive la squadra con uno di questi nomi, si usano questo logo e questo nome. Hashtag vuoto = quello originale${T.tagOrig ? ` (#${setEsc(T.tagOrig)})` : ''}.</p>
      ${isNew ? `<button type="button" class="sp-cta" data-sp="create" ${T.pending && !setBusy ? '' : 'disabled'}>${setBusy ? 'Creo…' : 'Crea squadra'}</button>`
        : T.key ? `<button type="button" class="sp-danger" data-sp="reset">${T.confirmReset ? 'Tocca di nuovo per confermare' : T.manual ? 'Elimina questa squadra' : 'Cancella tutte le personalizzazioni'}</button>` : ''}
      <div id="setErr" class="sp-err"></div></div>`;
  } else if (page === 'logo') {
    const live = !!D.preview;
    const uri = live ? D.preview : (D.logo === null ? T.fclogo : (T.isNew ? '' : T.current));
    const canOrig = !T.isNew && (T.hasCustom || live) && !!T.fclogo;
    const guides = live ? '<div class="set-ed-g safe"></div><div class="set-ed-g v" id="setEdV"></div><div class="set-ed-g h" id="setEdH"></div>' : '';
    const inner = uri ? `<i id="setEdImg" style="--m:url('${uri}');${frameStyle(live ? D.frame : null, live ? D.aspect : 1)}"></i>` : '';
    const corner = live ? `<button type="button" class="set-ed-c" data-sp="center" aria-label="Centra come fclogo">${spIco('target', 20)}</button>`
      : (!T.isNew && T.hasCustom && D.logo !== null ? `<button type="button" class="set-ed-c" data-sp="move" aria-label="Sposta logo">${spIco('move', 20)}</button>` : '');
    const changed = live || (D.logo === null && T.hasCustom);
    html = spNav('Logo', {save:true, cancel:true, saveLabel:T.isNew ? 'Fine' : 'Salva', saveOff:!changed}) + `<div class="sp-body sp-logo-page">
      <div class="sp-stage"><div class="set-ed-box sp-ed${live ? ' live' : ''}${uri ? '' : ' empty'}" id="setEdBox"${uri ? '' : ' data-sp="phone"'}>${guides}${inner}${uri ? '' : `<span class="set-ed-empty">${spIco('phone', 28)}Carica il logo</span>`}${corner}</div></div>
      <p class="sp-hint">${live ? 'Trascina per spostare · due dita per la dimensione' : '&nbsp;'}</p>
      <div class="sp-tiles${canOrig ? '' : ' two'}"><button type="button" class="sp-tile" data-sp="phone">${spIco('phone')}Telefono</button>
        <button type="button" class="sp-tile" data-sp="fcl-open">${spIco('search')}Cerca fclogo</button>
        ${canOrig ? `<button type="button" class="sp-tile" data-sp="orig">${spIco('undo')}Originale</button>` : ''}</div>
      <label class="sp-link">${spIco('link', 20)}<input id="setFcl" type="url" inputmode="url" placeholder="Incolla link fclogo.top" autocomplete="off" spellcheck="false"><button type="button" data-sp="fcl-use">Usa</button></label>
      <div id="setErr" class="sp-err"></div></div>`;
  } else if (page === 'name') {
    const orig = T.isNew ? T.espn : T.nameOrig;
    html = spNav('Nome', {save:true, cancel:true, saveLabel:T.isNew ? 'Fine' : 'Salva'}) + `<div class="sp-body">
      <div class="sp-lbl">Nome mostrato</div>
      <div class="sp-list"><input id="spName" class="sp-field" type="text" maxlength="40" autocomplete="off" autocapitalize="words" spellcheck="false" value="${setEsc(D.name)}" placeholder="${setEsc(orig)}"></div>
      ${T.isNew ? '' : `<p class="sp-note">Originale: <b>${setEsc(orig)}</b></p>
      <div class="sp-list"><button type="button" class="sp-item sp-act" data-sp="name-orig">Ripristina originale</button></div>`}
      <p class="sp-note sp-bottom">Vale per la mini app, le grafiche e LiveScore.</p>
      <div id="setErr" class="sp-err"></div></div>`;
  } else if (page === 'tag') {
    html = spNav('Hashtag', {save:true, cancel:true, saveLabel:T.isNew ? 'Fine' : 'Salva'}) + `<div class="sp-body">
      <div class="sp-lbl">Hashtag</div>
      <div class="sp-list"><label class="sp-item"><span>#</span><input id="spTag" class="sp-field sp-inline" type="text" maxlength="30" autocomplete="off" autocapitalize="off" spellcheck="false" value="${setEsc(D.tag)}" placeholder="${setEsc(T.tagOrig || '')}"></label></div>
      ${T.tagOrig ? `<p class="sp-note">Originale: <b>#${setEsc(T.tagOrig)}</b>. Campo vuoto = originale.</p>` : ''}
      <p class="sp-note sp-bottom">Nei messaggi di LiveScore, es. #Juve${setEsc(D.tag || T.tagOrig || '')}.</p>
      <div id="setErr" class="sp-err"></div></div>`;
  } else if (page === 'espn') {
    html = spNav('Nomi ESPN', {save:true, cancel:true, saveLabel:T.isNew ? 'Fine' : 'Salva'}) + `<div class="sp-body">
      ${T.locked && T.locked.length ? `<div class="sp-lbl">Dal catalogo</div><div class="sp-list">${T.locked.map(a => `<div class="sp-item"><span>${setEsc(a)}</span><span class="sp-v">${spIco('lock', 16)}</span></div>`).join('')}</div>` : ''}
      <div class="sp-lbl">Aggiunti da te</div>
      <div class="sp-list">${D.aliases.map((a, i) => `<div class="sp-item"><span>${setEsc(a)}</span><button type="button" class="sp-rm" data-sp="rm" data-i="${i}" aria-label="Togli ${setEsc(a)}">−</button></div>`).join('')}
        ${D.adding ? `<div class="sp-item"><input id="spAlias" class="sp-field sp-inline" type="text" maxlength="40" placeholder="Nome come lo scrive ESPN" autocomplete="off" spellcheck="false" list="spAliasList"><button type="button" class="sp-add-ok" data-sp="add-ok">Aggiungi</button></div>
          <datalist id="spAliasList">${unmatchedEspn().map(x => `<option value="${setEsc(x.name)}">`).join('')}</datalist>`
          : `<button type="button" class="sp-item sp-act" data-sp="add">Aggiungi nome</button>`}</div>
      <p class="sp-note">Se ESPN scrive la squadra con uno di questi nomi, si usano questo logo e questo nome.</p>
      <div id="setErr" class="sp-err"></div></div>`;
  } else if (page === 'nm') {
    box.innerHTML = nmPage();
    ['nmEspn', 'nmName', 'nmTag'].forEach(id => { const el = $(id); if (el) el.addEventListener('input', () => { D[id.slice(2).toLowerCase()] = el.value; }); });
    return;
  } else if (page === 'fix') {
    html = spNav('') + `<div class="sp-body">
      <div class="sp-hero">${spLogo('', 92)}<h2>${setEsc(T.espn)}</h2><p>Nel calendario ESPN, senza logo</p></div>
      <div class="sp-list">
        <button type="button" class="sp-item sp-big" data-sp="to-new"><span class="sp-ic">${spIco('plus', 22)}</span><span class="sp-two">Crea squadra nuova<small>Logo e nome tuoi</small></span><span class="sp-chev">›</span></button>
        <button type="button" class="sp-item sp-big" data-go="link"><span class="sp-ic">${spIco('link', 22)}</span><span class="sp-two">È già nel catalogo<small>Collegala a una squadra esistente</small></span><span class="sp-chev">›</span></button>
      </div></div>`;
  } else if (page === 'link') {
    const found = norm(D.q) ? searchTeams(teams, D.q).slice(0, 8) : [];
    html = spNav(`Collega ${T.espn}`) + `<div class="sp-body">
      <label class="sp-search">${spIco('search', 20)}<input id="spLinkQ" type="text" placeholder="Cerca la squadra" autocomplete="off" autocapitalize="words" spellcheck="false" value="${setEsc(D.q)}"></label>
      ${found.length ? `<div class="sp-list" id="spLinkList"></div>` : ''}
      <p class="sp-note">Tocca la squadra: d’ora in poi “${setEsc(T.espn)}” di ESPN userà il suo logo e il suo nome.</p>
      <div id="setErr" class="sp-err"></div></div>`;
    box.innerHTML = html;
    const list = $('spLinkList');
    found.forEach(team => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'sp-item';
      b.innerHTML = '<span class="logo"></span><span></span><span class="sp-chev">›</span>';
      b.children[1].textContent = displayTeamName(team.name);
      fillLogo(b.firstChild, team);
      b.addEventListener('click', () => spLink(team));
      list.appendChild(b);
    });
    const q = $('spLinkQ');
    q.addEventListener('input', () => { D.q = q.value; const pos = q.selectionStart; renderSetPage(); const n = $('spLinkQ'); n.focus(); n.setSelectionRange(pos, pos); });
    return;
  }
  box.innerHTML = html;
  if (page === 'logo') {
    if (D.preview) bindEditor(D);
    const input = $('setFcl');
    input.addEventListener('paste', () => setTimeout(() => { if (/fclogo\.top\//i.test(input.value)) spUseFclogo(); }, 0));
    input.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); spUseFclogo(); } });
  }
  if (page === 'team' || page === 'new') tfBind(T);
  if (page === 'name') $('spName').addEventListener('input', ev => { D.name = ev.target.value; });
  if (page === 'tag') $('spTag').addEventListener('input', ev => { D.tag = ev.target.value.replace(/^#+/, ''); });
  if (page === 'espn' && D.adding) setTimeout(() => $('spAlias') && $('spAlias').focus(), 30);
}

/* Pagina della squadra: nome, hashtag e nomi ESPN si scrivono lì e si salvano insieme con Salva in alto.
   Logo ed emoji hanno la loro pagina (si aprono toccandoli). La bozza sta in T.form: resta tornando dal logo. */
function tfForm(T) {
  if (!T.form) T.form = {name:T.isNew ? (T.custom || '') : setShownName(T), tag:T.tag || '', aliases:(T.aliases || []).slice(), adding:false};
  return T.form;
}
function tfChanged(T) {
  const F = tfForm(T);
  return F.name.trim() !== setShownName(T) || F.tag.trim() !== (T.tag || '') || JSON.stringify(F.aliases) !== JSON.stringify(T.aliases || []);
}
function tfBind(T) {
  const F = tfForm(T);
  const sync = () => { const b = $('setPage').querySelector('[data-sp="save"]'); if (b && !setBusy) b.disabled = !tfChanged(T); };
  $('tfName').addEventListener('input', ev => { F.name = ev.target.value; sync(); });
  $('tfTag').addEventListener('input', ev => { F.tag = ev.target.value.replace(/^#+/, ''); sync(); });
  if (F.adding) setTimeout(() => $('tfAlias') && $('tfAlias').focus(), 30);
}
function tfAct(act, btn) {
  const T = setTeam, F = tfForm(T);
  if (act === 'tf-add') F.adding = true;
  else if (act === 'tf-add-ok') {
    const v = String(($('tfAlias') || {}).value || '').trim();
    if (v && ![...(T.locked || []), ...F.aliases].some(a => norm(a) === norm(v))) F.aliases.push(v);
    F.adding = false;
  } else if (act === 'tf-rm') F.aliases.splice(Number(btn.dataset.i), 1);
  haptic('select');
  renderSetPage();
}
async function tfSave() {
  const T = setTeam, F = tfForm(T);
  const name = F.name.trim();
  spAfterSave(await spSave({name:!name || norm(name) === norm(T.nameOrig) ? '' : name, tag:F.tag.trim(), aliases:F.aliases}));
}

// Anteprima dello stemma posizionato (bozza della squadra nuova): stesso calcolo del servizio.
function frameLogo(p) {
  return `<i style="--m:url('${p.preview}');${frameStyle(p.frame, p.aspect)}"></i>`;
}

// Salva la squadra aperta cambiando solo `change` (logo, nome o nomi ESPN).
async function spSave(change) {
  const T = setTeam;
  const team = {base:T.base, key:T.key, name:T.custom, aliases:T.aliases, logo:'keep', ...change};
  setBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'team_save', team});
    applySavedTeam(body.key, body.team);
    setBusy = false;
    haptic('success');
    if (body.remote) setToast(change.reset ? 'Personalizzazioni cancellate.' : 'Salvato.');
    else setToast(`Salvato solo per questa sessione: ${body.warning || 'GitHub non raggiungibile'}.`, true);
    return body;
  } catch (ex) {
    setBusy = false; renderSetPage();
    if ($('setErr')) $('setErr').textContent = ex.message || String(ex);
    haptic('error');
    return null;
  }
}

// Dopo un salvataggio: la pagina Squadra mostra la riga aggiornata (o si torna all'elenco se tolta).
function spAfterSave(body) {
  const row = body && body.team;
  if (!row) { closeSetSheet(); renderSetList(); return; }
  const current = setTeam.current, emo = setTeam.emo;
  setTeam = teamState(row);
  setTeam.emo = emo;
  if (!row.logo_custom || !current) setTeam.current = row.logo || current;
  setStack = ['team'];
  setDraft = null;
  renderSetPage();
  renderSetList();
  const T = setTeam;
  setPost({action:'logo_current', name:row.name}).then(r => {
    if (setTeam !== T) return;
    if (r.current) T.current = r.current;
    if (r.fclogo) T.fclogo = r.fclogo;
    renderSetPage();
  }).catch(() => {});
}

async function spLink(team) {
  const T = setTeam;
  haptic('select');
  setTeam = teamState(team);
  setTeam.espn = T.espn;
  const body = await spSave({aliases:[...customAliases(team), T.espn]});
  if (body) { closeSetSheet(); renderSetList(); setToast(`${T.espn} → ${displayTeamName(team.name)}`); }
  else { setTeam = T; renderSetPage(); }
}

async function spLogoFrom(payload) {
  const D = setDraft;
  $('setErr').textContent = payload.fclogo ? 'Prendo il logo da fclogo.top…' : 'Carico il logo…';
  try {
    const prev = await setPost({action:'logo_preview', ...payload});
    if (setDraft !== D) return;
    Object.assign(D, {preview:prev.preview, aspect:prev.aspect || 1, frame:prev.frame || {x:0, y:0, s:0.88},
      logo:prev.photo_id ? `upload:${prev.photo_id}` : D.logo, repos:!!payload.key, moved:false});
    haptic('success');
    renderSetPage();
  } catch (ex) {
    if ($('setErr')) $('setErr').textContent = ex.message || String(ex);
    haptic('error');
  }
}
function spUseFclogo() {
  const link = String(($('setFcl') || {}).value || '').trim();
  if (link) spLogoFrom({fclogo:link});
}
async function spUpload(file) {
  if (!file || !setDraft) return;
  try {
    if (file.size > 8 * 1024 * 1024) throw new Error('Logo troppo grande (max 8 MB).');
    $('setErr').textContent = 'Carico il logo…';
    const up = await netFetch(`${directBase}/upload`, {method:'POST', headers:{'Content-Type':file.type || 'image/png','X-ImageGEN-Session':session}, body:file}, 30000);
    const upBody = await up.json().catch(() => ({}));
    if (!up.ok || !upBody.ok) throw new Error(upBody.error || 'Caricamento non riuscito.');
    await spLogoFrom({photo_id:upBody.photo_id});
  } catch (ex) {
    if ($('setErr')) $('setErr').textContent = ex.message || String(ex);
    haptic('error');
  }
}

async function spOnSave() {
  const page = setStack[setStack.length - 1], T = setTeam, D = setDraft;
  if (page === 'nm') { nmSave(false); return; }
  if (page === 'team') { tfSave(); return; }
  if (page === 'emoji') { emoOnSave(); return; }
  if (page === 'msg-edit') { msgSave(); return; }
  if (page === 'tv-edit' || page === 'ign-edit') { xtraSave(); return; }
  if (page === 'src-edit') { srcSave(); return; }
  if (page === 'logo') {
    if (T.isNew) {      // bozza: il logo si salva con "Crea squadra"
      if (D.preview) T.pending = {logo:D.logo, preview:D.preview, aspect:D.aspect, frame:{...D.frame}};
      spPop(); return;
    }
    const change = D.logo === null ? {logo:null} : {logo:D.logo, ...(D.frame && (D.repos || String(D.logo).startsWith('upload:')) ? {logo_frame:D.frame} : {})};
    spAfterSave(await spSave(change));
  } else if (page === 'name') {
    const name = String(D.name || '').trim();
    if (T.isNew) { T.custom = name || T.espn; spPop(); return; }
    spAfterSave(await spSave({name:norm(name) === norm(T.nameOrig) ? '' : name}));
  } else if (page === 'tag') {
    if (T.isNew) { T.tag = D.tag; spPop(); return; }
    spAfterSave(await spSave({tag:D.tag}));
  } else if (page === 'espn') {
    if (T.isNew) { T.aliases = D.aliases.slice(); spPop(); return; }
    spAfterSave(await spSave({aliases:D.aliases}));
  }
}

function initSettings() {
  $('setBtn').addEventListener('click', openSettings);
  $('setBack').addEventListener('click', () => { if (setView === 'teams') showSetView('menu'); else closeSettings(); });
  $('setQ').addEventListener('input', renderSetList);
  $('setFile').addEventListener('change', () => { const f = $('setFile').files[0]; $('setFile').value = ''; spUpload(f); });
  $('setPage').addEventListener('click', async ev => {
    const go = ev.target.closest('[data-go]');
    if (go) { spPush(go.dataset.go); return; }
    const btn = ev.target.closest('[data-sp]');
    if (!btn || btn.disabled) return;
    const act = btn.dataset.sp, T = setTeam, D = setDraft;
    if (act !== 'reset' && T && T.confirmReset) T.confirmReset = false;
    if (act === 'back') spPop();
    else if (act === 'save') spOnSave();
    else if (act === 'phone') $('setFile').click();
    else if (act === 'fcl-open') { const url = 'https://fclogo.top/'; if (tg && tg.openLink) tg.openLink(url); else window.open(url, '_blank', 'noopener'); }
    else if (act === 'fcl-use') spUseFclogo();
    else if (act === 'orig') { D.preview = ''; D.repos = false; D.logo = T.hasCustom ? null : 'keep'; renderSetPage(); }
    else if (act === 'center') { D.frame = {x:0, y:0, s:0.88}; D.moved = true; renderSetPage(); }
    else if (act === 'move') spLogoFrom({key:T.key});
    else if (act === 'name-orig') { D.name = T.nameOrig; renderSetPage(); }
    else if (act === 'add') { D.adding = true; renderSetPage(); }
    else if (act === 'add-ok') {
      const v = String(($('spAlias') || {}).value || '').trim();
      if (v && ![...(T.locked || []), ...D.aliases].some(a => norm(a) === norm(v))) D.aliases.push(v);
      D.adding = false; renderSetPage();
    }
    else if (act === 'rm') { D.aliases.splice(Number(btn.dataset.i), 1); renderSetPage(); }
    else if (act === 'to-new') {
      setTeam = {isNew:true, espn:T.espn, custom:'', aliases:[T.espn], locked:[], pending:null, tag:'', tagOrig:baseTagOf({name:T.espn})};
      setStack = ['fix', 'new']; renderSetPage();
    }
    else if (act === 'create') {
      const p = T.pending, F = tfForm(T);
      const body = await spSave({base:null, key:'', name:F.name.trim() || T.espn, aliases:F.aliases, tag:F.tag || '', logo:p.logo, logo_frame:p.frame});
      if (body) spAfterSave(body);
    }
    else if (act === 'msg-open') msgOpen(btn.dataset.k);
    else if (act === 'x-open') xtraOpen(Number(btn.dataset.i));
    else if (act === 'x-rm') xtraRemove(btn);
    else if (act === 'x-del') { if (!D.confirm) { D.confirm = true; renderSetPage(); } else xtraSave(true); }
    else if (act === 'hub-go') hubGo(setStack[setStack.length - 1], Number(btn.dataset.n));
    else if (act.startsWith('tf-')) tfAct(act, btn);
    else if (act.startsWith('src-')) srcAct(act, btn);
    else if (act.startsWith('che-')) cheAct(act, btn);
    else if (act.startsWith('log-')) logAct(act, btn);
    else if (act === 'msg-ins') msgInsert(btn.dataset.f);
    else if (act === 'msg-base') { const S = msgSide(D); D[S.key] = S.base; renderSetPage(); }
    else if (act === 'msg-tab') { D.tab = btn.dataset.t; haptic('select'); renderSetPage(); }
    else if (act === 'nm-logo') { openFixSheet(T.nm.espn); }
    else if (act === 'nm-reset') {
      if (!T.confirmReset) { T.confirmReset = true; renderSetPage(); return; }
      nmSave(true);
    }
    else if (act === 'reset') {
      if (!T.confirmReset) { T.confirmReset = true; renderSetPage(); return; }
      spAfterSave(await spSave({reset:true}));
    }
  });
  $('setPage').addEventListener('keydown', ev => {
    if (ev.key === 'Enter' && ev.target.id === 'spAlias') { ev.preventDefault(); $('setPage').querySelector('[data-sp="add-ok"]').click(); }
    if (ev.key === 'Enter' && ev.target.id === 'tfAlias') { ev.preventDefault(); $('setPage').querySelector('[data-sp="tf-add-ok"]').click(); }
  });
}


/* ---------- Impostazioni › Squadre senza logo: nome mostrato e hashtag ----------
   Elenco di LiveScore (data/teams.json) con le modifiche salvate dal servizio in
   team_overrides/names.json (repo degli asset). Le squadre con logo tengono nome e hashtag
   nelle loro correzioni (overrides.json). Valgono per le grafiche e per i messaggi LiveScore. */

// Hashtag originale di una squadra con logo: quello di LiveScore per uno dei suoi nomi ESPN.
function baseTagOf(team) {
  const names = [team.name, ...(team.aliases_fclogo || team.aliases || [])].filter(Boolean).map(norm);
  const row = (teamNames || []).find(r => names.includes(norm(r.espn)));
  return row ? row.base_tag : String(displayTeamName(team.name) || team.name || '').replace(/\s+/g, '');
}
let teamNames = null, teamNamesJob = null;

function loadTeamNames(force = false) {
  if (!directBase || !session) return null;
  if ((teamNames && !force) || teamNamesJob) return teamNamesJob;
  teamNamesJob = setPost({action:'names_list'})
    .then(body => { teamNames = body.teams || []; })
    .catch(err => setToast(err.message || 'Nomi non caricati.', true))
    .finally(() => { teamNamesJob = null; if ($('setOv').classList.contains('open') && !setStack.length) renderSetList(); });
  return teamNamesJob;
}

function nmRow(row) {
  const r = setRow(null, row.name, `${row.espn} · #${row.tag}`);
  r.classList.add('nm');
  r.addEventListener('click', () => openNameSheet(row));
  return r;
}

function openNameSheet(row, espn = '') {
  haptic('select');
  setTeam = {nm:row, isNew:!row};
  // Campo vuoto = originale.
  setDraft = {espn:row ? row.espn : espn,
    name:row && row.custom && row.name !== row.base_name ? row.name : '',
    tag:row && row.custom && row.tag !== row.base_tag ? row.tag : ''};
  setStack = ['nm'];
  renderSetPage();
}

function nmPage() {
  const T = setTeam, D = setDraft, R = T.nm;
  const baseName = R ? R.base_name : (D.espn || 'Nome mostrato'), baseTag = R ? R.base_tag : 'Hashtag';
  return spNav(T.isNew ? 'Nuovo nome' : '', {save:true, cancel:true}) + `<div class="sp-body">
    ${T.isNew ? '' : `<div class="sp-hero"><h2>${setEsc(R.name)}</h2><p>#${setEsc(R.tag)}</p></div>`}
    <div class="sp-lbl">Nome ESPN</div>
    <div class="sp-list">${T.isNew
      ? `<input id="nmEspn" class="sp-field" type="text" maxlength="60" autocomplete="off" spellcheck="false" value="${setEsc(D.espn)}" placeholder="Come lo scrive ESPN">`
      : `<div class="sp-item"><span>${setEsc(R.espn)}</span><span class="sp-v">${spIco('lock', 16)}</span></div>`}</div>
    <div class="sp-lbl">Nome mostrato</div>
    <div class="sp-list"><input id="nmName" class="sp-field" type="text" maxlength="40" autocomplete="off" autocapitalize="words" spellcheck="false" value="${setEsc(D.name)}" placeholder="${setEsc(baseName)}"></div>
    <div class="sp-lbl">Hashtag</div>
    <div class="sp-list"><label class="sp-item"><span>#</span><input id="nmTag" class="sp-field sp-inline" type="text" maxlength="30" autocomplete="off" autocapitalize="off" spellcheck="false" value="${setEsc(D.tag)}" placeholder="${setEsc(baseTag)}"></label></div>
    ${R ? `<p class="sp-note">Originale: <b>${setEsc(R.base_name)}</b> · #${setEsc(R.base_tag)}. Campo vuoto = originale.</p>` : ''}
    ${R && !NO_LOGO_TEAMS.has(String(T.nm.espn || '').toLowerCase()) ? `<div class="sp-list"><button type="button" class="sp-item sp-act" data-sp="nm-logo">Aggiungi logo</button></div>` : ''}
    ${R && R.custom ? `<button type="button" class="sp-danger" data-sp="nm-reset">${T.confirmReset ? 'Tocca di nuovo per confermare' : R.added ? 'Elimina questo nome' : 'Ripristina originale'}</button>` : ''}
    <p class="sp-note sp-bottom">Vale per le grafiche e per i messaggi di LiveScore (dalla partita successiva se una è in corso).</p>
    <div id="setErr" class="sp-err"></div></div>`;
}

// Squadre senza stemma nelle grafiche: Juventus (le grafiche sono sue) e Italia (al posto dello stemma il nome).
const NO_LOGO_TEAMS = new Set(['juventus','italy']);

async function nmSave(reset) {
  const T = setTeam, D = setDraft;
  const team = reset ? {espn:T.nm.espn, reset:true}
    : {espn:T.isNew ? D.espn : T.nm.espn, name:D.name, tag:String(D.tag || '').replace(/^#+/, '')};
  if (!String(team.espn || '').trim()) { $('setErr').textContent = 'Scrivi il nome ESPN.'; return; }
  setBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'name_save', team});
    setBusy = false;
    await loadTeamNames(true);
    closeSetSheet(); renderSetList();
    if (body.remote) setToast(reset ? 'Ripristinato' : 'Salvato'); else setToast(`Salvato solo per questa sessione (${body.warning})`, true);
  } catch (err) {
    setBusy = false; renderSetPage();
    $('setErr').textContent = err.message || 'Salvataggio non riuscito.';
  }
}


/* ---------- Impostazioni › Messaggi: modelli dei testi sotto le grafiche ----------
   Il servizio li tiene in imagegen/captions.json (repo degli asset). **grassetto**, __corsivo__,
   {segnaposto}; le emoji del canale diventano animate da sole e la firma si aggiunge sempre. */
let msgList = null;
const MSG_SAMPLE = {hashtag:'#JuveNapoli', avversario:'Napoli', giocatore:'Kenan Yildiz', mesi:'nel mese di ottobre 2026', anno:'2030', bandiera:'🇹🇷'};
// Scheda 𝕏: stessi segnaposto, ma come li scrive il testo per X (cognome e avversario con l'hashtag).
const MSG_SAMPLE_X = {...MSG_SAMPLE, avversario:'#Napoli', giocatore:'Kenan #Yildiz'};
const MSG_FIELD = {hashtag:'Hashtag', avversario:'Avversario', giocatore:'Giocatore', mesi:'Mesi', anno:'Anno', bandiera:'Bandiera'};

// Il modello ha due testi: Telegram / IG (D.text) e X (D.xtext). msgSide = quello della scheda aperta.
function msgSide(D) {
  const M = D.m, x = D.tab === 'x' && !!M.x;
  return x ? {x, key:'xtext', text:D.xtext, orig:M.x.text, base:M.x.default, fields:M.x.fields}
           : {x, key:'text', text:D.text, orig:M.text, base:M.default, fields:M.fields};
}
const msgChanged = D => D.text.trim() !== D.m.text || (!!D.m.x && D.xtext.trim() !== D.m.x.text);

async function openMessages() {
  haptic('select');
  setTeam = null; setDraft = null; setStack = ['msg'];
  renderSetPage();
  try { msgList = (await setPost({action:'captions_list'})).captions || []; }
  catch (err) { setToast(err.message || 'Messaggi non caricati.', true); }
  if (setStack[setStack.length - 1] === 'msg') renderSetPage();
}

function msgOpen(kind) {
  const m = (msgList || []).find(x => x.kind === kind);
  if (!m) return;
  haptic('select');
  setDraft = {m, tab:'tg', text:m.text, xtext:m.x ? m.x.text : ''};
  setStack.push('msg-edit');
  renderSetPage();
}

// Anteprima come su Telegram (emoji normali al posto di quelle animate, valori d'esempio).
// Su X: niente grassetto né firma.
function msgPreview(text, x) {
  if (!text.trim()) return '<span class="msg-none">Nessun testo: la grafica parte da sola.</span>';
  const sample = x ? MSG_SAMPLE_X : MSG_SAMPLE;
  const h = setEsc(text).replace(/\*\*([\s\S]+?)\*\*/g, x ? '$1' : '<b>$1</b>').replace(/__([\s\S]+?)__/g, x ? '$1' : '<i>$1</i>')
    .replace(/\{(\w+)\}/g, (all, k) => sample[k.toLowerCase()] ? setEsc(sample[k.toLowerCase()]) : all);
  return x ? h : `${h}\n\n👉 @Juventus_Reborn`;
}

function msgRender(page) {
  const box = $('setPage'), D = setDraft;
  if (page === 'msg') {
    const rows = (msgList || []).map(m => `<button type="button" class="sp-item" data-sp="msg-open" data-k="${setEsc(m.kind)}">
      <span>${setEsc(m.name)}</span><span class="sp-v">${m.custom || (m.x && m.x.custom) ? 'Modificato' : m.default ? '' : 'Senza testo'}</span><span class="sp-chev">›</span></button>`).join('');
    box.innerHTML = spNav('Messaggi') + `<div class="sp-body">
      ${msgList ? `<div class="sp-list">${rows}</div>` : '<p class="sp-note">Carico…</p>'}</div>`;
    return;
  }
  const M = D.m, S = msgSide(D);
  const tabs = M.x ? `<div class="ig-labels msg-tabs">${[['tg', 'Telegram / IG'], ['x', '𝕏']].map(([t, label]) =>
    `<button type="button" class="ig-seg${(D.tab === 'x') === (t === 'x') ? ' selected' : ''}" data-sp="msg-tab" data-t="${t}">${label}</button>`).join('')}</div>` : '';
  box.innerHTML = spNav(M.name, {save:true, cancel:true, saveOff:!msgChanged(D)}) + `<div class="sp-body">
    ${tabs}
    <div id="msgPrev" class="msg-prev">${msgPreview(S.text, S.x)}</div>
    <div class="sp-lbl">${S.x ? 'Testo per X' : 'Testo per Telegram / IG'}</div>
    <div class="sp-list"><textarea id="msgText" class="sp-field msg-ta" maxlength="900" rows="3" spellcheck="false" placeholder="${S.base ? '' : 'Scrivi qui il testo'}">${setEsc(S.text)}</textarea></div>
    ${S.fields.length ? `<div class="msg-chips">${S.fields.map(f => `<button type="button" data-sp="msg-ins" data-f="${f}">+ ${setEsc(MSG_FIELD[f] || f)}</button>`).join('')}</div>` : ''}
    <p class="msg-tip">${S.x ? 'Su X niente grassetto e niente firma: usa gli hashtag (#Juventus)' : '**grassetto** &nbsp; __corsivo__'}</p>
    ${S.text !== S.base ? `<button type="button" class="msg-base" data-sp="msg-base">${S.base ? 'Torna al testo di base' : 'Togli il testo'}</button>` : ''}
    <div id="setErr" class="sp-err"></div></div>`;
  const ta = $('msgText');
  fitTextarea(ta);
  ta.addEventListener('input', () => {
    D[S.key] = ta.value;
    fitTextarea(ta);
    $('msgPrev').innerHTML = msgPreview(ta.value, S.x);
    const save = box.querySelector('[data-sp="save"]');
    if (save && !setBusy) save.disabled = !msgChanged(D);
  });
}

function msgInsert(field) {
  const ta = $('msgText'), D = setDraft;
  if (!ta) return;
  const a = ta.selectionStart ?? ta.value.length, b = ta.selectionEnd ?? a, add = `{${field}}`;
  ta.value = ta.value.slice(0, a) + add + ta.value.slice(b);
  ta.focus();
  ta.setSelectionRange(a + add.length, a + add.length);
  ta.dispatchEvent(new Event('input'));
}

async function msgSave() {
  const D = setDraft;
  if (!D.text.trim() && D.m.default) { D.tab = 'tg'; renderSetPage(); $('setErr').textContent = 'Scrivi il testo per Telegram / IG (o torna a quello di base).'; return; }
  if (D.m.x && !D.xtext.trim()) { D.tab = 'x'; renderSetPage(); $('setErr').textContent = 'Scrivi il testo per X (o torna a quello di base).'; return; }
  setBusy = true; renderSetPage();
  try {
    const body = await setPost({action:'caption_save', kind:D.m.kind, text:D.text, ...(D.m.x ? {x_text:D.xtext} : {})});
    msgList = body.captions || msgList;
    setBusy = false;
    spPop();
    setToast('Salvato');
  } catch (err) {
    setBusy = false; renderSetPage();
    $('setErr').textContent = err.message || 'Salvataggio non riuscito.';
  }
}



/* ---------- Impostazioni › Matchday, Frasi pronte, Colori, Nomi Instagram ----------
   Matchday: canale TV di ogni competizione (riga 📺 del testo). Le altre tre sono cose già salvate
   dalle loro schermate (Storia IG, Post, Citazione IG): qui si vedono tutte e si tolgono o correggono. */
let tvList = null, ignList = null;
const XTRA_PAGES = new Set(['tv', 'tv-edit', 'phr', 'col', 'ign', 'ign-edit']);
const xtraEmpty = text => `<p class="sp-note">${text}</p>`;

async function openXtra(page) {
  haptic('select');
  setTeam = null; setDraft = null; setStack = [page];
  renderSetPage();
  try {
    if (page === 'tv') tvList = (await setPost({action:'tv_list'})).channels || [];
    if (page === 'ign') ignList = (await setPost({action:'ig_names_list'})).names || [];
    if (page === 'phr') await phrasesCall('list');
    if (page === 'col') await colorsCall('list');
  } catch (err) { setToast(err.message || 'Non caricato.', true); }
  if (setStack[setStack.length - 1] === page) renderSetPage();
}

function xtraRender(page) {
  const box = $('setPage'), D = setDraft;
  const item = (i, title, value) => `<button type="button" class="sp-item" data-sp="x-open" data-i="${i}">
    <span>${setEsc(title)}</span><span class="sp-v">${setEsc(value)}</span><span class="sp-chev">›</span></button>`;
  const rm = (i, label) => `<button type="button" class="sp-rm" data-sp="x-rm" data-i="${i}" aria-label="Togli ${setEsc(label)}">−</button>`;
  let html = '';
  if (page === 'tv') {
    html = spNav('Matchday') + `<div class="sp-body">
      <p class="sp-note">Canale TV scritto nel testo del Matchday (riga 📺), per competizione.</p>
      ${tvList ? `<div class="sp-list">${tvList.map((c, i) => item(i, c.name, c.tv)).join('')}</div>` : xtraEmpty('Carico…')}</div>`;
  } else if (page === 'tv-edit') {
    const C = D.row;
    html = spNav(C.name, {save:true, cancel:true, saveOff:(D.value.trim() || C.default) === C.tv}) + `<div class="sp-body">
      <div class="sp-lbl">Canale TV</div>
      <div class="sp-list"><input id="xField" class="sp-field" type="text" maxlength="30" autocomplete="off" spellcheck="false" value="${setEsc(D.value)}" placeholder="${setEsc(C.default)}"></div>
      <p class="sp-note">Di base: <b>${setEsc(C.default)}</b>. Campo vuoto = di base.</p>
      <div id="setErr" class="sp-err"></div></div>`;
  } else if (page === 'phr') {
    html = spNav('Frasi pronte') + `<div class="sp-body">
      <p class="sp-note">Le frasi salvate nella Storia IG. Le aggiungi da lì con “Salva il testo attuale”.</p>
      ${igPhrases.length ? `<div class="sp-list">${igPhrases.map((p, i) => `<div class="sp-item x-phr">
        <span class="x-dot" style="background:${igHex(p.color)}"></span><span class="x-txt">${setEsc(p.text)}</span>${rm(i, 'frase')}</div>`).join('')}</div>`
        : xtraEmpty('Nessuna frase salvata.')}</div>`;
  } else if (page === 'col') {
    const rows = (list, target) => list.map((c, i) => {
      const css = target === 'title' ? c : jrcCss(c);
      const name = target === 'title' ? c : c.type === 'solid' ? c.hex : 'Sfumatura';
      return `<div class="sp-item"><span class="x-sw" style="background:${css}"></span><span>${setEsc(String(name).toUpperCase())}</span>
        <button type="button" class="sp-rm" data-sp="x-rm" data-t="${target}" data-i="${i}" aria-label="Togli colore">−</button></div>`;
    }).join('');
    html = spNav('Colori') + `<div class="sp-body">
      <p class="sp-note">I colori aggiunti con il + nel Post. Quelli pronti restano sempre.</p>
      <div class="sp-lbl">Titolo del Post</div>
      ${savedColors.title.length ? `<div class="sp-list">${rows(savedColors.title, 'title')}</div>` : xtraEmpty('Nessun colore aggiunto.')}
      <div class="sp-lbl">Logo JR</div>
      ${savedColors.jr.length ? `<div class="sp-list">${rows(savedColors.jr, 'jr')}</div>` : xtraEmpty('Nessun colore aggiunto.')}</div>`;
  } else if (page === 'ign') {
    html = spNav('Nomi Instagram') + `<div class="sp-body">
      <p class="sp-note">Nella Citazione IG il nome scritto per un account si ricorda: la volta dopo arriva già.</p>
      ${!ignList ? xtraEmpty('Carico…') : ignList.length ? `<div class="sp-list">${ignList.map((n, i) => item(i, '@' + n.handle, n.name)).join('')}</div>`
        : xtraEmpty('Nessun nome salvato.')}</div>`;
  } else if (page === 'ign-edit') {
    const N = D.row;
    html = spNav('@' + N.handle, {save:true, cancel:true, saveOff:!D.value.trim() || D.value.trim() === N.name}) + `<div class="sp-body">
      <div class="sp-lbl">Nome mostrato</div>
      <div class="sp-list"><input id="xField" class="sp-field" type="text" maxlength="60" autocomplete="off" autocapitalize="words" spellcheck="false" value="${setEsc(D.value)}"></div>
      <button type="button" class="sp-danger" data-sp="x-del">${D.confirm ? 'Tocca di nuovo per confermare' : 'Togli questo nome'}</button>
      <div id="setErr" class="sp-err"></div></div>`;
  }
  box.innerHTML = html;
  const field = $('xField');
  if (field) field.addEventListener('input', () => {
    D.value = field.value;
    const save = box.querySelector('[data-sp="save"]'), C = D.row, v = D.value.trim();
    if (save && !setBusy) save.disabled = page === 'tv-edit' ? (v || C.default) === C.tv : (!v || v === C.name);
  });
}

function xtraOpen(i) {
  const page = setStack[setStack.length - 1];
  const row = page === 'tv' ? tvList[i] : ignList[i];
  if (!row) return;
  haptic('select');
  setDraft = {row, value:page === 'tv' ? (row.custom ? row.tv : '') : row.name};
  setStack.push(page + '-edit');
  renderSetPage();
}

function xtraRemove(btn) {
  const page = setStack[setStack.length - 1], i = Number(btn.dataset.i);
  if (page === 'phr') {
    const p = igPhrases[i];
    if (p) askConfirm('Togliere questa frase pronta?', () =>
      phrasesCall('delete', p.text).then(() => { renderSetPage(); setToast('Frase tolta'); }).catch(err => setToast(err.message, true)));
  } else if (page === 'col') {
    const t = btn.dataset.t, c = (savedColors[t] || [])[i];
    if (c) askConfirm('Togliere questo colore?', () =>
      colorsCall('delete', t, c).then(() => { renderSetPage(); setToast('Colore tolto'); }).catch(err => setToast(err.message, true)));
  }
}

async function xtraSave(remove = false) {
  const page = setStack[setStack.length - 1], D = setDraft;
  setBusy = true; renderSetPage();
  try {
    if (page === 'tv-edit') tvList = (await setPost({action:'tv_save', competition:D.row.competition, tv:D.value})).channels || tvList;
    else ignList = (await setPost({action:'ig_name_save', handle:D.row.handle, name:remove ? '' : D.value})).names || ignList;
    setBusy = false;
    spPop();
    setToast(remove ? 'Tolto' : 'Salvato');
  } catch (err) {
    setBusy = false; renderSetPage();
    $('setErr').textContent = err.message || 'Salvataggio non riuscito.';
  }
}


/* ---------- Impostazioni › Fonti delle News ----------
   Le fonti della riga 📲 delle News: nome completo (Di Marzio -> Gianluca Di Marzio), username X
   (📲 @DiMarzio nel post X), tipo 📲 giornalista / 📰 giornale ed emoji (JR Pack o RestrictedEmoji:
   faccia o logo nel post Telegram). L'emoji di una fonte di base cambia anche nelle Probabili formazioni.
   Sono le stesse che escono come suggerimenti mentre si scrive la notizia (15-dichiarazioni.js). */
let srcList = null, srcQ = '', srcOnlyMissing = false;

async function openSourcesAt(i) {
  await openSources();
  if (srcList && srcList[i]) srcAct('src-open', {dataset:{i:String(i)}});
}

async function openSources() {
  haptic('select');
  setTeam = null; setDraft = null; setStack = ['src']; srcQ = ''; srcOnlyMissing = false;
  renderSetPage();
  try {
    const body = await setPost({action:'news_sources'});
    srcList = body.sources || [];
    if (body.packs && body.packs.length) chPacks = body.packs;     // schede della scelta emoji
  } catch (err) { setToast(err.message || 'Non caricato.', true); }
  if (setStack[setStack.length - 1] === 'src') renderSetPage();
}

const srcFace = (thumb, kind, size, id) => chFace(id, thumb, kind || '📲', size);
const srcOk = D => D.name.trim().length >= 2 && /^@?\w{1,15}$/.test(D.x.trim());

function srcChanged(D) {
  const R = D.row || {};
  return D.name.trim() !== (R.name || '') || D.x.replace(/^@/, '').trim() !== (R.x || '').replace(/^@/, '')
    || D.kind !== (R.kind || '📲') || D.index !== (R.index ?? null) || D.pack !== (R.pack || null) || D.reset || D.none
    || D.flag.trim() !== (R.flag || '');
}

function srcRows() {
  const q = srcQ.trim().toLowerCase();
  const rows = (srcList || []).map((r, i) => ({r, i}))
    .filter(({r}) => (!srcOnlyMissing || !r.thumb) && (!q || (r.name + ' ' + r.x).toLowerCase().includes(q)));
  if (!rows.length) return xtraEmpty(srcOnlyMissing ? 'Tutte le fonti hanno la loro emoji.' : 'Nessuna fonte.');
  return [['📲', 'Giornalisti e profili 📲'], ['📰', 'Giornali, TV e siti 📰']].map(([k, head]) => {
    const part = rows.filter(({r}) => (r.kind || '📲') === k);
    if (!part.length) return '';
    return `<div class="sp-lbl">${head} <span class="che-n">${part.length}</span></div><div class="sp-list nsrc-list">${part.map(({r, i}) =>
      `<button type="button" class="sp-item nsrc-row" data-sp="src-open" data-i="${i}">${srcFace(r.thumb, r.kind, 30, r.id)}
        <span class="sp-two">${setEsc(r.name)}<small>${setEsc(r.x + (r.flag ? ' · ' + r.flag : ''))}</small></span>
        ${!r.thumb ? '<span class="che-mod che-miss">senza emoji</span>' : r.custom && !r.base ? '<span class="che-mod">aggiunta</span>' : ''}<span class="sp-chev">›</span></button>`).join('')}</div>`;
  }).join('');
}

function srcRender(page) {
  const box = $('setPage'), D = setDraft;
  if (page === 'src') {
    const missing = (srcList || []).filter(r => !r.thumb).length;
    box.innerHTML = spNav('Fonti delle News', {plus:'src-new'}) + `<div class="sp-body">
      <p class="sp-note">Nella notizia scrivi 📲 e le prime lettere: la fonte esce sotto il testo (basta il cognome). Con + ne aggiungi una.</p>
      <label class="sp-search">${spIco('search', 20)}<input id="srcQ" type="text" placeholder="Cerca: Romano, Sky…" autocomplete="off" spellcheck="false" value="${setEsc(srcQ)}"></label>
      <div class="ig-labels">${[[false, `Tutte${srcList ? ` (${srcList.length})` : ''}`], [true, `Senza emoji${missing ? ` (${missing})` : ''}`]].map(([v, l]) =>
        `<button type="button" class="ig-seg${srcOnlyMissing === v ? ' selected' : ''}" data-sp="src-f" data-v="${v ? 1 : 0}">${l}</button>`).join('')}</div>
      <div id="srcRows">${srcList ? srcRows() : xtraEmpty('Carico…')}</div></div>`;
    $('srcQ').addEventListener('input', () => { srcQ = $('srcQ').value; $('srcRows').innerHTML = srcRows(); chAnimate($('srcRows')); });
    chAnimate(box);
    return;
  }
  if (page === 'src-emoji') {
    const R = D.row || {};
    box.innerHTML = spNav('Emoji della fonte') + `<div class="sp-body">
      <p class="sp-note">Faccia del giornalista o logo del giornale: esce prima del nome nel post Telegram.</p>
      <div id="srcGrid"></div>
      ${R.moved && !D.reset ? '<button type="button" class="sp-danger" data-sp="src-noemo">Torna a quella di base</button>'
        : !R.base_id && D.index != null ? '<button type="button" class="sp-danger" data-sp="src-noemo">Nessuna emoji</button>' : ''}</div>`;
    if (D.pack) chTab = D.pack;
    chPicker('srcGrid', 'src-cell', D);
    return;
  }
  const R = D.row, isNew = !R;
  const face = D.style ? `<span class="emo-th nsrc-face" style="width:30px;height:30px;${D.style}"></span>` : srcFace(D.thumb, D.kind, 30, D.id);
  box.innerHTML = spNav(isNew ? 'Nuova fonte' : R.name, {save:true, cancel:true, saveOff:!srcOk(D) || (!isNew && !srcChanged(D))}) + `<div class="sp-body">
    <div class="sp-list"><button type="button" class="sp-item" data-sp="src-emo"><span class="sp-two">Emoji<small>${D.reset ? 'Torna quella di base' : D.index != null || D.thumb ? 'Tocca per cambiarla' : 'Nessuna: tocca per sceglierla'}</small></span>
      <span class="sp-v">${D.index != null || D.thumb ? face : ''}</span><span class="sp-chev">›</span></button></div>
    <div class="sp-lbl">Nome completo</div>
    <div class="sp-list"><input id="srcName" class="sp-field" type="text" maxlength="60" autocomplete="off" autocapitalize="words" spellcheck="false" placeholder="Gianluca Di Marzio" value="${setEsc(D.name)}"></div>
    <div class="sp-lbl">Username X</div>
    <div class="sp-list"><input id="srcX" class="sp-field" type="text" maxlength="16" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="@DiMarzio" value="${setEsc(D.x)}"></div>
    <div class="sp-lbl">Tipo</div>
    <div class="ig-labels">${[['📲', '📲 Giornalista'], ['📰', '📰 Giornale']].map(([k, l]) =>
      `<button type="button" class="ig-seg${D.kind === k ? ' selected' : ''}" data-sp="src-kind" data-k="${k}">${l}</button>`).join('')}</div>
    <div class="sp-lbl">Bandiera (solo fonti estere)</div>
    <div class="sp-list"><input id="srcFlag" class="sp-field" type="text" maxlength="16" autocomplete="off" spellcheck="false" placeholder="🇬🇧 — vuoto se italiana" value="${setEsc(D.flag)}"></div>
    <p class="sp-note">Su Telegram: emoji e nome in corsivo. Su X: 📲 e l'username.</p>
    ${R && R.custom ? `<button type="button" class="sp-danger" data-sp="src-del">${D.confirm ? 'Tocca di nuovo per confermare' : R.base ? 'Torna come prima' : 'Elimina questa fonte'}</button>` : ''}
    <div id="setErr" class="sp-err"></div></div>`;
  ['srcName', 'srcX', 'srcFlag'].forEach(id => $(id).addEventListener('input', () => {
    D[{srcName:'name', srcX:'x', srcFlag:'flag'}[id]] = $(id).value;
    const save = box.querySelector('[data-sp="save"]');
    if (save && !setBusy) save.disabled = !srcOk(D) || (!isNew && !srcChanged(D));
  }));
  chAnimate(box);
}

function srcAct(act, btn) {
  const D = setDraft;
  if (act === 'src-f') { srcOnlyMissing = btn.dataset.v === '1'; haptic('select'); }
  else if (act === 'src-new' || act === 'src-open') {
    const R = act === 'src-open' ? srcList[Number(btn.dataset.i)] : null;
    haptic('select');
    setDraft = R ? {row:R, name:R.name, x:R.x, kind:R.kind, id:R.id, pack:R.pack || null, index:R.index ?? null, thumb:R.thumb, flag:R.flag || ''}
      : {row:null, name:'', x:'', kind:'📲', id:'', pack:null, index:null, thumb:'', flag:''};
    setStack.push('src-edit');
  } else if (act === 'src-kind') { D.kind = btn.dataset.k; haptic('select'); }
  else if (act === 'src-emo') { haptic('select'); setStack.push('src-emoji'); }
  else if (act === 'src-cell-tab') { haptic('select'); chTab = btn.dataset.pack; chPicker('srcGrid', 'src-cell', D); return; }
  else if (act === 'src-cell' || act === 'src-noemo') {
    const c = act === 'src-cell' ? chCell(btn) : null;
    if (act === 'src-cell' && !c) return;
    const back = act === 'src-noemo' && D.row && D.row.moved;      // fonte di base: torna la sua emoji
    Object.assign(D, {pack:c ? c.pack : null, index:c ? c.index : null, style:c ? c.style : '', id:c ? '' : D.id,
      thumb:back ? D.row.thumb : '', reset:!!back, none:act === 'src-noemo' && !back});
    if (back) D.style = '';
    haptic('select'); setStack.pop();
  } else if (act === 'src-del') {
    if (!D.confirm) D.confirm = true; else { srcSave(true); return; }
  }
  renderSetPage();
}

async function srcSave(remove = false) {
  const D = setDraft;
  setBusy = true; renderSetPage();
  try {
    const source = remove ? {name:D.row.name, delete:true}
      : {name:D.name.trim(), x:D.x.trim(), kind:D.kind, pack:D.pack, index:D.index, reset_emoji:!!D.reset, no_emoji:!!D.none,
         flag:D.flag.trim(), old_name:D.row ? D.row.name : ''};
    srcList = (await setPost({action:'news_source_save', source})).sources || srcList;
    if (typeof dichSrc !== 'undefined') dichSrc.list = srcList;
    setBusy = false;
    haptic('success');
    spPop();
    setToast(remove ? 'Tolta' : 'Salvata');
  } catch (err) {
    setBusy = false; renderSetPage();
    $('setErr').textContent = err.message || 'Salvataggio non riuscito.';
    haptic('error');
  }
}
