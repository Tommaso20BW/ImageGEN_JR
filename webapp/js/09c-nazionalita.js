/* ---------- Nazionalità per il testo ----------
   Casella facoltativa in Compleanno (rosa ed ex bianconero), Here we go e Rinnovi: la bandiera del
   testo è quella scelta qui. Vuota: la nazionale la trova il servizio (Wikidata), come prima.
   Elenco = data/convocati/nazioni.json (codice bandiera, nome in italiano, varianti). */
const NAT_LIST = [["al", "Albania"],["dz", "Algeria"],["ad", "Andorra"],["ao", "Angola"],["sa", "Arabia Saudita"],["ar", "Argentina"],["am", "Armenia"],["au", "Australia"],["at", "Austria"],["az", "Azerbaigian", "Azerbaijan"],["bh", "Bahrein", "Bahrain"],["be", "Belgio"],["bj", "Benin"],["by", "Bielorussia"],["bo", "Bolivia"],["ba", "Bosnia ed Erzegovina", "Bosnia-Erzegovina", "Bosnia Erzegovina", "Bosnia"],["bw", "Botswana"],["br", "Brasile"],["bg", "Bulgaria"],["bf", "Burkina Faso"],["bi", "Burundi"],["cm", "Camerun"],["ca", "Canada"],["cv", "Capo Verde"],["cl", "Cile"],["cn", "Cina"],["cy", "Cipro"],["co", "Colombia"],["km", "Comore"],["cg", "Congo"],["kp", "Corea del Nord"],["kr", "Corea del Sud", "Corea"],["ci", "Costa d'Avorio", "Costa d’Avorio"],["cr", "Costa Rica"],["hr", "Croazia"],["cw", "Curaçao", "Curacao"],["dk", "Danimarca"],["ec", "Ecuador"],["eg", "Egitto"],["sv", "El Salvador"],["ae", "Emirati Arabi Uniti", "Emirati Arabi"],["ee", "Estonia"],["et", "Etiopia"],["ph", "Filippine"],["fi", "Finlandia"],["fr", "Francia"],["ga", "Gabon"],["gb-wls", "Galles", "Wales"],["gm", "Gambia"],["ge", "Georgia"],["de", "Germania"],["gh", "Ghana"],["jm", "Giamaica"],["jp", "Giappone"],["gi", "Gibilterra"],["jo", "Giordania"],["gr", "Grecia"],["gp", "Guadalupa"],["gt", "Guatemala"],["gn", "Guinea"],["gw", "Guinea-Bissau", "Guinea Bissau"],["gq", "Guinea Equatoriale"],["ht", "Haiti"],["hn", "Honduras"],["in", "India"],["id", "Indonesia"],["gb-eng", "Inghilterra", "England"],["ir", "Iran"],["iq", "Iraq"],["ie", "Irlanda", "Repubblica d'Irlanda", "Eire"],["gb-nir", "Irlanda del Nord", "Northern Ireland"],["is", "Islanda"],["fo", "Isole Fær Øer", "Isole Faroe", "Far Oer"],["il", "Israele"],["it", "Italia"],["kz", "Kazakistan"],["ke", "Kenya"],["xk", "Kosovo"],["kw", "Kuwait"],["lv", "Lettonia"],["lb", "Libano"],["lr", "Liberia"],["ly", "Libia"],["li", "Liechtenstein"],["lt", "Lituania"],["lu", "Lussemburgo"],["mk", "Macedonia del Nord", "Macedonia"],["mg", "Madagascar"],["mw", "Malawi"],["my", "Malesia"],["ml", "Mali"],["mt", "Malta"],["ma", "Marocco"],["mq", "Martinica"],["mr", "Mauritania"],["mx", "Messico"],["md", "Moldavia"],["me", "Montenegro"],["mz", "Mozambico"],["na", "Namibia"],["ne", "Niger"],["ng", "Nigeria"],["no", "Norvegia"],["nz", "Nuova Zelanda"],["nl", "Olanda", "Paesi Bassi", "Netherlands", "Holland"],["om", "Oman"],["ps", "Palestina"],["pa", "Panama"],["py", "Paraguay"],["pe", "Perù", "Peru"],["pl", "Polonia"],["pt", "Portogallo"],["qa", "Qatar"],["cd", "RD Congo", "Repubblica Democratica del Congo", "Congo DR"],["cz", "Repubblica Ceca", "Cechia", "Rep. Ceca", "Czech Republic", "Czechia"],["ro", "Romania"],["rw", "Ruanda"],["ru", "Russia"],["sm", "San Marino"],["gb-sct", "Scozia", "Scotland"],["sn", "Senegal"],["rs", "Serbia"],["sl", "Sierra Leone"],["sy", "Siria"],["sk", "Slovacchia"],["si", "Slovenia"],["es", "Spagna"],["us", "Stati Uniti", "USA", "Stati Uniti d'America"],["za", "Sudafrica"],["sd", "Sudan"],["sr", "Suriname"],["se", "Svezia"],["ch", "Svizzera"],["tz", "Tanzania"],["th", "Thailandia"],["tg", "Togo"],["tt", "Trinidad e Tobago"],["tn", "Tunisia"],["tr", "Turchia", "Türkiye", "Turkiye"],["ua", "Ucraina"],["ug", "Uganda"],["hu", "Ungheria"],["uy", "Uruguay"],["uz", "Uzbekistan"],["ve", "Venezuela"],["vn", "Vietnam"],["zm", "Zambia"],["zw", "Zimbabwe"]];
const NAT_FIELDS = ['bdNation','bdoNation','afNation','rinNation'];
const natKey = s => String(s || '').normalize('NFKD').replace(/[^a-zA-Z0-9]/g,'').toLowerCase();
// Bandiera emoji dal codice (it, gb-eng); '' se non c'è.
function natFlag(code) {
  code = String(code || '').toLowerCase();
  if (/^[a-z]{2}$/.test(code)) return [...code].map(c => String.fromCodePoint(0x1F1E6 + c.charCodeAt(0) - 97)).join('');
  if (/^gb-(eng|sct|wls)$/.test(code)) return String.fromCodePoint(0x1F3F4, ...[...('gb' + code.slice(3))].map(c => 0xE0000 + c.charCodeAt(0)), 0xE007F);
  return '';
}
const natFind = v => { const k = natKey(v); return k ? NAT_LIST.find(r => r.slice(1).some(n => natKey(n) === k)) || null : null; };
// Per il payload: {nation:'Argentina'} se scritta, niente se vuota. Nazione sconosciuta: errore.
function natPayload(id) {
  const v = $(id).value.trim();
  if (!v) return {};
  const hit = natFind(v);
  if (!hit) throw new Error(`Nazione non riconosciuta: «${v}». Sceglila dall'elenco.`);
  return {nation:hit[1]};
}
function natCheck(id) {
  try { natPayload(id); return true; } catch (err) { showError(err.message); return false; }
}
function natShow(id) {
  const hit = natFind($(id).value), tag = $(id + 'Flag');
  if (tag) tag.textContent = hit ? natFlag(hit[0]) : '';
}
function natReset() { NAT_FIELDS.forEach(id => { $(id).value = ''; natShow(id); }); }
function initNations() {
  const dl = $('natList');
  NAT_LIST.forEach(r => { const o = document.createElement('option'); o.value = r[1]; dl.appendChild(o); });
  NAT_FIELDS.forEach(id => {
    $(id).addEventListener('input',() => { natShow(id); renderSteps(); });
    // uscendo dalla casella il nome si scrive bene (argentina, Bosnia -> Argentina, Bosnia ed Erzegovina)
    $(id).addEventListener('change',() => { const hit = natFind($(id).value); if (hit) { $(id).value = hit[1]; renderSteps(); } });
  });
}
initNations();
