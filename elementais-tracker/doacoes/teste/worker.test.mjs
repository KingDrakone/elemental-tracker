// Testes do servidor de doações com PayPal e Firestore SIMULADOS (nada sai para a internet).
import { generateKeyPairSync, createSign } from 'node:crypto';
import assert from 'node:assert/strict';
import worker from '../servidor/index.js';

const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const SA = { client_email: 'x@y.iam.gserviceaccount.com', private_key: privateKey.export({ type: 'pkcs8', format: 'pem' }) };
const jwkPub = publicKey.export({ format: 'jwk' }); jwkPub.kid = 'k1'; jwkPub.alg = 'RS256';

/* ---- Firestore falso ---- */
const store = new Map(); let ut = 0; const tick = () => new Date(Date.UTC(2026, 11, 23, 12, 0, 0, ++ut)).toISOString();
const P = '/v1/projects/proj/databases/(default)/documents';
function fsFake(url, init) {
  const u = new URL(url); const body = init.body ? JSON.parse(init.body) : null; const path = u.pathname;
  const R = (st, o) => new Response(JSON.stringify(o), { status: st });
  if (path === P + ':commit') {
    const writes = body.writes; const snapshot = new Map(store);
    try {
      for (const w of writes) {
        if (w.update) {
          const key = w.update.name.split('/documents/')[1]; const cur = store.get(key);
          if (w.currentDocument) { if (w.currentDocument.exists === false && cur) throw 409; if (w.currentDocument.updateTime && (!cur || cur.updateTime !== w.currentDocument.updateTime)) throw 409; }
          const f = { ...(cur ? cur.fields : {}) }; for (const k of w.updateMask.fieldPaths) f[k] = w.update.fields[k];
          store.set(key, { name: w.update.name, fields: f, updateTime: tick() });
        } else if (w.transform) {
          const key = w.transform.document.split('/documents/')[1]; const cur = store.get(key) || { name: w.transform.document, fields: {}, updateTime: tick() };
          for (const t of w.transform.fieldTransforms) { const o = Number((cur.fields[t.fieldPath] || { integerValue: '0' }).integerValue); cur.fields[t.fieldPath] = { integerValue: String(o + Number(t.increment.integerValue)) }; }
          cur.updateTime = tick(); store.set(key, cur);
        }
      }
    } catch (e) { store.clear(); for (const [k, v] of snapshot) store.set(k, v); return R(409, { error: 'conflict' }); }
    return R(200, { writeResults: [] });
  }
  if (path === P + ':runQuery') {
    const sq = body.structuredQuery; let docs = [...store.entries()].filter(([k]) => k.startsWith(sq.from[0].collectionId + '/')).map(([, v]) => v);
    if (sq.where) { const ff = sq.where.fieldFilter; docs = docs.filter((d) => JSON.stringify(d.fields[ff.field.fieldPath]) === JSON.stringify(ff.value)); }
    if (sq.orderBy) { const f = sq.orderBy[0].field.fieldPath; docs = docs.filter((d) => d.fields[f] && d.fields[f].timestampValue).sort((a, b) => b.fields[f].timestampValue.localeCompare(a.fields[f].timestampValue)); }
    if (sq.limit) docs = docs.slice(0, sq.limit);
    return R(200, docs.length ? docs.map((d) => ({ document: d })) : [{}]);
  }
  if (path.startsWith(P + '/')) { const d = store.get(path.slice(P.length + 1)); return d ? R(200, d) : R(404, {}); }
  return R(500, { error: 'rota ' + path });
}

/* ---- PayPal falso ---- */
const orders = new Map(); let ppSeq = 0; const captureCalls = []; let forceAmount = null;
function ppFake(url, init) {
  const u = new URL(url); const R = (st, o) => new Response(JSON.stringify(o), { status: st });
  const body = init.body && init.method === 'POST' && u.pathname !== '/v1/oauth2/token' ? JSON.parse(init.body) : null;
  if (u.pathname === '/v1/oauth2/token') return R(200, { access_token: 'pp-tok', expires_in: 3000 });
  if (u.pathname === '/v2/checkout/orders' && init.method === 'POST') {
    const rid = init.headers['PayPal-Request-Id']; for (const o of orders.values()) if (o.rid === rid) return R(200, o.view);
    const id = 'ORD' + ++ppSeq; const pu = body.purchase_units[0];
    const view = { id, status: 'PAYER_ACTION_REQUIRED', links: [{ rel: 'payer-action', href: 'https://sandbox.paypal.com/checkoutnow?token=' + id }] };
    orders.set(id, { rid, view, pu, approved: false, captured: null }); return R(201, view);
  }
  let m = /^\/v2\/checkout\/orders\/(\w+)\/capture$/.exec(u.pathname);
  if (m) {
    const o = orders.get(m[1]); captureCalls.push(m[1]);
    if (!o.approved) return R(422, { details: [{ issue: 'ORDER_NOT_APPROVED' }] });
    if (o.captured) return R(422, { details: [{ issue: 'ORDER_ALREADY_CAPTURED' }] });
    const amt = forceAmount || o.pu.amount; o.captured = { id: 'CAP' + m[1], status: 'COMPLETED', amount: amt, custom_id: o.pu.custom_id };
    return R(201, { id: m[1], status: 'COMPLETED', purchase_units: [{ payments: { captures: [o.captured] } }] });
  }
  m = /^\/v2\/checkout\/orders\/(\w+)$/.exec(u.pathname);
  if (m && init.method === 'GET') { const o = orders.get(m[1]); return R(200, { id: m[1], status: 'COMPLETED', purchase_units: [{ payments: { captures: [o.captured] } }] }); }
  if (u.pathname === '/v1/notifications/verify-webhook-signature') return R(200, { verification_status: body.transmission_sig === 'good' && body.webhook_id === 'WH1' ? 'SUCCESS' : 'FAILURE' });
  return R(500, { error: 'rota ' + u.pathname });
}

/* ---- fetch global simulado ---- */
globalThis.fetch = async (url, init = {}) => {
  url = String(url);
  if (url.startsWith('https://oauth2.test/')) return new Response(JSON.stringify({ access_token: 'g-tok', expires_in: 3600 }), { status: 200 });
  if (url.startsWith('https://fs.test/')) return fsFake(url, init);
  if (url.startsWith('https://pp.test/')) return ppFake(url, init);
  if (url.startsWith('https://jwks.test/')) return new Response(JSON.stringify({ keys: [jwkPub] }), { status: 200 });
  throw new Error('rede bloqueada no teste: ' + url);
};
const env = { PAYPAL_ENV: 'sandbox', PAYPAL_BASE: 'https://pp.test', PAYPAL_CLIENT_ID: 'id', PAYPAL_CLIENT_SECRET: 'sec', PAYPAL_WEBHOOK_ID: 'WH1', FIREBASE_PROJECT_ID: 'proj', FIREBASE_SA: JSON.stringify(SA), FIRESTORE_BASE: 'https://fs.test/v1', GOOGLE_TOKEN_URL: 'https://oauth2.test/token', JWKS_URL: 'https://jwks.test/jwks' };
const call = (path, o = {}) => worker.fetch(new Request('https://w.test' + path, o), env);
const post = (path, body, h = {}) => call(path, { method: 'POST', body: JSON.stringify(body), headers: { 'content-type': 'application/json', ...h } });
const fsDoc = (p) => { const d = store.get(p); if (!d) return null; const o = {}; for (const k in d.fields) { const v = d.fields[k]; o[k] = 'stringValue' in v ? v.stringValue : 'integerValue' in v ? Number(v.integerValue) : 'booleanValue' in v ? v.booleanValue : 'timestampValue' in v ? v.timestampValue : null; } return o; };
function idToken(claims, bad) {
  const h = Buffer.from(JSON.stringify({ alg: 'RS256', kid: 'k1' })).toString('base64url'), b = Buffer.from(JSON.stringify(claims)).toString('base64url');
  const s = createSign('RSA-SHA256'); s.update(h + '.' + b); return h + '.' + b + '.' + s.sign(bad ? generateKeyPairSync('rsa', { modulusLength: 2048 }).privateKey : privateKey).toString('base64url');
}
let n = 0; const ok = (m) => console.log('  ok', ++n, m);

/* 1. validação de pedidos */
let r = await post('/api/orders', { amount: 5, currency: 'XXX' }); assert.equal(r.status, 400); ok('moeda inválida recusada');
r = await post('/api/orders', { amount: -3, currency: 'EUR' }); assert.equal(r.status, 400);
r = await post('/api/orders', { amount: 9999, currency: 'EUR' }); assert.equal(r.status, 400);
r = await post('/api/orders', { amount: 5.123, currency: 'EUR' }); assert.equal(r.status, 400);
r = await post('/api/orders', { amount: 50, currency: 'JPY' }); assert.equal(r.status, 400); ok('valores fora dos limites / decimais recusados');
r = await post('/api/orders', { amount: 'abc', currency: 'EUR' }); assert.equal(r.status, 400);
assert.equal(store.size, 0); ok('nada foi guardado nos pedidos recusados');

/* 2. criar + aprovar + capturar (via página de retorno) */
r = await post('/api/orders', { amount: 10, currency: 'EUR', anonymous: false, name: '  Rei  <b>Drakone</b> ' }); assert.equal(r.status, 200);
const o1 = await r.json(); assert.match(o1.approveUrl, /paypal\.com/); assert.equal(o1.amount, '10.00');
let d = fsDoc('donations/' + o1.donationId); assert.equal(d.status, 'CREATED'); assert.equal(d.amountMinor, 1000); assert.equal(d.publicName, 'Rei Drakone'); assert.equal(d.userId, null);
assert.equal(orders.get(d.paypalOrderId).pu.amount.value, '10.00'); ok('encomenda criada com o valor do servidor, estado CREATED, nome limpo');
r = await call('/api/return?d=' + o1.donationId + '&token=' + d.paypalOrderId); assert.match(await r.text(), /não foi possível|ainda não foi aprovado/i); assert.equal(fsDoc('donations/' + o1.donationId).status, 'CREATED'); ok('sem aprovação não confirma');
orders.get(d.paypalOrderId).approved = true;
r = await call('/api/return?d=' + o1.donationId + '&token=WRONG'); assert.match(await r.text(), /não corresponde/); ok('token de encomenda errado recusado');
r = await call('/api/return?d=' + o1.donationId + '&token=' + d.paypalOrderId); assert.match(await r.text(), /Obrigado/);
d = fsDoc('donations/' + o1.donationId); assert.equal(d.status, 'COMPLETED'); assert.ok(d.paypalCaptureId); assert.ok(d.completedAt);
let st = fsDoc('donationStats/main'); assert.equal(st.all_EUR_sum, 1000); assert.equal(st.all_EUR_count, 1); ok('capturada: COMPLETED, totais atualizados');

/* 3. sem duplicação: recarregar a página de retorno e /api/capture não somam outra vez */
await call('/api/return?d=' + o1.donationId + '&token=' + d.paypalOrderId); await post('/api/capture', { donationId: o1.donationId }); await post('/api/capture', { donationId: o1.donationId });
st = fsDoc('donationStats/main'); assert.equal(st.all_EUR_sum, 1000); assert.equal(st.all_EUR_count, 1); ok('capturas repetidas não duplicam os totais');
const before = captureCalls.length; await post('/api/capture', { donationId: o1.donationId }); assert.equal(captureCalls.length, before); ok('já concluída: nem chama o PayPal outra vez');
/* concorrência: duas capturas em paralelo de uma doação nova */
r = await post('/api/orders', { amount: 3, currency: 'EUR', anonymous: true, name: 'Segredo' }); const o2 = await r.json(); const d2 = fsDoc('donations/' + o2.donationId); assert.equal(d2.anonymous, true); assert.equal(d2.publicName, null); orders.get(d2.paypalOrderId).approved = true;
await Promise.all([post('/api/capture', { donationId: o2.donationId }), post('/api/capture', { donationId: o2.donationId }), call('/api/return?d=' + o2.donationId + '&token=' + d2.paypalOrderId)]);
st = fsDoc('donationStats/main'); assert.equal(st.all_EUR_sum, 1300); assert.equal(st.all_EUR_count, 2); ok('3 capturas em simultâneo: contado uma só vez');

/* 4. o valor cobrado tem de corresponder */
r = await post('/api/orders', { amount: 20, currency: 'USD' }); const o3 = await r.json(); const d3 = fsDoc('donations/' + o3.donationId); orders.get(d3.paypalOrderId).approved = true; forceAmount = { currency_code: 'USD', value: '1.00' };
r = await post('/api/capture', { donationId: o3.donationId }); assert.equal(r.status, 409); assert.equal(fsDoc('donations/' + o3.donationId).status, 'FAILED'); forceAmount = null;
assert.equal(fsDoc('donationStats/main').all_USD_sum, undefined); ok('valor diferente do pedido: FAILED e fora dos totais');

/* 5. sessão Firebase: token válido associa userId, token falso é ignorado */
const claims = { aud: 'proj', iss: 'https://securetoken.google.com/proj', sub: 'user123', name: 'Ana', exp: Math.floor(Date.now() / 1000) + 600 };
r = await post('/api/orders', { amount: 5, currency: 'BRL' }, { authorization: 'Bearer ' + idToken(claims) }); const o4 = await r.json(); let d4 = fsDoc('donations/' + o4.donationId); assert.equal(d4.userId, 'user123'); assert.equal(d4.publicName, 'Ana'); ok('token Firebase válido: userId e nome');
r = await post('/api/orders', { amount: 5, currency: 'BRL' }, { authorization: 'Bearer ' + idToken(claims, true) }); d4 = fsDoc('donations/' + (await r.json()).donationId); assert.equal(d4.userId, null);
r = await post('/api/orders', { amount: 5, currency: 'BRL' }, { authorization: 'Bearer ' + idToken({ ...claims, exp: 1 }) }); d4 = fsDoc('donations/' + (await r.json()).donationId); assert.equal(d4.userId, null); ok('token falso ou expirado: tratado como visitante');

/* 6. webhook */
const hdr = (sig) => ({ 'paypal-auth-algo': 'a', 'paypal-cert-url': 'c', 'paypal-transmission-id': 't', 'paypal-transmission-sig': sig, 'paypal-transmission-time': 'x' });
r = await post('/api/webhook', { id: 'EV0', event_type: 'PAYMENT.CAPTURE.COMPLETED', resource: {} }, hdr('bad')); assert.equal(r.status, 401); assert.equal(store.has('paypalEvents/EV0'), false); ok('webhook com assinatura inválida: 401');
r = await post('/api/orders', { amount: 7, currency: 'GBP' }); const o5 = await r.json(); const d5 = fsDoc('donations/' + o5.donationId);
const capId = 'CAPW1'; const evC = { id: 'EV1', event_type: 'PAYMENT.CAPTURE.COMPLETED', resource: { id: capId, custom_id: o5.donationId, amount: { currency_code: 'GBP', value: '7.00' } } };
r = await post('/api/webhook', evC, hdr('good')); assert.equal(r.status, 200); assert.equal(fsDoc('donations/' + o5.donationId).status, 'COMPLETED'); assert.equal(fsDoc('donations/' + o5.donationId).paypalCaptureId, capId); ok('webhook COMPLETED confirma doação (mesmo sem a página)');
r = await post('/api/webhook', evC, hdr('good')); assert.equal((await r.json()).duplicate, true); r = await post('/api/webhook', { ...evC, id: 'EV1b' }, hdr('good'));
assert.equal(fsDoc('donationStats/main').all_GBP_sum, 700); assert.equal(fsDoc('donationStats/main').all_GBP_count, 1); ok('evento repetido (mesmo id ou outro id): sem duplicação');
r = await post('/api/orders', { amount: 9, currency: 'GBP' }); const o6 = await r.json();
await post('/api/webhook', { id: 'EV2', event_type: 'PAYMENT.CAPTURE.COMPLETED', resource: { id: 'CAPX', custom_id: o6.donationId, amount: { currency_code: 'GBP', value: '1.00' } } }, hdr('good')); assert.equal(fsDoc('donations/' + o6.donationId).status, 'FAILED'); ok('webhook com valor diferente: FAILED');
/* reembolso parcial e total */
const link = { rel: 'up', href: 'https://api/v2/payments/captures/' + capId };
await post('/api/webhook', { id: 'EV3', event_type: 'PAYMENT.CAPTURE.REFUNDED', resource: { id: 'R1', amount: { currency_code: 'GBP', value: '2.00' }, links: [link] } }, hdr('good'));
d = fsDoc('donations/' + o5.donationId); assert.equal(d.status, 'PARTIALLY_REFUNDED'); assert.equal(fsDoc('donationStats/main').all_GBP_sum, 500); assert.equal(fsDoc('donationStats/main').all_GBP_count, 1);
await post('/api/webhook', { id: 'EV4', event_type: 'PAYMENT.CAPTURE.REFUNDED', resource: { id: 'R2', amount: { currency_code: 'GBP', value: '5.00' }, links: [link] } }, hdr('good'));
d = fsDoc('donations/' + o5.donationId); assert.equal(d.status, 'REFUNDED'); assert.equal(fsDoc('donationStats/main').all_GBP_sum, 0); assert.equal(fsDoc('donationStats/main').all_GBP_count, 0); ok('reembolso parcial e total saem dos totais');
await post('/api/webhook', { id: 'EV5', event_type: 'PAYMENT.CAPTURE.REFUNDED', resource: { id: 'R3', amount: { currency_code: 'GBP', value: '5.00' }, links: [link] } }, hdr('good')); assert.equal(fsDoc('donationStats/main').all_GBP_sum, 0); ok('reembolso a mais não fica negativo');

/* 7. API pública: só dados autorizados */
store.set('donationSettings/main', { name: 'x', fields: { goalAmount: { integerValue: '50' }, goalCurrency: { stringValue: 'EUR' } }, updateTime: tick() });
r = await call('/api/public'); const pub = await r.json(); const txt = JSON.stringify(pub);
assert.equal(pub.goal.amount, 50); assert.equal(pub.monthTotals.EUR.amount, '13.00'); assert.equal(pub.allTotals.EUR.count, 2); assert.ok(!pub.monthTotals.GBP && !pub.allTotals.GBP);
assert.equal(pub.recent.length, 2); const names = pub.recent.map((x) => x.name); assert.ok(names.includes(null) && names.includes('Rei Drakone'));
for (const bad of ['paypal', 'ORD', 'CAP', 'userId', 'user123', 'Segredo', 'donationId']) assert.ok(!txt.includes(bad), 'fuga: ' + bad);
assert.deepEqual(Object.keys(pub.recent[0]).sort(), ['amount', 'currency', 'date', 'name']); ok('histórico público: nome/Anónimo, valor, moeda, data (sem ids, sem nomes de anónimos)');
r = await call('/api/status?d=' + o1.donationId); assert.deepEqual(await r.json(), { status: 'COMPLETED', amount: '10.00', currency: 'EUR' }); ok('estado simples por doação');
r = await call('/api/nada'); assert.equal(r.status, 404);
r = await call('/api/public', { method: 'OPTIONS' }); assert.equal(r.status, 204); ok('CORS e rotas desconhecidas');
console.log('\nTODOS OS ' + n + ' TESTES DO SERVIDOR PASSARAM');
