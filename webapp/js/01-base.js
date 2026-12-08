/* Mini App ImageGen JR. File caricati in ordine da index.html: l'ordine conta. */
const tg = window.Telegram && window.Telegram.WebApp;
const media = window.matchMedia('(prefers-color-scheme: dark)');
const metaTheme = document.querySelector('meta[name="theme-color"]');

function applyTheme() {
  const theme = tg && ['dark','light'].includes(tg.colorScheme)
    ? tg.colorScheme
    : (media.matches ? 'dark' : 'light');
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  metaTheme.setAttribute('content', theme === 'dark' ? '#161618' : '#F4F3F0');
}
applyTheme();
if (media.addEventListener) media.addEventListener('change', applyTheme);

if (tg) {
  tg.ready();
  tg.expand();
  // Conferma anche quando si chiude con la X nativa di Telegram.
  try { if (typeof tg.enableClosingConfirmation === 'function') tg.enableClosingConfirmation(); } catch (_) {}
  if (tg.onEvent) tg.onEvent('themeChanged', applyTheme);
  if (['ios','android'].includes(tg.platform)) {
    document.documentElement.classList.add('tg-mobile');
    try { if (typeof tg.requestFullscreen === 'function') tg.requestFullscreen(); } catch (_) {}
  }
}

document.addEventListener('gesturestart', e => e.preventDefault(), {passive:false});
document.addEventListener('gesturechange', e => e.preventDefault(), {passive:false});
document.addEventListener('gestureend', e => e.preventDefault(), {passive:false});
let lastTouchEnd = 0;
document.addEventListener('touchend', event => {
  const now = Date.now();
  // Blocca solo il doppio tocco-zoom fuori dai pulsanti: due tocchi rapidi su
  // pulsanti diversi (es. Supplementari poi Rigori) devono funzionare entrambi.
  const onButton = event.target && event.target.closest && event.target.closest('button');
  if (!onButton && now - lastTouchEnd <= 280) event.preventDefault();
  lastTouchEnd = now;
}, {passive:false});

const PLAYERS_URLS = [
  'https://raw.githubusercontent.com/Tommaso20BW/LiveScore_JR/main/data/goal_players.json',
  'https://cdn.jsdelivr.net/gh/Tommaso20BW/LiveScore_JR@main/data/goal_players.json',
  'https://api.github.com/repos/Tommaso20BW/LiveScore_JR/contents/data/goal_players.json?ref=main'
];
const TEAMS_URLS = [
  'https://raw.githubusercontent.com/Tommaso20BW/LiveScore_JR/main/data/fclogo_manifest.json',
  'https://cdn.jsdelivr.net/gh/Tommaso20BW/LiveScore_JR@main/data/fclogo_manifest.json',
  'https://api.github.com/repos/Tommaso20BW/LiveScore_JR/contents/data/fclogo_manifest.json?ref=main'
];

const TEAM_NAMES_URLS = [
  'https://raw.githubusercontent.com/Tommaso20BW/LiveScore_JR/main/data/teams.json',
  'https://cdn.jsdelivr.net/gh/Tommaso20BW/LiveScore_JR@main/data/teams.json',
  'https://api.github.com/repos/Tommaso20BW/LiveScore_JR/contents/data/teams.json?ref=main'
];

// Richieste della home: ognuna apre il suo percorso. Gli eventi della partita (Kick off,
// Half time, ...) sono voci a sé: la fase è già scelta, quindi il passo "Quale evento?" non c'è più.
const ICONS = {
  'goal':'<circle cx="12" cy="12" r="9"/><path d="M12 8.2l3.4 2.5-1.3 4h-4.2l-1.3-4zM12 8.2V3.1M15.4 10.7l5-1.9M14.1 14.7l3.4 4.4M9.9 14.7l-3.4 4.4M8.6 10.7l-5-1.9"/>',
  'saved':'<path d="M7 14V8a1.5 1.5 0 013 0v3.5M10 11V5.5a1.5 1.5 0 013 0V11M13 11V6.5a1.5 1.5 0 013 0V12M16 12V9.5a1.5 1.5 0 013 0V15c0 4-3 6.5-7 6.5-2.6 0-4.3-1-5.6-2.6l-3-3.6a1.5 1.5 0 012.3-1.9L7 15"/>',
  'stats':'<path d="M5 20v-9M12 20V5M19 20v-6"/>',
  'sub':'<path d="M1.5 16.5 6.5 7.5l5 9zM12.5 7.5h10l-5 9z" fill="currentColor" stroke="none"/>',   // tabellone: un triangolo sale, uno scende (bianchi)
  'af':'<path d="M5.5 12.6l4.3 4.3L18.6 7.6" stroke-width="2.8"/>',     // spunta del ✅, bianca sul verde
  'free':'<path d="M4 20l1.2-4.6L15.8 4.8a2 2 0 0 1 2.8 0l.6.6a2 2 0 0 1 0 2.8L8.6 18.8z"/><path d="M13.8 6.8l3.4 3.4"/>',
  'potm':'<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8.5 20h7M10 17h4v3h-4z"/>',
  'motm':'<path d="M12 3.2l2.6 5.3 5.8.85-4.2 4.1 1 5.8L12 16.5l-5.2 2.75 1-5.8-4.2-4.1 5.8-.85z"/>',
  'kick':'<path d="M6 21V4M6 4h12l-3 4.5L18 13H6"/>',
  'half':'<path d="M9 5v14M15 5v14"/>',
  'second':'<path d="M8 5l11 7-11 7z"/>',
  'end90':'<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/>',
  'full':'<path d="M5 21V4M5 4h14v10H5M12 4v10M5 9h14"/>',
  'md':'<path d="M3 7h18v3.5a1.5 1.5 0 000 3V17H3v-3.5a1.5 1.5 0 000-3zM14.5 7v2M14.5 11v2M14.5 15v2"/>',
  'pxi':'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/><circle cx="12" cy="12" r="3"/>',
  'squad':'<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  'xi':'<path d="M8.5 3L3 6l2 4.5 2.5-1.2V21h9V9.3l2.5 1.2L21 6l-5.5-3c-.6 1.6-1.9 2.5-3.5 2.5S9.1 4.6 8.5 3z"/>',
  'bday':'<path d="M4 21h16M5 21v-7a2 2 0 012-2h10a2 2 0 012 2v7M5 16c1.2 1 2.3 1 3.5 0s2.3-1 3.5 0 2.3 1 3.5 0 2.3-1 3.5 0M8 12V9M12 12V9M16 12V9M8 6.5a1 1 0 001-1C9 4.7 8 3.5 8 3.5S7 4.7 7 5.5a1 1 0 001 1zM12 6.5a1 1 0 001-1c0-.8-1-2-1-2s-1 1.2-1 2a1 1 0 001 1zM16 6.5a1 1 0 001-1c0-.8-1-2-1-2s-1 1.2-1 2a1 1 0 001 1z"/>',
  'cal':'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  'ita':'<path fill="currentColor" stroke-width="1.2" stroke-linejoin="round" d="M7.30 3.50 8.33 6.18 11.20 6.33 8.96 8.14 9.71 10.92 7.30 9.35 4.89 10.92 5.64 8.14 3.40 6.33 6.27 6.18ZM16.70 3.50 17.73 6.18 20.60 6.33 18.36 8.14 19.11 10.92 16.70 9.35 14.29 10.92 15.04 8.14 12.80 6.33 15.67 6.18ZM7.30 12.80 8.33 15.48 11.20 15.63 8.96 17.44 9.71 20.22 7.30 18.65 4.89 20.22 5.64 17.44 3.40 15.63 6.27 15.48ZM16.70 12.80 17.73 15.48 20.60 15.63 18.36 17.44 19.11 20.22 16.70 18.65 14.29 20.22 15.04 17.44 12.80 15.63 15.67 15.48Z"/>',
  'table':'<path d="M3 20h18M4.5 20v-6h5v6M9.5 20V8h5v12M14.5 20v-4h5v4"/>',
  'conv':'<circle cx="10" cy="8" r="3.5"/><path d="M3.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6M19 8v6M16 11h6"/>',   // convocato: persona con il +
  'jr':'<rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="9" cy="9" r="1.8"/><path d="M21 16l-5-5-9 10"/>',
  'igbn':'<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  'rin':'<defs><mask id="rinm"><rect width="24" height="24" fill="#fff"/><path d="M14.65 18.2 15.03 16.43 15.70 15.16 17.46 16.64 16.33 17.53ZM15.91 14.68 17.27 13.08 19.25 14.76 17.89 16.36ZM17.51 12.63 20.15 9.50A1.4 1.4 0 0 1 22.29 11.30L19.65 14.43Z" fill="#000" stroke="#000" stroke-width="1.3" stroke-linejoin="round"/></mask><mask id="rinn"><rect width="24" height="24" fill="#fff"/><circle cx="15.49" cy="17.21" r=".28" fill="#000"/><path d="M14.65 18.2 15.49 17.21" stroke="#000" stroke-width=".22"/></mask></defs><g mask="url(#rinm)"><path d="M14.6 2.8 4.9 3.6C4.3 3.65 4.0 4.0 4.05 4.6L5.0 19.9C5.05 20.5 5.4 20.85 6.0 20.8L17.5 20.0C18.1 19.95 18.4 19.6 18.35 19.0L17.8 5.3Z" fill="none" stroke="currentColor" stroke-width=".82"/><path d="M14.6 2.8 17.8 5.3 16.1 5.5C15.1 5.6 14.6 4.9 14.6 4.0ZM5.5 5.05 13.5 4.45C13.65 4.44 13.7 4.5 13.7 4.6L13.75 5.6C13.76 5.7 13.7 5.75 13.6 5.76L5.6 6.45C5.5 6.46 5.45 6.4 5.45 6.3L5.4 5.2C5.4 5.1 5.42 5.06 5.5 5.05Z" fill="currentColor" stroke="none"/><path d="M5.75 7.95 16 7.05M5.85 9.55 16.15 8.6M6 11.15 16.3 10.2M6.1 12.7 16.4 11.75M6.3 14.3 12.85 13.6" fill="none" stroke="currentColor" stroke-width=".6" stroke-linecap="round"/><path d="M6.5 19.9 17.1 18.85" fill="none" stroke="currentColor" stroke-width=".35" stroke-linecap="round"/><path d="M6.7 18.8C7.6 18.2 8.3 17.5 8.6 16.6C8.9 15.7 8.5 15.3 8.1 15.9C7.7 16.6 7.8 17.9 8.6 18.1C9.3 18.2 9.9 17.4 9.7 16.9C9.4 16.6 9.0 17.6 9.6 18C10.1 18.2 10.6 17.6 10.9 17.1L10.7 18.1C11 17.3 11.6 16.9 11.7 17.4L11.6 18.1C11.9 17.3 12.5 16.9 12.6 17.4L12.6 17.9C12.8 18.1 13.4 18.1 14 18" fill="none" stroke="currentColor" stroke-width=".4" stroke-linecap="round" stroke-linejoin="round"/></g><path mask="url(#rinn)" d="M14.65 18.2 15.03 16.43 15.70 15.16 17.46 16.64 16.33 17.53ZM15.91 14.68 17.27 13.08 19.25 14.76 17.89 16.36ZM17.51 12.63 20.15 9.50A1.4 1.4 0 0 1 22.29 11.30L19.65 14.43Z" fill="currentColor" stroke="none"/>',
  'g-news':'<path d="M5 4h11v15a2 2 0 002 2H7a2 2 0 01-2-2z"/><path d="M16 8h3v11a2 2 0 01-2 2M8 8h5M8 12h5M8 16h3"/>',   // giornale
  'g-pre':'<rect x="6" y="4" width="12" height="17" rx="2"/><path d="M9 4h6v3H9zM9 12h6M9 16h4"/>',
  'g-events':'<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/>',
  'g-play':'<circle cx="12" cy="12" r="9"/><path d="M12 8.2l3.4 2.5-1.3 4h-4.2l-1.3-4zM12 8.2V3.1M15.4 10.7l5-1.9M14.1 14.7l3.4 4.4M9.9 14.7l-3.4 4.4M8.6 10.7l-5-1.9"/>',
  'g-other':'<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
  'home':'<path d="M3 11l9-8 9 8M5 10v10h14V10"/>',
  'sent':'<path d="M21 3L10 14M21 3l-7 18-4-7-7-4z"/>',
  'xq':'<path fill="currentColor" stroke="none" d="M17.75 3h3.07l-6.7 7.66L22 21h-6.17l-4.83-6.32L5.47 21H2.4l7.17-8.2L2 3h6.33l4.37 5.77L17.75 3zm-1.08 16.17h1.7L7.4 4.73H5.58l11.09 14.44z"/>',
  'dich':'<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0013 0M12 17.5V21"/>',   // microfono semplice: capsula vuota, arco e asta
  'thq':'<path fill="currentColor" stroke="none" d="M12.186 24h-.007c-3.581-.024-6.334-1.205-8.184-3.509C2.35 18.44 1.5 15.586 1.472 12.01v-.017c.03-3.579.879-6.43 2.525-8.482C5.845 1.205 8.6.024 12.18 0h.014c2.746.02 5.043.725 6.826 2.098 1.677 1.29 2.858 3.13 3.509 5.467l-2.04.569c-1.104-3.96-3.898-5.984-8.304-6.015-2.91.022-5.11.936-6.54 2.717C4.307 6.504 3.616 8.914 3.589 12c.027 3.086.718 5.496 2.057 7.164 1.43 1.783 3.631 2.698 6.54 2.717 2.623-.02 4.358-.631 5.8-2.045 1.647-1.613 1.618-3.593 1.09-4.798-.31-.71-.873-1.3-1.634-1.75-.192 1.352-.622 2.446-1.284 3.272-.886 1.102-2.14 1.704-3.73 1.79-1.202.065-2.361-.218-3.259-.801-1.063-.689-1.685-1.74-1.752-2.964-.065-1.19.408-2.285 1.33-3.082.88-.76 2.119-1.207 3.583-1.291a13.853 13.853 0 0 1 3.02.142c-.126-.742-.375-1.332-.75-1.757-.513-.586-1.308-.883-2.359-.89h-.029c-.844 0-1.992.232-2.721 1.32L7.734 7.847c.98-1.454 2.568-2.256 4.478-2.256h.044c3.194.02 5.097 1.975 5.287 5.388.108.046.216.094.321.142 1.49.7 2.58 1.761 3.154 3.07.797 1.82.871 4.79-1.548 7.158-1.85 1.81-4.094 2.628-7.277 2.65Zm1.003-11.69c-.242 0-.487.007-.739.021-1.836.103-2.98.946-2.916 2.143.067 1.256 1.452 1.839 2.784 1.767 1.224-.065 2.818-.543 3.086-3.71a10.5 10.5 0 0 0-2.215-.221z"/>',
  'igq':'<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r=".6" fill="currentColor"/>'
};
const svgIcon = (id, cls) => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[id] || ''}</svg>`;
const REQUESTS = [
  {id:'goal',   kind:'goal',  icon:'goal', title:'Gol',          desc:'Giocatore, minuto e risultato', keys:'rete marcatore'},
  {id:'saved',  kind:'saved', icon:'saved', title:'Parata',       desc:'Il portiere protagonista', keys:'portiere'},
  {id:'sub',    kind:'sub',   icon:'sub', title:'Cambio',       desc:'Chi entra e chi esce: 5 cambi, 11 in amichevole', keys:'sostituzione entra esce'},
  {id:'stats',  kind:'stats', icon:'stats', title:'Statistiche',  desc:'Possesso, tiri, xG e altri numeri', keys:'numeri possesso'},
  {id:'awards', kind:'award', icon:'motm', title:'Premi', desc:'Man of the Match o Player of the Month', keys:'motm potm premio migliore mese'},
  {id:'potm',   kind:'potm',  icon:'potm', title:'Player of the Month', desc:'Poster oro del giocatore del mese, con la sua foto'},
  {id:'motm',   kind:'motm',  icon:'motm', title:'Man of the Match', desc:'Poster del migliore in campo, con la sua foto'},
  {id:'kick',   kind:'match', phase:'kick',       icon:'kick', title:'Kick Off',    desc:'Si parte: la partita sta per iniziare', keys:'inizio fase'},
  {id:'half',   kind:'match', phase:'half',       icon:'half', title:'Half Time',   desc:'Risultato dell’intervallo, con foto', keys:'intervallo primo tempo fase'},
  {id:'second', kind:'match', phase:'second',     icon:'second', title:'2nd Half',    desc:'Inizia il secondo tempo', keys:'secondo tempo ripresa fase'},
  {id:'end90',  kind:'match', phase:'end_of_90',  icon:'end90', title:'End Of 90’',  desc:'Risultato dopo i 90 minuti, con foto', keys:'novanta fase'},
  {id:'full',   kind:'match', phase:'full',       icon:'full', title:'Full Time',   desc:'Finale, supplementari e rigori, con foto', keys:'fine finale risultato fase'},
  {id:'md',     kind:'md',    icon:'md', title:'Matchday',     desc:'Presentazione della partita', keys:'partita presentazione match day'},
  {id:'pxi',    kind:'pxi',   icon:'pxi', title:'Probabile XI', desc:'Formazione probabile sul campo', keys:'formazione probabili'},
  {id:'squad',  kind:'squad', icon:'squad', title:'Squad List',   desc:'Lista dei convocati', keys:'convocati lista'},
  {id:'xi',     kind:'xi',    icon:'xi', title:'Starting XI',  desc:'Formazione ufficiale con foto', keys:'formazione titolari ufficiale'},
  {id:'cal',    kind:'cal',   icon:'cal', title:'Calendario',   desc:'Le partite del mese', keys:'partite mese'},
  {id:'table',  kind:'table', icon:'table', title:'Classifica',  desc:'Classifiche e tabelloni, aggiornati da Diretta.it', keys:'risultati serie a tabellone coppa'},
  {id:'conv',   kind:'conv',  icon:'conv', title:'Convocati',    desc:'Bianconeri convocati in nazionale, con le bandiere', keys:'nazionale nazionali'},
  {id:'jr',     kind:'jr',    icon:'jr', title:'Post',         desc:'Foto con il logo JR: classica, sfocata, collage o con titolo', keys:'foto logo collage'},
  {id:'rin',    kind:'rin',   icon:'rin', title:'Rinnovi',      desc:'Maglia stesa con nome e anno del contratto', keys:'contratto'},
  {id:'af',     kind:'af',    icon:'af', title:'Here we go!', desc:'Acquisto ufficiale: poster oro AFFARE FATTO con la foto', keys:'acquisto ufficiale mercato affare fatto'},
  {id:'bday',   kind:'bday',  icon:'bday', title:'Compleanno',   desc:'Auguri a un giocatore della rosa o a un ex', keys:'auguri anni'},
  {id:'free',   kind:'free',  icon:'free', title:'Editor libero', desc:'Foto, testi e logo dove vuoi; modelli da salvare', keys:'libero modelli'},
  {id:'igbn',   kind:'igbn',  icon:'igbn', title:'Storia Instagram', desc:'Notizia in formato storia', keys:'storia ig instagram notizia'},
  {id:'igq',    kind:'igq',   icon:'igq', title:'Citazione Instagram', desc:'Post, storia o commento scelto', keys:'ig instagram commento'},
  {id:'xq',     kind:'xq',    icon:'xq', title:'Citazione X',  desc:'Post X: testo, account e foto (o sfondo)', keys:'twitter tweet'},
  {id:'thq',    kind:'thq',   icon:'thq', title:'Citazione Threads', desc:'Post Threads: testo, account e foto (o sfondo)', keys:'threads'},
  {id:'news',   kind:'dich',  phase:'news', icon:'g-news', title:'News', desc:'Testo semplice: grassetti e fonte per Telegram, hashtag e @fonte per X', keys:'notizia telegram x hashtag'},
  {id:'dich',   kind:'dich',  icon:'dich', title:'Dichiarazioni', desc:'Testo già scritto: post per Telegram e X; con la foto anche la grafica', keys:'intervista parole conferenza'},
  {id:'sent',   kind:'sent',  icon:'sent', title:'Ultimi invii', desc:'Ripubblica o modifica le grafiche già inviate'},
  {id:'ita',    kind:'ita',   icon:'ita', title:'Italia',       desc:'Grafiche della Nazionale', keys:'nazionale azzurri'}
];
// Ordine dagli invii veri (3/11-7/12/2026: 205 grafiche): Notizie in cima (ogni giorno), poi le più usate
// (Storia IG 65, Pre-gara 57, Giocatori 24, Classifiche 18, Citazioni 13); poi la partita in diretta (la fa già il bot) e la Nazionale.
const HOME_GROUPS = [
  {icon:'g-news', title:'Notizie',               ids:['news','dich']},
  {icon:'jr', title:'Post e storie',             ids:['igbn','jr']},
  {icon:'g-pre', title:'Pre-gara',              ids:['md','squad','pxi','xi']},
  {icon:'motm', title:'Giocatori',               ids:['af','awards','bday','rin']},
  {icon:'table', title:'Classifiche e calendario', ids:['table','cal']},
  {icon:'igq', title:'Citazioni',                ids:['igq','xq','thq']},
  {icon:'g-events', title:'Fasi della partita', ids:['kick','half','second','end90','full']},
  {icon:'g-play', title:'In partita',            ids:['goal','saved','sub','stats']},
  {icon:'ita', title:'Nazionale',                ids:['ita','conv']},
  {icon:'free', title:'Altro',                   ids:['free']}          // Ultimi invii: in Impostazioni
];
const currentRequest = () => REQUESTS.find(r => r.kind === kind && ((kind !== 'match' && kind !== 'dich') || (r.phase || '') === phase));   // Dichiarazioni e News: stesso flusso, phase 'news';
const COMPETITIONS_UEFA = [
  ['uefa.champions','Champions League'],['uefa.europa','Europa League'],
  ['uefa.europa.conf','Conference League']
];
function competitionOptions() {
  if (nat) return NAT_COMPETITIONS;
  const friendly = [['club.friendly','Amichevole']];
  // Squad list: tutte le competizioni; quelle senza grafica propria usano quella delle amichevoli.
  if (kind === 'squad') return [['ita.1','Serie A'],['ita.coppa_italia','Coppa Italia'],['ita.super_cup','Supercoppa Italiana'],
    ...COMPETITIONS_UEFA,['uefa.super_cup','Supercoppa UEFA'],['fifa.cwc','Mondiale per Club'], ...friendly];
  const italy = [['ita.1','Serie A'],['ita.coppa_italia','Coppa Italia'],['ita.super_cup','Supercoppa Italiana']];
  return [...italy, ...COMPETITIONS_UEFA, ['uefa.super_cup','Supercoppa UEFA'], ['fifa.cwc','Mondiale per Club'], ...friendly];
}
// Fasi con foto caricata (sfondo + persona), prima prese dalla pagina 1 Canva.
const PHOTO_PHASES = new Set(['half','end_of_90','full']);
const PHASES = [['kick','KICK OFF'],['half','HALF TIME'],['second','2ND HALF'],['end_of_90',"END OF 90'"],['full','FULL TIME']];
const PHASE_TEXT = {
  second:{title:'Risultato all’intervallo',lead:'Inserisci i gol di entrambe le squadre a fine primo tempo.'},
  half:{title:'Risultato all’intervallo',lead:'Inserisci i gol di entrambe le squadre a fine primo tempo.'},
  end_of_90:{title:'Risultato dopo i 90’',lead:'Inserisci i gol di entrambe le squadre al 90’.'},
  full:{title:'Risultato finale',lead:'Inserisci i gol di entrambe le squadre. Spunta “Supplementari” se si sono giocati, “Rigori” se è finita ai rigori.'}
};
const SIDES = [['home','In casa'],['away','In trasferta']];
const KITS = [['home','Home'],['away','Away'],['third','Third']];
// Colori della competizione (UCL / UEL / Conference) per Matchday, Starting XI e
// Probabile XI: con una partita di quella coppa si mettono da soli, la maglia non si chiede.
// Amichevoli: tema grigio e argento, come quello di una coppa.
const UEFA_THEMES = {ucl:'Champions League', uel:'Europa League', conference:'Conference League',
  coppa:'Coppa Italia', supercoppa:'Supercoppa Italiana', usc:'Supercoppa UEFA', cwc:'Mondiale per Club', friendly:'Amichevole'};
// Citazioni dei post social: stesse schermate (link, foto, testo, editor).
const isQuoteKind = k => k === 'igq' || k === 'xq' || k === 'thq';
const isFriendly = () => String(competition || '').includes('friendly');
const uefaTheme = c => {
  c = String(c || '').toLowerCase();
  if (c.includes('friendly')) return 'friendly';
  if (c === 'uefa.super_cup') return 'usc';
  if (c === 'fifa.cwc') return 'cwc';
  if (c === 'ita.super_cup') return 'supercoppa';
  if (c === 'ita.coppa_italia') return 'coppa';
  if (c.includes('conf')) return 'conference';
  if (c.includes('champions')) return 'ucl';
  return c.startsWith('uefa.europa') ? 'uel' : '';   // anche i preliminari
};
const uefaAuto = () => ['md','xi','pxi'].includes(kind) ? uefaTheme(competition) : '';
// Probabile XI a tema UEFA: il passo "Maglia" resta, ma solo per le foto dei giocatori.
let shirt = '';
// Amichevole: niente foto dei giocatori, quindi nessuna maglia da scegliere.
const needsShirt = () => kind === 'pxi' && !!UEFA_THEMES[kit] && kit !== 'friendly';
const JR_COLORS = [['black','Nero'],['white','Bianco'],['gold','Oro']];
const TABLE_COMPS = [['SA','Serie A'],['CI','Coppa Italia'],['UCL','Champions League'],['UEL','Europa League'],['UECL','Conference League']];
// Serie A: solo classifica. Coppa Italia: solo tabellone. Coppe europee: si sceglie.
// Classifica e tabellone della Coppa Italia: il post è un album con i risultati della giornata.
const TABLE_VIEWS = [['table','Classifica'],['bracket','Tabellone']];
// Serie A: classifica (con tutti i risultati), personalizzata (solo i risultati delle partite scelte)
// o matchweek (le partite della prossima giornata, post e storia).
const SA_VIEWS = [['table','Classifica'],['custom','Personalizzata'],['matchweek','Matchweek']];
const tableViews = () => tableComp === 'SA' ? SA_VIEWS : TABLE_VIEWS;
const tableCustom = () => tableComp === 'SA' && tableView === 'custom';
const tableViewOf = () => tableComp === 'CI' ? 'bracket' : tableCustom() ? 'results' : tableView;
const tableWithResults = () => tableViewOf() === 'table';     // tabellone (anche Coppa Italia): una foto sola, niente cursore
const IQ_MODES = [['post','Post'],['story','Storia'],['comment','Commento']];
const JR_STYLES = [['classic','Classica'],['blur','Sfocata'],['collage','Collage'],['title','Titolo']];
// Formati della Classica: larghezza fissa 1080, cambia l'altezza (come graphics/photo_jr.py RATIOS).
// Il logo JR resta in alto a destra, alla stessa distanza dai bordi e della stessa misura del 3:4.
const JR_RATIOS = [['3:4','3:4'],['4:5','4:5'],['1:1','1:1'],['9:16','9:16'],['16:9','16:9'],['4:3','4:3'],['3:2','3:2']];
const ratioDims = r => { const [w,h] = (/^\d+:\d+$/.test(String(r)) ? String(r) : '3:4').split(':').map(Number); return [1080, 1080 * h / w]; };
const CAL_MONTHS = ['Gennaio','Febbraio','Marzo','Aprile','Maggio','Giugno','Luglio','Agosto','Settembre','Ottobre','Novembre','Dicembre'];
const CAL_MAX = 14;
let PXI_MODULES = [["4-2-3-1", "4-2-3-1"], ["4-3-3", "4-3-3"], ["4-4-2", "4-4-2"], ["4-3-1-2", "4-3-1-2"], ["4-2-2-2", "4-2-2-2"], ["4-3-2-1", "4-3-2-1"], ["4-1-2-1-2", "4-1-2-1-2"], ["3-4-2-1", "3-4-2-1"], ["3-4-1-2", "3-4-1-2"], ["3-5-2", "3-5-2"], ["3-5-1-1", "3-5-1-1"], ["3-4-3", "3-4-3"], ["5-4-1", "5-4-1"]];
let PXI_ROLES = {"4-2-3-1": ["POR", "TS", "DC", "DC", "TD", "CDC", "CDC", "AS", "COC", "AD", "ATT"], "4-3-3": ["POR", "TS", "DC", "DC", "TD", "CC", "CC", "CC", "AS", "ATT", "AD"], "4-4-2": ["POR", "TS", "DC", "DC", "TD", "ES", "CC", "CC", "ED", "ATT", "ATT"], "4-3-1-2": ["POR", "TS", "DC", "DC", "TD", "CC", "CC", "CC", "TRQ", "ATT", "ATT"], "4-2-2-2": ["POR", "TS", "DC", "DC", "TD", "CDC", "CDC", "AS", "AD", "ATT", "ATT"], "4-3-2-1": ["POR", "TS", "DC", "DC", "TD", "CC", "CC", "CC", "TRQ", "TRQ", "ATT"], "4-1-2-1-2": ["POR", "TS", "DC", "DC", "TD", "CDC", "CC", "CC", "COC", "ATT", "ATT"], "3-4-2-1": ["POR", "DC", "DC", "DC", "ES", "CC", "CC", "ED", "TRQ", "TRQ", "ATT"], "3-4-1-2": ["POR", "DC", "DC", "DC", "ES", "CC", "CC", "ED", "TRQ", "ATT", "ATT"], "3-5-2": ["POR", "DC", "DC", "DC", "ES", "CC", "CDC", "CC", "ED", "ATT", "ATT"], "3-5-1-1": ["POR", "DC", "DC", "DC", "ES", "CC", "CDC", "CC", "ED", "TRQ", "ATT"], "3-4-3": ["POR", "DC", "DC", "DC", "ES", "CC", "CC", "ED", "AS", "ATT", "AD"], "5-4-1": ["POR", "TS", "DC", "DC", "DC", "TD", "ES", "CC", "CC", "ED", "ATT"]};
// Pose di Gol e Parata: le due base più le esultanze (livescore/graphics/goal.py POSES).
const POSES = [['arms_crossed','Braccia incrociate'],['pointing','Indica'],['scream','Urlo'],['point_sky','Dito al cielo'],['kiss_crest','Bacio allo stemma'],['shush','Shh']];
// Solo le pose che esistono per il giocatore scelto con quella maglia (catalogo del workflow).
// Senza l'elenco (catalogo di riserva da GitHub) restano tutte: il servizio avvisa se ne manca una.
function posesForPlayer() {
  const byKit = selectedPlayer && selectedPlayer.poses;
  const have = byKit && byKit[kit];
  return Array.isArray(have) && have.length ? POSES.filter(([v]) => have.includes(v)) : POSES;
}
const MOMENTS = [['HT','HALF TIME'],['2H_END',"END OF 90'"],['FT','FULL TIME']];
const STATS = [
  'POSSESSO','xG','TIRI','TIRI IN PORTA','CORNER','FALLI',
  'FUORIGIOCO','AMMONITI','ESPULSI','PARATE','PRECISIONE PASSAGGI','PASSAGGI'
];
// Tipo di dato di ogni voce -> placeholder semi-trasparenti [casa, trasferta]
const STAT_PLACEHOLDERS = {pct:['58%','42%'], dec:['1.42','0.87'], int:['7','4']};
const STAT_TYPES = {'POSSESSO':'pct','PRECISIONE PASSAGGI':'pct','xG':'dec'};

const STEP_NAMES = {
  home:'Home',
  competition:'Competizione', side:'Campo', opponent:'Avversario', kit:'Maglia',
  player:'Giocatore', minute:'Risultato e minuto', pose:'Posa', score:'Risultato',
  iqcshot:'Commento', iqcedit:'Testo del commento',
  natkind:'Grafica', natxi:'Formazione', natopp:'Avversaria', natplayer:'Giocatore', goaltype:'Tipo di gol',
  phase:'Fase', subout:'Escono', subin:'Entrano', submin:'Minuto', moment:'Momento', stats:'Statistiche', squad:'Convocati', mdpick:'Partita', lineup:'Formazione', photo:'Foto', mdplayer:'Giocatore', match:'Partita', jrcolor:'Colore JR', jrtitle:'Titolo', module:'Modulo', xi11:'Giocatori', calmonth:'Mese', calrows:'Partite', tablecomp:'Competizione', tableview:'Grafica', tablematch:'Partite', convlist:'Giocatori', phasephoto:'Foto', jrstyle:'Stile', jrratio:'Formato', jrphotos:'Foto', jrbg:'Sfondo', jrblur:'Posizione', jrlayout:'Layout', igcontent:'Contenuto', rincontent:'Rinnovo', bdplayer:'Giocatore', bdphoto:'Foto', bdinfo:'Dati', bdpos:'Posizione', bdmode:'Tipo', bdoname:'Nome', motminfo:'Dati', potminfo:'Dati', afinfo:'Dati', fredit:'Editor', awkind:'Grafica', awplayer:'Giocatore', bdophoto:'Foto', sentlist:'Ultimi invii', sentitem:'Grafica', igsent:'Foto', igtg:'Notizia', igphr:'Frasi', iqmode:'Tipo', iqurl:'Link', iqpick:'Foto', iqshot:'Screenshot', iqtext:'Testo', dichtext:'Testo', dichout:'Notizia'
};

const $ = id => document.getElementById(id);
