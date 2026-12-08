/* Mini App ImageGen JR. File caricati in ordine da index.html: l'ordine conta. */
/* ---------- DICHIARAZIONI (solo testo) ----------
   Testo già scritto (conferenza, intervista), anche in due blocchi COMPLETO / 280 -> il servizio
   (app/dichiarazioni.py) fa la versione Telegram dal completo (emoji del canale, nomi e temi in
   grassetto, parlato in corsivo, firma) e quella per X dal 280 (hashtag, @SkySport); con un blocco
   solo, lo stesso testo per tutti e due. Si vedono le due versioni; in basso "Invia" manda nel bot
   quella Telegram e "Post" apre X con la sua (09-rete.js). Stato in `dich`.
   Grafica Parlato (solo Dichiarazioni): con una foto, "Prepara i testi" fa anche la grafica (graphics/parlato.py)
   col parlato completo e chi parla; nella pagina dopo si vede sopra i post, il testo e la riga sotto si correggono
   e "Aggiorna la grafica" la rifà. La grafica è solo per il post IG: Telegram e X restano testo; il tasto
   "Post IG" copia la descrizione (graphic.ig dal servizio) e salva la grafica in galleria (09-rete.js). */
const dich = {post:null, busy:false, key:'', kind:'📲', photos:[], graphic:null};   // News: kind della fonte, photos [{id, url, file, wait}]; graphic {path, image, text, source, photo, ig}

function dichReset() {
  dich.photos.forEach(p => URL.revokeObjectURL(p.url));
  Object.assign(dich, {post:null, busy:false, key:'', kind:'📲', photos:[], graphic:null});
  if ($('dichText')) { $('dichText').value = ''; $('dichHint').textContent = ''; dichCount(); }
  if ($('dichSrcIn')) { $('dichSrcIn').value = ''; dichSrcShow(); dichPhotosRender(); }
}

function dichPost(payload, timeout) {
  return netFetch(`${directBase}/dichiarazioni`, {
    method:'POST', headers:{'Content-Type':'application/json','X-ImageGEN-Session':session},
    body:JSON.stringify({v:1, action:'dichiarazioni', session, ...payload})
  }, timeout, 2, false).then(async response => {
    const body = await response.json().catch(() => ({}));
    if (!response.ok || !body.ok) throw new Error(body.error || 'Non riuscito. Riprova.');
    return body;
  });
}

const dichNews = () => kind === 'dich' && phase === 'news';

// Testi delle due pagine: News (testo semplice + fonte) o Dichiarazioni (uno o due blocchi).
function dichTexts() {
  const news = dichNews();
  $('dichTextLead').textContent = news ? 'Notizia' : 'Dichiarazione';
  $('dichText').placeholder = news
    ? '🆙 La Juventus ha avviato i contatti con l’entourage di Kenan Yildiz per il rinnovo.'
    : '🗣️ Luciano Spalletti a Sky Sport dopo #JuveOmonia: “…”.';
  const tips = news
    ? [['Aa','Testo semplice: grassetti e hashtag li mette lui'], ['📲','Fonte nel suo campo: vuoto = senza fonte'],
       ['–','Più fonti col trattino: Fabrizio Romano - YouTube']]
    : [['Aa','Testo già scritto, con le virgolette'], ['2×','Due versioni: la lunga su Telegram, la corta su X'],
       ['“ ”','Con la foto esce anche la grafica col parlato']];
  $('dichTips').innerHTML = tips.map(([i, t]) => `<div class="dt-tip"><span class="dt-ti">${i}</span><span></span></div>`).join('');
  $('dichTips').querySelectorAll('.dt-tip span:last-child').forEach((el, i) => { el.textContent = tips[i][1]; });
  $('dichSrcBox').hidden = !news;
  $('dichPhotoBox').hidden = false;
  $('dichPhotoLab').textContent = news ? 'Foto' : 'Foto per la grafica';
  if (news) dichSrcShow();
  dichPhotosRender();
  dichCount();
}

function dichCount() { $('dichCount').textContent = `${[...$('dichText').value.trim()].length} caratteri`; }

// "Prepara i testi": versioni Telegram e X (una volta per testo). false = resta sulla pagina.
async function dichConvert() {
  if (dichNews()) dichSrcPull();
  if (dich.photos.some(p => p.wait)) { showError('Aspetta: sto caricando le foto.'); return false; }
  const text = dichFullText();
  if (text.length < 5) { showError('Incolla il testo da sistemare.'); return false; }
  const gphoto = dichNews() ? '' : ((dich.photos.find(p => p.id) || {}).id || '');
  if (dich.key === text && dich.post && (dich.graphic ? dich.graphic.photo : '') === gphoto) return true;
  if (dich.busy) return false;
  if (!directBase || !session) { showError('Sessione vecchia. Riavvia ImageGen dal workflow.'); return false; }
  dich.busy = true;
  $('nextButton').disabled = true;
  try {
    const body = await dichPost(dichNews() ? {text, mode:'news'} : {text}, 20000);
    if (!body.post) throw new Error('Nessun testo trovato.');
    Object.assign(dich, {post:body.post, key:text, graphic:null});
    share.state = {};                                           // testo nuovo: i tasti ripartono
    const g = body.post.graphic;
    if (gphoto && g && g.text) await dichGraphicMake(gphoto, g.text, g.source || '');   // grafica Parlato
    haptic('success');
    return true;
  } catch (error) {
    showError(error && error.name === 'AbortError' ? 'Il servizio non risponde. Riprova.' : (error.message || 'Non riuscito.'));
    return false;
  } finally {
    dich.busy = false;
    $('nextButton').disabled = sessionExpired();
  }
}

// I due post come nelle app: messaggio del canale Telegram e post su X.
// logo Telegram intero (cerchio azzurro, aereo bianco) e logo X: disegnati a 24, nessun cerchio aggiunto
const DICH_TG = '<circle cx="12" cy="12" r="11" fill="#fff"/><path fill="#2AABEE" d="M11.944 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0a12 12 0 0 0-.056 0zm4.962 7.224c.1-.002.321.023.465.14a.506.506 0 0 1 .171.325c.016.093.036.306.02.472-.18 1.898-.962 6.502-1.36 8.627-.168.9-.499 1.201-.82 1.23-.696.065-1.225-.46-1.9-.902-1.056-.693-1.653-1.124-2.678-1.8-1.185-.78-.417-1.21.258-1.91.177-.184 3.247-2.977 3.307-3.23.007-.032.014-.15-.056-.212s-.174-.041-.249-.024c-.106.024-1.793 1.14-5.061 3.345-.48.33-.913.49-1.302.48-.428-.008-1.252-.241-1.865-.44-.752-.245-1.349-.374-1.297-.789.027-.216.325-.437.893-.663 3.498-1.524 5.83-2.529 6.998-3.014 3.332-1.386 4.025-1.627 4.476-1.635z"/>';
function dichRender() {
  const box = $('dichList');
  box.innerHTML = '';
  const p = dich.post;
  if (!p) return;
  postCards(box, {...p, ig:!dichNews() && dich.graphic ? dich.graphic.ig : ''}, 'Solo il completo: su X non va. Per X aggiungi anche il 280.');
  const photos = dichNews() ? dich.photos.filter(ph => ph.id) : [];
  const bub = box.querySelector('.dtg-bub');
  if (photos.length && bub) {                                   // foto sopra il testo, come nel canale
    const g = document.createElement('div');
    g.className = `dtg-ph${photos.length === 1 ? ' one' : ''}`;
    photos.forEach(ph => { const im = document.createElement('img'); im.src = ph.url; im.alt = ''; g.appendChild(im); });
    bub.prepend(g);
  }
  if (!dichNews() && dich.graphic) {
    dichGraphicRender(box);
    $('dichOutLead').textContent = `La grafica è per il post IG: “Post IG” copia la descrizione e salva la grafica in galleria. Telegram${p.x ? ' e X restano' : ' resta'} solo testo.`;
    return;
  }
  $('dichOutLead').textContent = photos.length
    ?`Così escono i post. “Invia” manda nel bot ${photos.length === 1 ? 'la foto' : 'le foto'} con il testo sotto${p.x ? ', “Post” le dà a X con il testo (il testo è anche negli appunti)' : ''}.`
    : p.x ? 'Così escono i post. “Invia” lo manda nel bot per Telegram, “Post” apre X con il testo.' : 'Così esce il post. “Invia” lo manda nel bot per Telegram.';
}

// Riquadri Telegram e X in `box`. p: {tg (HTML Telegram), x, emoji ({id: miniatura})?, tg_len?, x_len?, tg_label?, x_label?, limit?}.
// Senza testo X: il riquadro X dice `noX`, o sparisce se noX è vuoto (grafiche che su X non vanno).
function postCards(box, p, noX='') {
  const esc = t => String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  const xHtml = esc(p.x || '').replace(/(^|[\s(“"])([#@][\p{L}\p{N}_]+)/gu, '$1<span class="dx-link">$2</span>');
  const xLen = p.x_len != null ? p.x_len : [...(p.x || '')].length;
  const over = p.limit && xLen > p.limit;
  const head = (cls, icon, name, label, n) => `<div class="dp-head"><svg class="dp-logo ${cls}" viewBox="0 0 24 24" aria-hidden="true">${icon}</svg>` +
    `<span class="dp-name">${name}${label ? ` · ${esc(label)}` : ''}</span>${n.text ? `<span class="dp-n${n.over ? ' over' : ''}">${n.text}</span>` : ''}</div>`;
  let html = '';
  if (p.tg) html += `<section class="dp">${head('tg', DICH_TG, 'Telegram', p.tg_label, {text: p.tg_len != null ? `${p.tg_len} caratteri` : ''})}` +
      `<div class="dtg-bub"><div class="dtg-ch">Juventus Reborn</div><div class="dtg-txt"></div>` +
      `<div class="dtg-meta">👁 1 · ora</div></div></section>`;
  if (p.x) html += `<section class="dp">${head('x', ICONS.xq, 'X', p.x_label, {text: p.limit ? `${xLen}/${p.limit}` : `${xLen} caratteri`, over})}` +
      `<div class="dx"><div class="dx-who"><b>Juventus Reborn</b> <span>@Juventus_Reborn</span></div><div class="dx-txt">${xHtml}</div></div></section>`;
  else if (noX) html += `<section class="dp">${head('x', ICONS.xq, 'X', p.x_label, {text:'non va'})}<div class="dx dx-none">${esc(noX)}</div></section>`;
  // Post IG (POTM): la descrizione che il tasto "Post IG" copia negli appunti
  if (p.ig) html += `<section class="dp">${head('ig', '<rect x="3" y="3" width="18" height="18" rx="5.2" fill="none" stroke="currentColor" stroke-width="2.1"/><circle cx="12" cy="12" r="4.1" fill="none" stroke="currentColor" stroke-width="2.1"/><circle cx="17.4" cy="6.6" r="1.15" fill="currentColor"/>', 'Instagram', 'post', {text:''})}` +
      `<div class="dx"><div class="dx-who"><b>juventus_reborn</b></div><div class="dx-txt">${esc(p.ig)}</div></div></section>`;
  box.innerHTML = html;
  const tg = box.querySelector('.dtg-txt');
  if (tg) {
    tg.innerHTML = p.tg;                                      // HTML di Telegram fatto dal servizio (testo già con l'escape)
    // emoji personalizzate: la miniatura dal servizio al posto del simbolo normale (se manca, resta il simbolo)
    tg.querySelectorAll('tg-emoji[emoji-id]').forEach(el => {
      const src = (p.emoji || {})[el.getAttribute('emoji-id')];
      if (!src) return;
      const img = document.createElement('img');
      img.className = 'tg-em';
      img.src = src;
      img.alt = el.textContent;
      el.replaceWith(img);
    });
    // emoji normali del testo: grandi come quelle personalizzate (su Telegram hanno la stessa grandezza)
    const walk = document.createTreeWalker(tg, NodeFilter.SHOW_TEXT);
    const texts = [];
    while (walk.nextNode()) if (DICH_EMOJI.test(walk.currentNode.nodeValue)) texts.push(walk.currentNode);
    texts.forEach(t => {
      const span = document.createElement('span');
      span.innerHTML = esc(t.nodeValue).replace(DICH_EMOJI_ALL, m => `<span class="tg-uem">${m}</span>`);
      t.replaceWith(...span.childNodes);
    });
  }
  // testi lunghi (il completo): chiusi, con "Mostra altro" per vederli interi
  box.querySelectorAll('.dtg-txt,.dx-txt').forEach(el => {
    if (el.scrollHeight <= DICH_FOLD + 40) return;
    el.classList.add('fold');
    const more = document.createElement('button');
    more.type = 'button';
    more.className = 'dp-more';
    more.textContent = 'Mostra altro';
    more.addEventListener('click', () => {
      const open = el.classList.toggle('fold') === false;
      more.textContent = open ? 'Mostra meno' : 'Mostra altro';
      haptic('select');
    });
    el.after(more);
  });
}

// Anteprima delle grafiche: sotto l'immagine, i testi che partiranno con la foto (didascalia Telegram e X).
let previewTextsKey = '';
async function previewTextsLoad() {
  const box = $('previewTexts');
  const raw = previewPayloadText;
  if (!box || !raw || previewTextsKey === raw) return;
  previewTextsKey = raw;
  previewX = null;
  previewIg = '';
  box.innerHTML = '';
  box.hidden = true;
  try {
    const t = await setPost({action:'caption_preview', payload:JSON.parse(raw)});
    if (previewTextsKey !== raw) return;
    previewX = t.x || '';
    previewIg = t.ig || '';
    shareRender();
    if (!t.tg && !t.x && !t.ig) return;
    box.hidden = false;
    const tgLen = t.tg ? (() => { const d = document.createElement('div'); d.innerHTML = t.tg; return [...d.textContent.trim()].length; })() : null;
    postCards(box, {tg:t.tg, x:t.x, ig:t.ig, tg_len:tgLen, emoji:t.emoji});
  } catch (_) { if (previewTextsKey === raw) previewTextsKey = ''; }    // testi non indispensabili: resta la sola immagine
}
const DICH_EMOJI_ALL = /\p{Regional_Indicator}{2}|\p{Extended_Pictographic}(?:\uFE0F|[\u{1F3FB}-\u{1F3FF}]|\u200D\p{Extended_Pictographic}\uFE0F?)*/gu, DICH_EMOJI = new RegExp(DICH_EMOJI_ALL.source, 'u');   // emoji normali del testo
const DICH_FOLD = 210;                                         // px visibili prima di "Mostra altro" (circa 10 righe)

// "Invia": nel bot solo la versione Telegram (una volta sola); X lo apre il tasto "Post".
// Grafica Parlato (post IG): foto + parlato + riga sotto -> anteprima e grafica intera da salvare in galleria.
async function dichGraphicMake(photo, text, source) {
  try {
    const body = await dichPost({graphic:{photo, text, source}}, 90000);
    const g = body.graphic || {};
    dich.graphic = {path:g.path, image:g.image, text, source, photo, ig:(dich.post.graphic || {}).ig || ''};
    return true;
  } catch (error) {
    showError(error && error.name === 'AbortError' ? 'La grafica non è arrivata. Riprova.' : (error.message || 'Grafica non riuscita.'));
    return false;
  }
}

// Pagina dei testi: la grafica sopra i post; toccandola si apre il foglio per correggere parlato e riga sotto.
function dichGraphicRender(box) {
  const g = dich.graphic;
  if (!g) return;
  const wrap = document.createElement('section');
  wrap.className = 'dp dg';
  wrap.innerHTML = `<button type="button" class="dg-open" aria-label="Modifica la grafica"><img class="dg-img" alt="Grafica">` +
    `<span class="dg-edit">Modifica</span></button>`;
  wrap.querySelector('.dg-img').src = g.image;
  wrap.querySelector('.dg-open').addEventListener('click', () => { haptic('light'); dichGraphicSheet(); });
  box.prepend(wrap);
}

// Foglio "Modifica grafica", come quello del Calendario: testo, riga sotto, Annulla / Aggiorna.
function dichGraphicSheet() {
  const g = dich.graphic;
  if (!g || dich.busy) return;
  let ov = $('dgOv');
  if (!ov) {
    ov = document.createElement('div');
    ov.id = 'dgOv';
    ov.className = 'mod-ov';
    ov.innerHTML = `<div class="mod-sh dg-sh" role="dialog" aria-modal="true" aria-labelledby="dgShTitle"><div class="mod-bar"></div>` +
      `<div class="mod-top"><b id="dgShTitle">Modifica grafica</b><button type="button" id="dgShClose">Chiudi</button></div>` +
      `<div class="dt-box dt-small"><div class="dt-head"><span class="dt-lab">Testo</span><span class="dt-opt">tra le virgolette</span></div>` +
      `<textarea id="dgShText" class="dt-area" spellcheck="true"></textarea></div>` +
      `<div class="dt-box dt-small"><div class="dt-head"><span class="dt-lab">Sotto</span><span class="dt-opt">chi parla e dove</span></div>` +
      `<input id="dgShSrc" class="dt-in" type="text" autocomplete="off" spellcheck="false"></div>` +
      `<div class="cal-sh-btns"><button type="button" id="dgShCancel" class="btn ghost">Annulla</button>` +
      `<button type="button" id="dgShSave" class="btn primary">Aggiorna</button></div></div>`;
    document.body.appendChild(ov);
    const close = () => { if (!dich.busy) ov.classList.remove('open'); };
    $('dgShClose').addEventListener('click', close);
    $('dgShCancel').addEventListener('click', close);
    ov.addEventListener('click', e => { if (e.target === ov) close(); });
    const changed = () => {
      const cur = dich.graphic || {};
      $('dgShSave').disabled = !$('dgShText').value.trim()
        || ($('dgShText').value.trim() === cur.text && $('dgShSrc').value.trim() === cur.source);
    };
    $('dgShText').addEventListener('input', changed);
    $('dgShSrc').addEventListener('input', changed);
    $('dgShSave').addEventListener('click', async () => {
      const cur = dich.graphic;
      if (!cur || dich.busy) return;
      const save = $('dgShSave');
      dich.busy = save.disabled = true;
      save.textContent = 'Sto rifacendo…';
      const ok = await dichGraphicMake(cur.photo, $('dgShText').value.trim(), $('dgShSrc').value.trim());
      dich.busy = false;
      save.textContent = 'Aggiorna';
      if (ok) { ov.classList.remove('open'); delete share.state.igp; haptic('success'); dichRender(); shareRender(); }
      else changed();
    });
  }
  $('dgShText').value = g.text;
  $('dgShSrc').value = g.source;
  $('dgShSave').disabled = true;
  $('dgShSave').textContent = 'Aggiorna';
  ov.classList.add('open');
}

// "Post IG": descrizione negli appunti e grafica nella galleria (la salva Telegram), poi il post da Instagram.
async function dichShareIg() {
  const g = dich.graphic;
  if (!g || share.state.igp === 'busy') return;
  let copied = true;
  try { await navigator.clipboard.writeText(g.ig); } catch (_) { copied = false; }
  if (!tg || typeof tg.isVersionAtLeast !== 'function' || !tg.isVersionAtLeast('8.0')) {
    showError('Telegram non riesce a salvare la foto: aggiornalo e riprova.');
    return;
  }
  const name = `parlato-${new Date().toISOString().slice(0,16).replace(/[-:T]/g,'')}.png`;
  const saved = await telegramDownload(directBase + g.path, name);
  if (saved === null) { showError('Telegram non riesce a salvare la foto: aggiornalo e riprova.'); return; }
  if (!saved) { if (!copied) showError('Descrizione non copiata: copiala dal riquadro Instagram.'); return; }
  if (!copied) showError('Foto salvata, ma descrizione non copiata: copiala dal riquadro Instagram.');
  share.state.igp = 'done';
  haptic('success');
  shareRender();
  if (copied) shareAfter();
}

async function dichSend() {
  if (!dich.post || dich.busy || share.state.tg) return;
  dich.busy = true;
  share.state.tg = 'busy';
  shareRender();
  try {
    const photos = dichNews() ? dich.photos.filter(p => p.id).map(p => p.id) : [];
    await dichPost({post:{raw:dich.post.raw, ...(photos.length ? {photos} : {})}}, photos.length ? 120000 : 30000);
    share.state.tg = 'done';
    haptic('success');
    showToastSafe(photos.length ? `Nel bot: Telegram con ${photos.length === 1 ? 'la foto' : `${photos.length} foto`}.` : 'Nel bot: Telegram.');
    shareAfter();                                               // fatti tutti i tasti: si chiude
  } catch (error) {
    share.state.tg = '';
    showError(error.message || 'Invio non riuscito.');
  } finally {
    dich.busy = false;
    shareRender();
  }
}


/* ---------- News: fonte a parte e foto ----------
   La fonte ha il suo campo sotto il testo: piena va in fondo alla notizia ("📲 Fabrizio Romano"), vuota niente
   fonte. Il tasto a sinistra cambia 📲 / 📰 / 🖥. Col trattino si aggiunge altro vicino (Fabrizio Romano -
   YouTube). Se nel testo incollato c'è una riga che comincia con 📲 / 📰 / 🖥, si sposta da sola nel campo.
   Mentre si scrive escono le fonti che iniziano così (della parte dopo l'ultimo trattino), con la loro faccia:
   elenco dal servizio (notizie.sources_list), lo stesso di Impostazioni › Fonti delle News.
   Foto: da 1 a 10, caricate subito (/upload); "Invia" le manda nel bot con il testo sotto, "Post" le dà a X. */
const dichSrc = {list:null, loading:null};
const DICH_KINDS = ['📲', '📰', '🖥'];
const DICH_SRC_LINE = /^\s*(📲|📰|🖥)️?\s*(.*\S)\s*$/u;
const DICH_MAX_PHOTOS = 10;
const dichMaxPhotos = () => dichNews() ? DICH_MAX_PHOTOS : 1;     // Dichiarazioni: una foto, per la grafica

// Testo che va al servizio: la notizia e, se c'è, la fonte come ultima riga.
function dichFullText() {
  const text = $('dichText').value.trim();
  if (!dichNews()) return text;
  const src = $('dichSrcIn').value.trim().replace(/\s+/g, ' ');
  return src ? `${text}\n\n${dich.kind} ${src}` : text;
}

function dichSrcShow() {
  $('dichSrcKind').textContent = dich.kind;
  $('dichSrcClear').hidden = !$('dichSrcIn').value;
}

// Righe del testo che cominciano con 📲 / 📰 / 🖥: l'ultima va nel campo Fonte, tutte escono dal testo.
function dichSrcPull() {
  const area = $('dichText');
  let found = null;
  const keep = area.value.split('\n').filter(line => {
    const m = line.match(DICH_SRC_LINE);
    if (m) found = m;
    return !m;
  });
  if (!found) return false;
  area.value = keep.join('\n').replace(/\s+$/, '');
  dich.kind = found[1];
  $('dichSrcIn').value = found[2].trim();
  dichSrcShow();
  dichCount();
  return true;
}

function dichSourcesLoad(force) {
  if (force) dichSrc.list = null;
  if (dichSrc.list || dichSrc.loading) return dichSrc.loading || Promise.resolve(dichSrc.list);
  dichSrc.loading = setPost({action:'news_sources'})
    .then(b => { dichSrc.list = b.sources || []; return dichSrc.list; })
    .catch(() => { dichSrc.list = null; return []; })
    .finally(() => { dichSrc.loading = null; });
  return dichSrc.loading;
}

// Parte del campo che si sta scrivendo: quella dopo l'ultimo trattino.
function dichSrcPart() {
  const v = $('dichSrcIn').value, m = v.match(/^(.*\s[-–]\s)(.*)$/s);
  return m ? {head:m[1], query:m[2].trim()} : {head:'', query:v.trim()};
}

function dichSrcMatches(query) {
  const q = norm(query).replace(/\s+/g, ' ');
  if (!q || !dichSrc.list) return [];
  const words = s => norm(s).split(/[\s\-–—]+/).filter(Boolean);
  const hit = s => {
    const name = norm(s.name), ws = words(s.name);
    if (name.startsWith(q)) return 0;
    if (ws.some((w, i) => ws.slice(i).join(' ').startsWith(q))) return 1;
    return norm(s.x).replace('@', '').startsWith(q.replace('@', '').replace(/\s/g, '')) ? 2 : -1;
  };
  return dichSrc.list.map(s => [hit(s), s]).filter(([h]) => h >= 0)
    .sort((a, b) => a[0] - b[0]).slice(0, 8).map(([, s]) => s);
}

function dichSrcRender() {
  const box = $('dichSrcSug');
  const focused = document.activeElement === $('dichSrcIn');
  const part = dichSrcPart();
  const found = focused && dichNews() ? dichSrcMatches(part.query) : [];
  const done = found.length === 1 && norm(found[0].name) === norm(part.query);   // già scritta per intero
  box.hidden = !found.length || done;
  box.innerHTML = '';
  if (box.hidden) return;
  found.forEach(s => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'dt-src';
    b.innerHTML = s.thumb ? `<img alt="" src="${s.thumb}">` : `<span class="dt-src-k"></span>`;
    if (!s.thumb) b.firstChild.textContent = s.kind;
    const t = document.createElement('span'); t.textContent = s.flag ? `${s.name} ${s.flag}` : s.name; b.appendChild(t);
    b.addEventListener('pointerdown', e => e.preventDefault());       // la tastiera resta aperta
    b.addEventListener('click', () => dichSrcPick(s));
    box.appendChild(b);
  });
}

function dichSrcPick(s) {
  const part = dichSrcPart(), input = $('dichSrcIn');
  if (!part.head) dich.kind = s.kind || '📲';                     // la prima fonte decide 📲 / 📰
  input.value = part.head + s.name;                                 // la bandiera la mette il servizio
  input.setSelectionRange(input.value.length, input.value.length);
  input.focus();
  haptic('select');
  dichSrcShow();
  dichSrcRender();
}

function dichSrcSuggest() {
  if (dichSrc.list) dichSrcRender();
  else dichSourcesLoad().then(dichSrcRender);
}

// News incollata da X: via i # davanti alle parole (#Vlahovic -> Vlahovic), gli hashtag li rimette il servizio
function dichNoHash(area) {
  const tag = /#(?=[\p{L}\p{N}_])/gu;
  if (!tag.test(area.value)) return;
  const pos = area.selectionStart, before = area.value.slice(0, pos).replace(tag, '');
  area.value = before + area.value.slice(pos).replace(tag, '');
  area.setSelectionRange(before.length, before.length);
}

$('dichText').addEventListener('input', e => {
  if (dichNews() && e && /^insert(FromPaste|FromDrop|ReplacementText)/.test(e.inputType || '')) dichNoHash($('dichText'));
  dichCount();
  // incollato (o dettato) con la riga 📲: la fonte va nel suo campo
  if (dichNews() && e && /^insert(FromPaste|FromDrop|ReplacementText)/.test(e.inputType || '') && dichSrcPull()) {
    haptic('select');
    showToastSafe('Fonte spostata nel suo campo.');
  }
});
$('dichText').addEventListener('blur', () => { if (dichNews()) dichSrcPull(); });
['input', 'focus', 'click'].forEach(ev => $('dichSrcIn').addEventListener(ev, () => { dichSrcShow(); dichSrcSuggest(); }));
$('dichSrcIn').addEventListener('blur', () => setTimeout(() => { $('dichSrcSug').hidden = true; }, 150));
$('dichSrcIn').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); e.target.blur(); } });
$('dichSrcKind').addEventListener('click', () => {
  dich.kind = DICH_KINDS[(DICH_KINDS.indexOf(dich.kind) + 1) % DICH_KINDS.length];
  haptic('select');
  dichSrcShow();
});
$('dichSrcClear').addEventListener('click', () => {
  $('dichSrcIn').value = '';
  dich.kind = '📲';
  haptic('select');
  dichSrcShow();
  dichSrcRender();
});

// Foto della notizia
function dichPhotosRender() {
  const box = $('dichPhotos');
  if (!box) return;
  box.innerHTML = '';
  dich.photos.forEach(p => {
    const d = document.createElement('div');
    d.className = `dt-ph${p.wait ? ' wait' : ''}`;
    d.innerHTML = `<img alt="" src="${p.url}"><button type="button" class="dt-x" aria-label="Togli la foto">×</button>`;
    d.querySelector('button').addEventListener('click', () => {
      const at = dich.photos.indexOf(p);
      if (at < 0) return;
      URL.revokeObjectURL(p.url);
      dich.photos.splice(at, 1);
      haptic('select');
      dichPhotosRender();
    });
    box.appendChild(d);
  });
  const max = dichMaxPhotos();
  if (dich.photos.length < max) {
    const add = document.createElement('button');
    add.type = 'button'; add.className = 'dt-add';
    add.innerHTML = `<b>+</b>${dich.photos.length ? 'Altra' : 'Foto'}`;
    add.addEventListener('click', () => $('dichPhotoFile').click());
    box.appendChild(add);
  }
  $('dichPhotoN').textContent = max === 1 ? (dich.photos.length ? 'grafica col parlato' : 'facoltativa: fa la grafica')
    : dich.photos.length ? `${dich.photos.length}/${max}` : `facoltative, fino a ${max}`;
}

async function dichPhotosAdd(files) {
  if (!files.length) return;
  if (!directBase || !session) { showError('Sessione vecchia. Riavvia ImageGen dal workflow.'); return; }
  const max = dichMaxPhotos(), room = max - dich.photos.length;
  if (files.length > room) showError(max === 1 ? 'Una foto sola per la grafica: ho preso la prima.' : `Massimo ${max} foto: ho preso le prime ${room}.`);
  const added = files.slice(0, room).map(file => ({id:'', url:URL.createObjectURL(file), file:null, wait:true}));
  dich.photos.push(...added);
  dichPhotosRender();
  await Promise.all(added.map(async (p, i) => {
    try {
      const {blob} = await preparePhoto(files[i]);
      const response = await netFetch(`${directBase}/upload`, {
        method:'POST', headers:{'Content-Type':'image/jpeg','X-ImageGEN-Session':session}, body:blob
      }, 60000);
      const body = await response.json().catch(() => ({}));
      if (!response.ok || !body.ok) throw new Error(body.error || 'Caricamento non riuscito.');
      URL.revokeObjectURL(p.url);
      Object.assign(p, {id:body.photo_id, url:URL.createObjectURL(blob), file:new File([blob], `JR-foto-${i + 1}.jpg`, {type:'image/jpeg'}), wait:false});
    } catch (err) {
      URL.revokeObjectURL(p.url);
      const at = dich.photos.indexOf(p);
      if (at >= 0) dich.photos.splice(at, 1);
      showError(err && err.message ? err.message : 'Caricamento non riuscito.');
    }
    dichPhotosRender();
  }));
}
$('dichPhotoFile').addEventListener('change', e => {
  const files = [...(e.target.files || [])];
  e.target.value = '';
  dichPhotosAdd(files);
});
