'use strict';
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const nt = s => `<span data-nt>${esc(s)}</span>`;           // texte saisi : jamais traduit
const dt = m => (m / 1000).toFixed(3).replace('.', ',') + ' DT';
const toMillimes = v => Math.round(parseFloat(String(v).replace(',', '.')) * 1000);
const num = n => String(Math.round(n * 1000) / 1000).replace('.', ',');
const val = id => ($('#' + id) || {}).value || '';
const tr = s => I18N.tr(s);
const localDate = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };

let token = localStorage.getItem('rv_token');
let user = JSON.parse(localStorage.getItem('rv_user') || 'null');
let cur = 'dash', draft = {table: '', items: {}}, chat = [], authMode = 'login', ws = null;
let D = {tables: [], dishes: [], ings: [], orders: [], dash: null, users: [], resa: [], customers: [], forecast: null,
  occ: null, org: null, devices: [], ov: null, resaDate: '', custQ: '', newKey: ''};

function toast(t) {
  const e = $('#toast'); e.textContent = tr(t); e.className = 's';
  clearTimeout(toast.t); toast.t = setTimeout(() => e.className = '', 3500);
}

async function api(path, opt = {}) {
  const r = await fetch('/api' + path, {
    method: opt.method || 'GET',
    headers: {'Content-Type': 'application/json', ...(token ? {Authorization: 'Bearer ' + token} : {})},
    body: opt.body ? JSON.stringify(opt.body) : undefined,
  });
  if (r.status === 401 && token && !path.startsWith('/auth/login')) { logout(); throw new Error('Session expirée'); }
  const text = await r.text();
  let j = null; try { j = text ? JSON.parse(text) : null; } catch (e) { j = text; }
  if (!r.ok) {
    const d = j && j.detail;
    throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map(x => x.msg).join(', ') : 'Erreur ' + r.status);
  }
  return j;
}
const act = async (fn, ok) => { try { await fn(); if (ok) toast(ok); await refresh(true); } catch (e) { toast(e.message); } };

function setSession(s) {
  token = s.access_token; user = s.user;
  localStorage.setItem('rv_token', token); localStorage.setItem('rv_user', JSON.stringify(user));
}
function closeWS() { if (ws) { ws.onclose = null; ws.close(); ws = null; } }
function logout() {
  token = null; user = null; localStorage.removeItem('rv_token'); localStorage.removeItem('rv_user'); closeWS(); render();
}
async function afterSession() {
  user = {...user, ...(await api('/auth/me'))}; localStorage.setItem('rv_user', JSON.stringify(user));
  closeWS(); connectWS(); await loadData(); render();
}
function connectWS() {
  if (!token) return;
  ws = new WebSocket((location.protocol === 'https:' ? 'wss' : 'ws') + '://' + location.host + '/ws?token=' + token);
  ws.onmessage = () => refresh();
  ws.onclose = () => { if (token) setTimeout(connectWS, 3000); };
}

const isAdmin = () => user && (user.role === 'manager' || user.role === 'owner');
async function loadData() {
  const safe = p => api(p).catch(() => null);
  const [tables, dishes, ings, orders, dash, resa, customers, forecast, occ, org, users, devices, ov] = await Promise.all([
    safe('/tables'), safe('/dishes'), safe('/ingredients'), safe('/orders?active=true'), safe('/dashboard?days=1'),
    safe('/reservations?date=' + (D.resaDate || localDate())),
    safe('/customers' + (D.custQ ? '?q=' + encodeURIComponent(D.custQ) : '')),
    safe('/forecast'), safe('/vision/occupancy'), safe('/organization'),
    isAdmin() ? safe('/users') : null, isAdmin() ? safe('/vision/devices') : null,
    user.role === 'owner' ? safe('/organization/overview') : null]);
  Object.assign(D, {tables: tables || [], dishes: dishes || [], ings: ings || [], orders: orders || [], dash,
    resa: resa || [], customers: customers || [], forecast, occ, org, users: users || [], devices: devices || [], ov});
}
async function refresh(force) {
  if (!token) return;
  const a = document.activeElement;
  if (!force && a && /INPUT|SELECT|TEXTAREA/.test(a.tagName)) return;
  await loadData(); render();
}

const TABS = [['dash', 'Tableau de bord'], ['salle', 'Salle'], ['cmd', 'Commande'], ['cuis', 'Cuisine'], ['resa', 'Réservations'],
  ['clients', 'Fidélité'], ['stock', 'Stock'], ['plats', 'Plats'], ['prev', 'Prévisions'], ['cam', 'Caméra'], ['ia', 'Assistant'],
  ['sites', 'Sites'], ['equipe', 'Équipe']];

function render() {
  const out = !token;
  $('#logout').hidden = out;
  $('#logout').textContent = tr('Se déconnecter');
  $('#who').innerHTML = out ? esc(tr('Gestion intelligente de restaurant'))
    : `${nt(user.restaurant_name || '')} · ${nt(user.name)} · <span data-nt>${esc(user.role)}</span>`;
  $('#tabs').innerHTML = out ? '' : TABS.filter(t => !['equipe', 'sites'].includes(t[0]) || isAdmin())
    .map(t => `<button data-v="${t[0]}" class="${t[0] === cur ? 'on' : ''}">${t[1]}</button>`).join('');
  $('#v').innerHTML = out ? authView() : VIEWS[cur]();
  if (!out && cur === 'ia') drawChat();
  I18N.walk($('#tabs')); I18N.walk($('#v'));
}

function authView() {
  const reg = authMode === 'register';
  return `<div class="card auth"><h2>${reg ? 'Créer votre restaurant' : 'Connexion'}</h2><div class="form">
    ${reg ? '<label for="a_r">Nom du restaurant</label><input id="a_r"><label for="a_n">Votre nom</label><input id="a_n">' : ''}
    <label for="a_e">E-mail</label><input id="a_e" type="email" autocomplete="username">
    <label for="a_p">Mot de passe</label><input id="a_p" type="password" autocomplete="${reg ? 'new-password' : 'current-password'}">
    <button class="pri" id="a_go">${reg ? 'Créer le compte' : 'Se connecter'}</button>
    <button id="a_sw">${reg ? 'J’ai déjà un compte' : 'Créer un restaurant'}</button>
    ${reg ? '' : '<p class="sub">Démo : <span data-nt>demo@restovision.tn / demo1234</span></p>'}</div></div>`;
}

const STATUS_FR = {recue: 'Reçues', preparation: 'En préparation', prete: 'Prêtes', servie: 'À encaisser'};
const RES_FR = {confirmee: 'Confirmée', arrivee: 'Arrivée', annulee: 'Annulée', no_show: 'Absente', terminee: 'Terminée'};
const SUG = {
  fr: ['Quel est le chiffre d’affaires ?', 'Quels sont les plats les plus vendus ?', 'Quel plat a la meilleure marge ?', 'Que dois-je réapprovisionner ?', 'Y a-t-il du retard en cuisine ?', 'Que prévoir demain ?'],
  ar: ['ما هي المبيعات اليوم؟', 'ما هي الأطباق الأكثر مبيعًا؟', 'أي طبق له أفضل هامش؟', 'ما الذي يجب أن أشتريه من المخزون؟', 'هل هناك تأخير في المطبخ؟', 'ما توقعات الغد؟'],
};
const bars = (arr, unit = '') => { const mx = Math.max(1, ...arr); return `<div class="bars" dir="ltr">${arr.map((v, i) => `<i style="height:${v / mx * 100}%" title="${i}h : ${v}${unit}"></i>`).join('')}</div><div class="axis" dir="ltr"><span>0h</span><span>12h</span><span>23h</span></div>`; };

const VIEWS = {
  dash() {
    const s = D.dash;
    if (!s) return '<div class="card"><p class="empty">Le tableau de bord est réservé au gérant et à la caisse.</p></div>';
    const mx = s.top_dishes.length ? s.top_dishes[0].quantity : 1;
    return `<div class="grid kpis">
      <div class="card kpi"><b>${dt(s.revenue)}</b><span>Chiffre d’affaires du jour</span></div>
      <div class="card kpi"><b>${dt(s.gross_margin)}</b><span>Marge brute</span></div>
      <div class="card kpi"><b>${s.orders_count}</b><span>Commandes</span></div>
      <div class="card kpi"><b>${s.tables_occupied} / ${s.tables_total}</b><span>Tables occupées</span></div></div>
      <div class="grid two" style="margin-top:12px"><div class="card"><h2>Plats les plus vendus</h2>${s.top_dishes.length ?
        s.top_dishes.map(x => `<div style="margin-bottom:10px"><div class="row" style="border:0;padding:0">${nt(x.name)}<b>${x.quantity}</b></div><div class="bar"><i style="width:${x.quantity / mx * 100}%"></i></div></div>`).join('')
        : '<p class="empty">Aucune vente aujourd’hui.</p>'}</div>
      <div class="card"><h2>Alertes</h2>${s.low_stock.map(i => `<div class="row">${nt(i.name)}<span class="tag r">${num(i.stock)} ${nt(i.unit)}</span></div>`).join('')}
        ${s.late_orders.map(o => `<div class="row"><span>Commande #${o.id} · table ${o.table_number}</span><span class="tag w">${o.waiting_minutes} min</span></div>`).join('')}
        ${s.low_stock.length + s.late_orders.length ? '' : '<p class="empty">Aucune alerte.</p>'}</div></div>`;
  },
  salle() {
    const L = {libre: 'Libre', occupee: 'Occupée', a_nettoyer: 'À nettoyer', reservee: 'Réservée'};
    const people = t => { const o = D.occ && D.occ.tables.find(x => x.table_id === t.id); return o && o.people != null ? ` · ${o.people} pers.` : ''; };
    return `<div class="card"><h2>Plan de salle</h2><p class="sub" style="margin-bottom:12px">Table libre : installer les clients. Occupée : prendre la commande. À nettoyer : libérer.</p>
      <div class="floor">${D.tables.map(t => `<button class="tb ${t.status}" data-t="${t.id}" aria-label="Table ${t.number}, ${L[t.status]}">T${t.number}<small>${t.capacity} pl. · ${L[t.status]}${people(t)}</small></button>`).join('') || '<p class="empty">Aucune table.</p>'}</div>
      ${isAdmin() ? `<div class="form"><h3>Ajouter une table</h3><div class="ask"><input id="t_n" type="number" min="1" placeholder="Numéro"><input id="t_c" type="number" min="1" placeholder="Places"><button id="t_add">Ajouter</button></div>
        <div class="chips">${D.tables.map(t => `<button data-qr="${t.id}">QR table ${t.number}</button>`).join('')}</div></div>` : ''}</div>`;
  },
  cmd() {
    const total = Object.keys(draft.items).reduce((a, k) => a + (D.dishes.find(d => d.id == k) || {price: 0}).price * draft.items[k], 0);
    const opts = D.tables.filter(t => t.status !== 'a_nettoyer').map(t => `<option value="${t.id}" ${draft.table == t.id ? 'selected' : ''}>Table ${t.number}</option>`).join('');
    return `<div class="grid two"><div class="card"><h2>Menu</h2>${D.dishes.filter(d => d.available).map(d => `<div class="row"><div>${nt(d.name)}<br><span class="sub">${dt(d.price)}</span></div>
      <div class="qty"><button data-m="${d.id}" aria-label="Retirer">−</button><b>${draft.items[d.id] || 0}</b><button data-p="${d.id}" aria-label="Ajouter">+</button></div></div>`).join('') || '<p class="empty">Aucun plat. Créez-en dans l’onglet Plats.</p>'}</div>
      <div class="card"><h2>Nouvelle commande</h2><label class="sub" for="tsel">Table</label><br><select id="tsel"><option value="">Choisir une table</option>${opts}</select>
      <p style="margin:14px 0"><b>Total : ${dt(total)}</b></p><button class="pri" id="send">Envoyer en cuisine</button></div></div>`;
  },
  cuis() {
    const next = {recue: ['preparation', 'Commencer'], preparation: ['prete', 'Prête'], prete: ['servie', 'Servie']};
    const payForm = `<div class="form" style="margin-bottom:8px"><label for="pay_c">Client fidélité</label><select id="pay_c"><option value="">Sans client</option>${D.customers.map(c => `<option data-nt value="${c.id}">${esc(c.name)} · ${c.points}</option>`).join('')}</select>
      <input id="pay_pts" type="number" min="0" placeholder="Points à utiliser"></div>`;
    return `<div class="grid cols">${Object.keys(STATUS_FR).map(st => {
      const L = D.orders.filter(o => o.status === st).reverse();
      return `<div class="card"><h2>${STATUS_FR[st]} (${L.length})</h2>${st === 'servie' && L.length ? payForm : ''}${L.map(o => `<div class="row" style="align-items:flex-start"><div><b>#${o.id} · Table ${o.table_number}</b>${o.late ? ' <span class="tag r">retard</span>' : ''}<br>
        <span class="sub">${o.items.map(i => i.quantity + ' × ' + nt(i.dish_name)).join(', ')}<br>${dt(o.total)}</span></div>
        <div class="qty">${next[st] ? `<button data-o="${o.id}" data-s="${next[st][0]}">${next[st][1]}</button>` : `<button data-pay="${o.id}" data-method="cash">Espèces</button><button data-pay="${o.id}" data-method="card">Carte</button>`}
        ${st === 'recue' ? `<button data-o="${o.id}" data-s="annulee" aria-label="Annuler">✕</button>` : ''}</div></div>`).join('') || '<p class="empty">Aucune commande.</p>'}</div>`;
    }).join('')}</div>`;
  },
  resa() {
    return `<div class="grid two"><div class="card"><h2>Réservations</h2><label class="sub" for="r_date">Date</label><br><input id="r_date" type="date" value="${D.resaDate || localDate()}">
      <div style="margin-top:10px">${D.resa.map(r => `<div class="row" style="align-items:flex-start"><div><b>${r.starts_at.slice(11, 16)}</b> · ${nt(r.customer_name)}<br>
        <span class="sub">${r.party_size} pers. · Table ${r.table_number ?? '-'} · ${nt(r.phone)}</span><br><span class="tag ${r.status === 'confirmee' ? '' : r.status === 'arrivee' ? 'g' : 'w'}">${RES_FR[r.status]}</span></div>
        ${r.status === 'confirmee' ? `<div class="qty"><button data-rs="${r.id}" data-st="arrivee">Arrivé</button><button data-rs="${r.id}" data-st="no_show">Absent</button><button data-rs="${r.id}" data-st="annulee" aria-label="Annuler">✕</button></div>` : ''}</div>`).join('') || '<p class="empty">Aucune réservation ce jour.</p>'}</div></div>
      <div class="card"><h2>Nouvelle réservation</h2><div class="form"><input id="r_n" placeholder="Nom du client"><input id="r_p" type="tel" placeholder="Téléphone">
      <input id="r_s" type="number" min="1" placeholder="Personnes"><input id="r_dt" type="datetime-local"><button class="pri" id="r_add">Réserver</button></div></div></div>`;
  },
  clients() {
    return `<div class="grid two"><div class="card"><h2>Programme de fidélité</h2><p class="sub">1 point par DT dépensé, 100 points = 5 DT de réduction.</p>
      <div class="ask" style="margin:10px 0"><input id="c_q" placeholder="Rechercher (nom ou téléphone)" value="${esc(D.custQ)}"><button id="c_search">Chercher</button></div>
      ${D.customers.map(c => `<div class="row"><div>${nt(c.name)}<br><span class="sub">${nt(c.phone)} · ${c.visits} visites</span></div><div class="qty"><span class="tag g">${c.points} points</span>${isAdmin() ? `<button data-cdel="${c.id}" aria-label="Effacer">Effacer</button>` : ''}</div></div>`).join('') || '<p class="empty">Aucun client.</p>'}</div>
      <div class="card"><h2>Nouveau client</h2><div class="form"><input id="c_n" placeholder="Nom"><input id="c_ph" type="tel" placeholder="Téléphone">
      <label><input id="c_ok" type="checkbox"> Le client accepte l’enregistrement de ses données</label><button class="pri" id="c_add">Ajouter</button></div></div></div>`;
  },
  stock() {
    return `<div class="grid two"><div class="card"><h2>Stock</h2>${D.ings.map(i => `<div class="row"><div style="flex:1"><div class="row" style="border:0;padding:0">${nt(i.name)}<span>${num(i.stock)} ${nt(i.unit)}</span></div>
      <div class="bar"><i class="${i.low ? 'lo' : ''}" style="width:${Math.min(100, i.stock / ((i.alert_threshold || 1) * 4) * 100)}%"></i></div></div><button data-buy="${i.id}">Achat</button></div>`).join('') || '<p class="empty">Aucun ingrédient.</p>'}
      <div class="form"><h3>Nouvel ingrédient</h3><input id="i_n" placeholder="Nom"><div class="ask"><input id="i_u" placeholder="Unité (kg)"><input id="i_s" type="number" min="0" step="any" placeholder="Stock initial"></div>
      <div class="ask"><input id="i_t" type="number" min="0" step="any" placeholder="Seuil"><input id="i_c" type="number" min="0" step="any" placeholder="Coût/unité (DT)"></div><button id="i_add">Ajouter</button></div></div>
      <div class="card"><h2>Coût et marge par plat</h2><div class="tw"><table><tr><th>Plat</th><th>Prix</th><th>Coût</th><th>Marge</th></tr>${D.dishes.map(d => `<tr><td>${nt(d.name)}</td><td>${dt(d.price)}</td><td>${dt(d.cost)}</td><td><span class="tag ${d.margin_pct >= 65 ? 'g' : d.margin_pct >= 50 ? '' : 'w'}">${Math.round(d.margin_pct)} %</span></td></tr>`).join('')}</table></div></div></div>`;
  },
  plats() {
    return `<div class="grid two"><div class="card"><h2>Plats</h2>${D.dishes.map(d => `<div class="row"><div>${nt(d.name)}<br><span class="sub">${dt(d.price)} · marge ${Math.round(d.margin_pct)} %</span></div>
      <button data-av="${d.id}">${d.available ? 'Disponible' : 'Masqué'}</button></div>`).join('') || '<p class="empty">Aucun plat.</p>'}</div>
      <div class="card"><h2>Créer le plat</h2><div class="form"><input id="d_n" placeholder="Nom du plat"><input id="d_p" type="number" min="0" step="any" placeholder="Prix (DT)">
      <h3>Recette (quantité par portion)</h3>${D.ings.map(i => `<div class="row"><label for="r_${i.id}">${nt(i.name)} (${nt(i.unit)})</label><input id="r_${i.id}" data-rec="${i.id}" type="number" min="0" step="any" style="width:90px"></div>`).join('') || '<p class="empty">Ajoutez d’abord des ingrédients.</p>'}
      <button class="pri" id="d_add">Créer le plat</button></div></div></div>`;
  },
  prev() {
    const f = D.forecast;
    if (!f) return '<div class="card"><p class="empty">Les prévisions sont réservées au gérant et à la caisse.</p></div>';
    if (!f.history_days) return '<div class="card"><h2>Prévisions de demain</h2><p class="empty">Pas encore d’historique.</p></div>';
    const tr7 = f.sales_trend_pct;
    return `<div class="grid kpis"><div class="card kpi"><b>${f.expected_orders}</b><span>Commandes attendues</span></div>
      <div class="card kpi"><b>${f.reservations_covers}</b><span>Couverts réservés</span></div>
      <div class="card kpi"><b class="${tr7 == null ? '' : tr7 >= 0 ? 'up' : 'down'}" dir="ltr">${tr7 == null ? '—' : (tr7 > 0 ? '+' : '') + tr7 + ' %'}</b><span>Tendance des ventes (7 j)</span></div>
      <div class="card kpi"><b>${f.confidence}</b><span>Confiance</span></div></div>
      <div class="grid two" style="margin-top:12px"><div class="card"><h2>Commandes par heure</h2>${bars(f.orders_by_hour)}</div>
      <div class="card"><h2>Plats attendus</h2>${f.dishes.slice(0, 6).map(d => `<div class="row">${nt(d.name)}<b>${d.expected_qty}</b></div>`).join('') || '<p class="empty">Pas encore d’historique.</p>'}</div></div>
      <div class="card" style="margin-top:12px"><h2>Ingrédients : autonomie et achats conseillés</h2><div class="tw"><table><tr><th>Ingrédient</th><th>Stock</th><th>Jours restants</th><th>À acheter</th></tr>
      ${f.ingredients.map(i => `<tr><td>${nt(i.name)}</td><td>${num(i.stock)} ${nt(i.unit)}</td><td>${i.days_left == null ? '—' : `<span class="tag ${i.days_left < 2 ? 'r' : i.days_left < 5 ? 'w' : 'g'}">${i.days_left}</span>`}</td><td>${i.suggested_purchase > 0 ? num(i.suggested_purchase) + ' ' + nt(i.unit) : '—'}</td></tr>`).join('')}</table></div>
      <p class="sub" style="margin-top:8px">Estimation simple par moyennes ; elle s’améliore avec l’historique.</p></div>`;
  },
  cam() {
    const o = D.occ;
    if (!o) return '<div class="card"><p class="empty">Aucune donnée.</p></div>';
    return `<div class="grid kpis"><div class="card kpi"><b>${o.people_now}</b><span>Personnes détectées</span></div>
      <div class="card kpi"><b>${o.devices_online} / ${o.devices_total}</b><span>Caméras en ligne</span></div></div>
      <div class="grid two" style="margin-top:12px"><div class="card"><h2>Affluence moyenne par heure (7 j)</h2>${bars(o.avg_people_by_hour)}</div>
      <div class="card"><h2>Tables les plus fréquentées</h2>${o.busiest_tables.map(t => `<div class="row"><span>Table ${t.number}</span><b>${t.avg_people}</b></div>`).join('') || '<p class="empty">Pas encore d’historique.</p>'}</div></div>
      ${isAdmin() ? `<div class="card" style="margin-top:12px"><h2>Appareils caméra</h2><p class="sub">Seuls des comptages sont envoyés, jamais d’images.</p>
      ${D.devices.map(d => `<div class="row">${nt(d.name)}<div class="qty"><span class="tag ${d.online ? 'g' : 'w'}">${d.online ? 'en ligne' : 'hors ligne'}</span><button data-ddel="${d.id}" aria-label="Effacer">Effacer</button></div></div>`).join('') || '<p class="empty">Aucune caméra enregistrée.</p>'}
      ${D.newKey ? `<p style="margin-top:10px"><b>Clé affichée une seule fois :</b><code class="key" data-nt>${esc(D.newKey)}</code></p>` : ''}
      <div class="ask" style="margin-top:10px"><input id="dev_n" placeholder="Nom de la caméra"><button class="pri" id="dev_add">Créer une clé</button></div></div>` : ''}`;
  },
  ia() {
    return `<div class="card"><h2>Assistant du gérant</h2><div class="chips">${SUG[I18N.lang].map(s => `<button data-q="${esc(s)}" data-nt>${esc(s)}</button>`).join('')}</div>
      <div class="log" id="log"><p class="empty">Posez une question sur les ventes, les marges, le stock, la cuisine ou demain.</p></div>
      <div class="ask"><input id="qi" placeholder="Votre question" aria-label="Votre question"><button class="pri" id="qb">Demander</button></div></div>`;
  },
  sites() {
    const g = D.org;
    if (!g || !g.organization) return `<div class="card"><h2>Enseigne</h2><p class="sub">Regrouper vos restaurants dans une enseigne pour les piloter ensemble.</p>${user.role === 'manager'
      ? '<div class="form"><input id="o_n" placeholder="Nom de l’enseigne"><button class="pri" id="o_add">Créer une enseigne</button></div>' : '<p class="empty">Réservé au gérant du restaurant.</p>'}</div>`;
    const ov = D.ov;
    return `<div class="grid two"><div class="card"><h2>Mes sites</h2><p class="sub">${nt(g.organization.name)}</p>${g.branches.map(b => `<div class="row">${nt(b.name)}${b.current ? '<span class="tag g">Site actuel</span>' : `<button data-sw="${b.id}">Aller</button>`}</div>`).join('')}
      ${g.is_owner ? `<div class="form"><h3>Ajouter un site</h3><input id="b_n" placeholder="Nom du site"><label><input id="b_c" type="checkbox" checked> Copier le menu et les recettes</label><button class="pri" id="b_add">Ajouter</button></div>` : ''}</div>
      ${ov ? `<div class="card"><h2>Vue consolidée (aujourd’hui)</h2><div class="tw"><table><tr><th>Site</th><th>Commandes</th><th>Ticket moyen</th><th>Marge brute</th></tr>
      ${ov.branches.map(b => `<tr><td>${nt(b.name)}</td><td>${b.orders_count}</td><td>${dt(b.avg_ticket)}</td><td>${dt(b.gross_margin)}</td></tr>`).join('')}
      <tr><th>Total</th><th>${ov.totals.orders_count}</th><th></th><th>${dt(ov.totals.gross_margin)}</th></tr></table></div><p class="kpi" style="margin-top:8px"><b>${dt(ov.totals.revenue)}</b></p></div>` : ''}</div>`;
  },
  equipe() {
    return `<div class="grid two"><div class="card"><h2>Équipe</h2>${D.users.map(u => `<div class="row"><span>${nt(u.name)}<br><span class="sub">${nt(u.email)}</span></span><span class="tag" data-nt>${u.role}</span></div>`).join('')}</div>
      <div class="card"><h2>Ajouter un employé</h2><div class="form"><input id="u_n" placeholder="Nom"><input id="u_e" type="email" placeholder="E-mail"><input id="u_p" type="password" placeholder="Mot de passe (8 caractères min.)">
      <select id="u_r"><option value="waiter">Serveur</option><option value="cook">Cuisinier</option><option value="cashier">Caissier</option></select><button class="pri" id="u_add">Créer le compte</button></div></div></div>`;
  },
};

function drawChat() {
  const log = $('#log'); if (!log || !chat.length) return;
  log.innerHTML = ''; chat.forEach(m => { const d = document.createElement('div'); d.className = 'm ' + m.r; d.textContent = m.t; log.appendChild(d); });
  log.scrollTop = log.scrollHeight;
}
async function ask(q) {
  q = q.trim(); if (!q) { toast('Saisissez une question.'); return; }
  chat.push({r: 'u', t: q}); drawChat();
  try { chat.push({r: 'a', t: (await api('/assistant', {method: 'POST', body: {question: q, lang: I18N.lang}})).answer}); }
  catch (e) { chat.push({r: 'a', t: tr(e.message)}); }
  render(); const i = $('#qi'); if (i) i.value = '';
}

document.addEventListener('click', async e => {
  const b = e.target.closest('button'); if (!b) return;
  const d = b.dataset, id = b.id;
  if (id === 'lang') { I18N.setLang(I18N.lang === 'ar' ? 'fr' : 'ar'); return render(); }
  if (id === 'logout') return logout();
  if (id === 'a_sw') { authMode = authMode === 'login' ? 'register' : 'login'; return render(); }
  if (id === 'a_go') {
    try {
      const s = authMode === 'register'
        ? await api('/auth/register', {method: 'POST', body: {restaurant_name: val('a_r'), name: val('a_n'), email: val('a_e'), password: val('a_p')}})
        : await api('/auth/login', {method: 'POST', body: {email: val('a_e'), password: val('a_p')}});
      setSession(s); cur = 'dash'; await afterSession();
    } catch (err) { toast(err.message); }
    return;
  }
  if (d.v) { cur = d.v; return render(); }
  if (d.t) {
    const t = D.tables.find(x => x.id == d.t);
    if (t.status === 'occupee') { draft.table = String(t.id); cur = 'cmd'; return render(); }
    return act(() => api(`/tables/${t.id}/status`, {method: 'PATCH', body: {status: t.status === 'libre' ? 'occupee' : 'libre'}}));
  }
  if (id === 't_add') return act(() => api('/tables', {method: 'POST', body: {number: +val('t_n'), capacity: +val('t_c') || 2}}), 'Table ajoutée.');
  if (d.qr) {
    try {
      const r = await fetch('/api/tables/' + d.qr + '/qr', {headers: {Authorization: 'Bearer ' + token}});
      if (!r.ok) throw new Error('QR indisponible');
      window.open(URL.createObjectURL(new Blob([await r.text()], {type: 'image/svg+xml'})));
    } catch (err) { toast(err.message); }
    return;
  }
  if (d.p || d.m) {
    const k = d.p || d.m; draft.table = val('tsel');
    draft.items[k] = Math.max(0, (draft.items[k] || 0) + (d.p ? 1 : -1)); if (!draft.items[k]) delete draft.items[k];
    return render();
  }
  if (id === 'send') {
    const items = Object.keys(draft.items).map(k => ({dish_id: +k, quantity: draft.items[k]}));
    if (!val('tsel')) return toast('Choisissez une table.');
    if (!items.length) return toast('Ajoutez au moins un plat.');
    return act(async () => { await api('/orders', {method: 'POST', body: {table_id: +val('tsel'), items}}); draft = {table: '', items: {}}; cur = 'cuis'; }, 'Commande envoyée en cuisine.');
  }
  if (d.o) return act(() => api(`/orders/${d.o}/status`, {method: 'PATCH', body: {status: d.s}}));
  if (d.pay) {
    const body = {method: d.method};
    if (val('pay_c')) { body.customer_id = +val('pay_c'); body.redeem_points = +val('pay_pts') || 0; }
    return act(() => api(`/orders/${d.pay}/pay`, {method: 'POST', body}), 'Commande encaissée.');
  }
  if (d.buy) {
    const ing = D.ings.find(i => i.id == d.buy);
    const q = parseFloat((prompt(`${tr('Quantité achetée')} (${ing.unit}) :`) || '').replace(',', '.')); if (!(q > 0)) return;
    const c = prompt(tr('Coût total payé (DT) :')); if (c === null) return;
    return act(() => api(`/ingredients/${ing.id}/purchase`, {method: 'POST', body: {quantity: q, total_cost: toMillimes(c || 0)}}), 'Achat enregistré.');
  }
  if (id === 'i_add') return act(() => api('/ingredients', {method: 'POST', body: {name: val('i_n'), unit: val('i_u') || 'kg', stock: +val('i_s') || 0, alert_threshold: +val('i_t') || 0, unit_cost: toMillimes(val('i_c') || 0)}}), 'Ingrédient ajouté.');
  if (id === 'd_add') {
    const recipe = [...document.querySelectorAll('[data-rec]')].filter(i => parseFloat(i.value) > 0).map(i => ({ingredient_id: +i.dataset.rec, quantity: parseFloat(i.value.replace(',', '.'))}));
    return act(() => api('/dishes', {method: 'POST', body: {name: val('d_n'), price: toMillimes(val('d_p') || 0), recipe}}), 'Plat créé.');
  }
  if (d.av) { const x = D.dishes.find(z => z.id == d.av); return act(() => api('/dishes/' + x.id, {method: 'PATCH', body: {available: !x.available}})); }
  if (id === 'u_add') return act(() => api('/users', {method: 'POST', body: {name: val('u_n'), email: val('u_e'), password: val('u_p'), role: val('u_r')}}), 'Compte créé.');
  if (id === 'r_add') return act(() => api('/reservations', {method: 'POST', body: {customer_name: val('r_n'), phone: val('r_p'), party_size: +val('r_s') || 0, starts_at: val('r_dt')}}), 'Réservation créée.');
  if (d.rs) return act(() => api(`/reservations/${d.rs}/status`, {method: 'PATCH', body: {status: d.st}}));
  if (id === 'c_search') { D.custQ = val('c_q'); return refresh(true); }
  if (id === 'c_add') return act(() => api('/customers', {method: 'POST', body: {name: val('c_n'), phone: val('c_ph'), consent: $('#c_ok').checked}}), 'Client ajouté.');
  if (d.cdel) { if (!confirm('Effacer ?')) return; return act(() => api('/customers/' + d.cdel, {method: 'DELETE'})); }
  if (id === 'dev_add') return act(async () => { D.newKey = (await api('/vision/devices', {method: 'POST', body: {name: val('dev_n')}})).api_key; }, 'Clé créée.');
  if (d.ddel) { D.newKey = ''; return act(() => api('/vision/devices/' + d.ddel, {method: 'DELETE'})); }
  if (id === 'o_add') { try { setSession(await api('/organization', {method: 'POST', body: {name: val('o_n')}})); toast('Enseigne créée.'); await afterSession(); } catch (err) { toast(err.message); } return; }
  if (id === 'b_add') return act(() => api('/organization/branches', {method: 'POST', body: {name: val('b_n'), copy_menu: $('#b_c').checked}}), 'Site ajouté.');
  if (d.sw) { try { setSession(await api('/organization/switch/' + d.sw, {method: 'POST'})); cur = 'dash'; await afterSession(); } catch (err) { toast(err.message); } return; }
  if (id === 'qb') return ask(val('qi'));
  if (d.q) return ask(d.q);
});
document.addEventListener('change', e => {
  if (e.target.id === 'tsel') draft.table = e.target.value;
  if (e.target.id === 'r_date') { D.resaDate = e.target.value; refresh(true); }
});
document.addEventListener('keydown', e => {
  if (e.key !== 'Enter') return;
  if (e.target.id === 'qi') ask(e.target.value);
  if (e.target.id === 'a_p') $('#a_go').click();
  if (e.target.id === 'c_q') $('#c_search').click();
});

(async () => {
  if (token) { try { user = {...user, ...(await api('/auth/me'))}; await loadData(); connectWS(); } catch (e) { logout(); return; } }
  render();
})();
