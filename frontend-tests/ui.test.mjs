// Test de bout en bout du frontend (jsdom) contre un serveur lancé avec les données de démo :
//   (backend) python -m app.seed && uvicorn app.main:app --port 8000
//   BASE=http://127.0.0.1:8000 npm test
import assert from 'node:assert/strict';
import pkg from 'jsdom';
const { JSDOM } = pkg;

const BASE = process.env.BASE || 'http://127.0.0.1:8000';
const sleep = ms => new Promise(r => setTimeout(r, ms));

// les polices externes sont retirées : le test ne dépend pas d'Internet
const html = (await (await fetch(BASE + '/')).text()).replace(/<link[^>]*fonts\.googleapis[^>]*>/g, '');
const dom = new JSDOM(html, {
  url: BASE + '/', runScripts: 'dangerously', resources: 'usable', pretendToBeVisual: true,
  beforeParse(w) {
    w.fetch = (u, o) => fetch(new URL(u, BASE), o);
    w.prompt = () => null; w.confirm = () => true;
    w.URL.createObjectURL = () => 'blob:x'; w.open = () => null;
  },
});
const { window } = dom, doc = window.document;
const $ = s => doc.querySelector(s);
const $$ = s => [...doc.querySelectorAll(s)];
const click = el => { assert.ok(el, 'élément introuvable'); el.dispatchEvent(new window.MouseEvent('click', {bubbles: true})); };
const type = (sel, v) => { const e = $(sel); assert.ok(e, sel + ' introuvable'); e.value = v; e.dispatchEvent(new window.Event('change', {bubbles: true})); };
const text = () => $('#v').textContent;
const go = async tab => { click($(`[data-v="${tab}"]`)); await sleep(500); };
const ok = m => console.log('  ✓', m);
const errors = [];
window.addEventListener('error', e => errors.push(e.message));

await sleep(600);
assert.match(text(), /Connexion/); ok('écran de connexion');
type('#a_e', 'demo@restovision.tn'); type('#a_p', 'demo1234'); click($('#a_go')); await sleep(1500);
assert.equal($$('#tabs button').length, 13); ok('connexion gérant, 13 onglets');

for (const t of ['dash', 'salle', 'cmd', 'cuis', 'resa', 'clients', 'stock', 'plats', 'prev', 'cam', 'ia', 'sites', 'equipe']) {
  await go(t);
  const s = text();
  assert.ok(s.length > 20, t + ' vide');
  assert.doesNotMatch(s, /undefined|NaN|\[object/, t + ' contient une valeur invalide : ' + s.slice(0, 200));
}
ok('les 13 onglets s’affichent sans valeur invalide');

await go('cmd');
type('#tsel', $$('#tsel option')[1].value);
click($('[data-p]')); click($('[data-p]')); await sleep(100);
click($$('[data-p]')[1]); await sleep(100);
click($('#send')); await sleep(1500);
assert.match(text(), /Reçues \(1\)/); ok('commande envoyée en cuisine (2 plats)');
for (const s of ['preparation', 'prete', 'servie']) { click($(`[data-s="${s}"]`)); await sleep(700); }
assert.match(text(), /À encaisser \(1\)/);
type('#pay_c', $$('#pay_c option')[1].value); type('#pay_pts', '10');
click($('[data-pay][data-method="card"]')); await sleep(1200);
assert.match(text(), /À encaisser \(0\)/); ok('cycle complet + encaissement avec points fidélité');
await go('dash'); assert.doesNotMatch($('.kpi b').textContent, /^0,000/); ok('chiffre d’affaires mis à jour');
await go('clients'); assert.match(text(), /points/); ok('points du client visibles');

const tomorrow = new Date(Date.now() + 864e5 + 3600e3); const pad = n => String(n).padStart(2, '0');
const day = `${tomorrow.getFullYear()}-${pad(tomorrow.getMonth() + 1)}-${pad(tomorrow.getDate())}`;
await go('resa');
type('#r_n', 'Test Réservation'); type('#r_p', '29000111'); type('#r_s', '2'); type('#r_dt', day + 'T21:30'); click($('#r_add')); await sleep(1200);
type('#r_date', day); await sleep(1000);
assert.match(text(), /Test Réservation/) ; assert.match(text(), /Famille Gharbi/); ok('réservation créée et listée');

await go('clients');
type('#c_n', 'Nadia Test'); type('#c_ph', '27000999'); $('#c_ok').checked = true; click($('#c_add')); await sleep(1000);
assert.match(text(), /Nadia Test/); ok('client fidélité ajouté (avec consentement)');

await go('cam'); type('#dev_n', 'Caméra test'); click($('#dev_add')); await sleep(1000);
assert.match($('.key').textContent, /^rvk_/); ok('clé API caméra générée');

await go('sites'); type('#o_n', 'Groupe Démo'); click($('#o_add')); await sleep(2000);
assert.match(text(), /Mes sites/);
type('#b_n', 'Site Sfax'); click($('#b_add')); await sleep(1500);
assert.match(text(), /Site Sfax/); assert.match(text(), /Vue consolidée/); ok('enseigne créée, site ajouté, vue consolidée');
click($('[data-sw]')); await sleep(2000);
assert.match($('#who').textContent, /Site Sfax/); ok('changement de site');
await go('plats'); assert.match(text(), /Couscous au poisson/); ok('menu copié sur le nouveau site');

await go('ia'); click($('.chips button')); await sleep(1200);
assert.ok($$('#log .m').length >= 2); ok('assistant répond');

click($('#lang')); await sleep(300);
assert.equal(doc.documentElement.dir, 'rtl');
assert.match($('#tabs').textContent, /لوحة القيادة/); assert.match($('#tabs').textContent, /الحجوزات/);
await go('plats'); assert.match(text(), /Couscous au poisson/); assert.match(text(), /الأطباق|السعر/);
await go('salle'); assert.match(text(), /مخطط القاعة/);
ok('interface arabe (RTL) + noms saisis non traduits');
click($('#lang')); await sleep(200);
assert.equal(doc.documentElement.dir, 'ltr');
assert.deepEqual(errors, [], 'erreurs JavaScript : ' + errors.join(' | '));
console.log('\nTous les tests frontend sont passés.');
window.close(); process.exit(0);
