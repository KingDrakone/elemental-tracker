/* Elementais Fortnite - servidor de doações (Cloudflare Worker, plano grátis)
   PayPal Checkout Orders API (intent CAPTURE) + Firestore (REST, conta de serviço).
   O Client Secret do PayPal e a chave da conta de serviço ficam SÓ aqui (secrets do Worker).
   Nunca se confia em valores vindos da página: o valor é validado e guardado aqui antes de criar a encomenda,
   e na captura confere-se o valor/moeda que o PayPal diz ter cobrado. */

const CUR_DEF = 'EUR,USD,BRL,GBP,CAD,CHF,AUD,NZD,SEK,NOK,DKK,PLN,CZK,HUF,JPY,MXN,SGD,HKD';
const NO_DEC = { HUF: 1, JPY: 1, TWD: 1 };
const MIN = { HUF: 100, JPY: 100, TWD: 30 };       /* mínimo por doação (em unidades da moeda); o resto: 1 */
const MAX = 5000;                                   /* máximo por doação (em unidades da moeda) */
const NAME_MAX = 30;

/* ---------- utilitários ---------- */
const enc = new TextEncoder();
const b64u = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const b64uStr = (s) => b64u(enc.encode(s));
const unb64u = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const dec = (c) => (NO_DEC[c] ? 0 : 2);
const minor = (v, c) => Math.round(parseFloat(v) * Math.pow(10, dec(c)));
const major = (m, c) => (m / Math.pow(10, dec(c))).toFixed(dec(c));
const monthKey = (d) => { const p = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit' }).formatToParts(d); return p.find((x) => x.type === 'year').value + p.find((x) => x.type === 'month').value; };
const uuid = () => crypto.randomUUID();
const J = (o, st = 200, h = {}) => new Response(JSON.stringify(o), { status: st, headers: { 'content-type': 'application/json; charset=utf-8', ...CORS, ...h } });
const CORS = { 'access-control-allow-origin': '*', 'access-control-allow-methods': 'GET,POST,OPTIONS', 'access-control-allow-headers': 'content-type,authorization', 'access-control-max-age': '86400' };
class HttpErr extends Error { constructor(st, msg, code) { super(msg); this.st = st; this.code = code || 'erro'; } }

/* ---------- Firestore (REST com conta de serviço) ---------- */
let gTok = null;
async function gToken(env) {
  if (gTok && gTok.exp > Date.now() + 60000) return gTok.t;
  const sa = JSON.parse(env.FIREBASE_SA);
  const now = Math.floor(Date.now() / 1000);
  const head = b64uStr(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const body = b64uStr(JSON.stringify({ iss: sa.client_email, scope: 'https://www.googleapis.com/auth/datastore', aud: env.GOOGLE_TOKEN_URL || 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 }));
  const pem = sa.private_key.replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const key = await crypto.subtle.importKey('pkcs8', Uint8Array.from(atob(pem), (c) => c.charCodeAt(0)), { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const sig = await crypto.subtle.sign('RSASSA-PKCS1-v1_5', key, enc.encode(head + '.' + body));
  const r = await fetch(env.GOOGLE_TOKEN_URL || 'https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' }, body: 'grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=' + head + '.' + body + '.' + b64u(sig) });
  if (!r.ok) throw new HttpErr(500, 'Falha ao autenticar no Firebase', 'firebase_auth');
  const j = await r.json();
  gTok = { t: j.access_token, exp: Date.now() + (j.expires_in || 3600) * 1000 };
  return gTok.t;
}
const fsBase = (env) => (env.FIRESTORE_BASE || 'https://firestore.googleapis.com/v1') + '/projects/' + env.FIREBASE_PROJECT_ID + '/databases/(default)/documents';
const docName = (env, path) => 'projects/' + env.FIREBASE_PROJECT_ID + '/databases/(default)/documents/' + path;
function toV(v) {
  if (v === null || v === undefined) return { nullValue: null };
  if (v instanceof Date) return { timestampValue: v.toISOString() };
  if (typeof v === 'string') return { stringValue: v };
  if (typeof v === 'boolean') return { booleanValue: v };
  if (typeof v === 'number') return Number.isInteger(v) ? { integerValue: String(v) } : { doubleValue: v };
  const f = {}; for (const k of Object.keys(v)) f[k] = toV(v[k]); return { mapValue: { fields: f } };
}
function fromV(v) {
  if ('stringValue' in v) return v.stringValue; if ('integerValue' in v) return Number(v.integerValue); if ('doubleValue' in v) return v.doubleValue;
  if ('booleanValue' in v) return v.booleanValue; if ('timestampValue' in v) return new Date(v.timestampValue); if ('nullValue' in v) return null;
  if ('mapValue' in v) { const o = {}; const f = v.mapValue.fields || {}; for (const k of Object.keys(f)) o[k] = fromV(f[k]); return o; }
  return null;
}
const fromDoc = (d) => { const o = {}; for (const k of Object.keys(d.fields || {})) o[k] = fromV(d.fields[k]); return { id: d.name.split('/').pop(), data: o, updateTime: d.updateTime }; };
async function fs(env, method, url, body) {
  const r = await fetch(url, { method, headers: { authorization: 'Bearer ' + (await gToken(env)), 'content-type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  if (r.status === 404 && method === 'GET') return null;
  const t = await r.text();
  if (!r.ok) { const e = new HttpErr(r.status === 409 || r.status === 400 ? 409 : 500, 'Firestore ' + r.status, 'firestore'); e.fs = r.status; e.txt = t; throw e; }
  return t ? JSON.parse(t) : {};
}
async function getDoc(env, path) { const d = await fs(env, 'GET', fsBase(env) + '/' + path); return d ? fromDoc(d) : null; }
async function query(env, coll, where, orderBy, limit) {
  const sq = { from: [{ collectionId: coll }] };
  if (where) sq.where = { fieldFilter: { field: { fieldPath: where[0] }, op: 'EQUAL', value: toV(where[1]) } };
  if (orderBy) sq.orderBy = [{ field: { fieldPath: orderBy }, direction: 'DESCENDING' }];
  if (limit) sq.limit = limit;
  const r = await fs(env, 'POST', fsBase(env) + ':runQuery', { structuredQuery: sq });
  return (r || []).filter((x) => x.document).map((x) => fromDoc(x.document));
}
/* escrita atómica: writes = [{path, data, create?, ifTime?}] e incs = [{path, field, by}] */
async function commit(env, writes, incs) {
  const w = [];
  for (const x of writes || []) {
    const fields = {}; for (const k of Object.keys(x.data)) fields[k] = toV(x.data[k]);
    const o = { update: { name: docName(env, x.path), fields }, updateMask: { fieldPaths: Object.keys(x.data) } };
    if (x.create) o.currentDocument = { exists: false }; else if (x.ifTime) o.currentDocument = { updateTime: x.ifTime };
    w.push(o);
  }
  const byDoc = {};
  for (const i of incs || []) (byDoc[i.path] = byDoc[i.path] || []).push({ fieldPath: i.field, increment: { integerValue: String(i.by) } });
  for (const p of Object.keys(byDoc)) w.push({ transform: { document: docName(env, p), fieldTransforms: byDoc[p] } });
  return fs(env, 'POST', fsBase(env) + ':commit', { writes: w });
}

/* ---------- PayPal ---------- */
const ppBase = (env) => env.PAYPAL_BASE || (env.PAYPAL_ENV === 'live' ? 'https://api-m.paypal.com' : 'https://api-m.sandbox.paypal.com');
let pTok = null;
async function ppToken(env) {
  if (pTok && pTok.exp > Date.now() + 60000) return pTok.t;
  const id = String(env.PAYPAL_CLIENT_ID || '').trim(), sec = String(env.PAYPAL_CLIENT_SECRET || '').trim();
  if (!id || !sec) throw new HttpErr(500, 'Faltam o Client ID ou o Secret do PayPal no servidor (' + (!id ? 'PAYPAL_CLIENT_ID' : 'PAYPAL_CLIENT_SECRET') + ')', 'paypal_config');
  const r = await fetch(ppBase(env) + '/v1/oauth2/token', { method: 'POST', headers: { authorization: 'Basic ' + btoa(id + ':' + sec), 'content-type': 'application/x-www-form-urlencoded' }, body: 'grant_type=client_credentials' });
  if (!r.ok) {
    let j = {}; try { j = await r.json(); } catch (e) { /* */ }
    console.log('paypal token', r.status, JSON.stringify(j));
    throw new HttpErr(502, 'O PayPal recusou as credenciais [' + (env.PAYPAL_ENV === 'live' ? 'live' : 'sandbox') + ', ' + r.status + ', ' + (j.error || '?') + (j.error_description ? ': ' + j.error_description : '') + ', ID ' + id.slice(0, 6) + '…' + id.slice(-4) + ', tamanho do Secret ' + sec.length + ']', 'paypal_auth');
  }
  const j = await r.json(); pTok = { t: j.access_token, exp: Date.now() + (j.expires_in || 300) * 1000 }; return pTok.t;
}
async function pp(env, method, path, body, reqId) {
  const h = { authorization: 'Bearer ' + (await ppToken(env)), 'content-type': 'application/json' };
  if (reqId) h['PayPal-Request-Id'] = reqId;
  const r = await fetch(ppBase(env) + path, { method, headers: h, body: body ? JSON.stringify(body) : undefined });
  const t = await r.text(); let j = {}; try { j = t ? JSON.parse(t) : {}; } catch (e) { /* */ }
  return { ok: r.ok, st: r.status, j };
}

/* ---------- Firebase Auth (opcional): confirma o token de quem está com sessão ---------- */
let jwks = null;
async function authUser(env, req) {
  const h = req.headers.get('authorization') || ''; if (!/^Bearer /.test(h)) return null;
  const tok = h.slice(7).trim(); const p = tok.split('.'); if (p.length !== 3) return null;
  try {
    const head = JSON.parse(new TextDecoder().decode(unb64u(p[0]))), pay = JSON.parse(new TextDecoder().decode(unb64u(p[1])));
    if (head.alg !== 'RS256') return null;
    if (pay.aud !== env.FIREBASE_PROJECT_ID || pay.iss !== 'https://securetoken.google.com/' + env.FIREBASE_PROJECT_ID || pay.exp * 1000 < Date.now() || !pay.sub) return null;
    if (!jwks || jwks.exp < Date.now()) { const r = await fetch(env.JWKS_URL || 'https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com'); jwks = { k: (await r.json()).keys, exp: Date.now() + 3600000 }; }
    const jwk = jwks.k.find((k) => k.kid === head.kid); if (!jwk) return null;
    const key = await crypto.subtle.importKey('jwk', jwk, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
    if (!(await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, unb64u(p[2]), enc.encode(p[0] + '.' + p[1])))) return null;
    return { uid: pay.sub, name: typeof pay.name === 'string' ? pay.name : '' };
  } catch (e) { return null; }
}

/* ---------- regras de negócio ---------- */
const currencies = (env) => (env.ALLOWED_CURRENCIES || CUR_DEF).split(',').map((s) => s.trim().toUpperCase()).filter(Boolean);
function cleanName(s) { return String(s || '').replace(/<[^>]*>/g, '').replace(/[\u0000-\u001f<>]/g, '').replace(/\s+/g, ' ').trim().slice(0, NAME_MAX); }

async function createDonation(env, req) {
  let b; try { b = await req.json(); } catch (e) { throw new HttpErr(400, 'Pedido inválido', 'bad_json'); }
  const cur = String(b.currency || '').toUpperCase();
  if (!currencies(env).includes(cur)) throw new HttpErr(400, 'Moeda não suportada', 'bad_currency');
  const val = Number(b.amount);
  if (!isFinite(val)) throw new HttpErr(400, 'Valor inválido', 'bad_amount');
  const m = Math.round(val * Math.pow(10, dec(cur)));
  if (Math.abs(val * Math.pow(10, dec(cur)) - m) > 1e-6) throw new HttpErr(400, 'Valor com demasiadas casas decimais', 'bad_amount');
  if (m < (MIN[cur] || 1) * Math.pow(10, dec(cur)) || m > MAX * Math.pow(10, dec(cur))) throw new HttpErr(400, 'Valor fora dos limites (' + (MIN[cur] || 1) + ' a ' + MAX + ' ' + cur + ')', 'bad_amount');
  const user = await authUser(env, req);
  const anonymous = b.anonymous === true;
  const name = anonymous ? '' : (cleanName(b.name) || (user && cleanName(user.name)) || '');
  const id = uuid(); const origin = new URL(req.url).origin; const amount = major(m, cur);
  const o = await pp(env, 'POST', '/v2/checkout/orders', {
    intent: 'CAPTURE',
    purchase_units: [{ reference_id: id, custom_id: id, description: 'Apoie o Elementais', amount: { currency_code: cur, value: amount } }],
    payment_source: { paypal: { experience_context: { brand_name: 'Elementais Fortnite', landing_page: 'LOGIN', user_action: 'PAY_NOW', shipping_preference: 'NO_SHIPPING', return_url: origin + '/api/return?d=' + id, cancel_url: origin + '/api/cancel?d=' + id } } },
  }, id);
  if (!o.ok || !o.j.id) throw new HttpErr(502, 'O PayPal não aceitou a encomenda' + (o.j && o.j.details && o.j.details[0] ? ': ' + (o.j.details[0].description || o.j.details[0].issue) : ''), 'paypal_order');
  const link = (o.j.links || []).find((l) => l.rel === 'payer-action') || (o.j.links || []).find((l) => l.rel === 'approve');
  if (!link) throw new HttpErr(502, 'O PayPal não devolveu o endereço de aprovação', 'paypal_link');
  await commit(env, [{ path: 'donations/' + id, create: true, data: { donationId: id, paypalOrderId: o.j.id, paypalCaptureId: null, userId: user ? user.uid : null, amount, amountMinor: m, currency: cur, status: 'CREATED', anonymous, publicName: name || null, createdAt: new Date(), completedAt: null, env: env.PAYPAL_ENV === 'live' ? 'live' : 'sandbox' } }]);
  return { donationId: id, approveUrl: link.href, currency: cur, amount };
}

/* passa a COMPLETED uma única vez (precondição por updateTime) e soma às estatísticas na mesma escrita */
async function finalize(env, id, captureId) {
  for (let t = 0; t < 4; t++) {
    const d = await getDoc(env, 'donations/' + id); if (!d) throw new HttpErr(404, 'Doação desconhecida', 'not_found');
    if (d.data.status === 'COMPLETED' || d.data.status === 'REFUNDED' || d.data.status === 'PARTIALLY_REFUNDED') return d.data;
    const now = new Date(); const c = d.data.currency, mk = monthKey(now);
    try {
      await commit(env, [{ path: 'donations/' + id, ifTime: d.updateTime, data: { status: 'COMPLETED', paypalCaptureId: captureId, completedAt: now } }], [
        { path: 'donationStats/main', field: 'all_' + c + '_sum', by: d.data.amountMinor }, { path: 'donationStats/main', field: 'all_' + c + '_count', by: 1 },
        { path: 'donationStats/main', field: 'm' + mk + '_' + c + '_sum', by: d.data.amountMinor }, { path: 'donationStats/main', field: 'm' + mk + '_' + c + '_count', by: 1 }]);
      return { ...d.data, status: 'COMPLETED' };
    } catch (e) { if (e.fs === 409 || e.fs === 400 || e.fs === 412) continue; throw e; }
  }
  throw new HttpErr(500, 'Não foi possível confirmar a doação', 'finalize');
}
async function setStatus(env, id, status, extra) {
  for (let t = 0; t < 3; t++) {
    const d = await getDoc(env, 'donations/' + id); if (!d) return null;
    if (d.data.status === 'COMPLETED' || d.data.status === 'REFUNDED' || d.data.status === 'PARTIALLY_REFUNDED') return d.data;
    try { await commit(env, [{ path: 'donations/' + id, ifTime: d.updateTime, data: { status, ...(extra || {}) } }]); return { ...d.data, status }; } catch (e) { if (e.fs === 409 || e.fs === 400 || e.fs === 412) continue; throw e; }
  }
  return null;
}
async function refundDonation(env, d, refundMinor, full) {
  for (let t = 0; t < 4; t++) {
    const cur = await getDoc(env, 'donations/' + d.donationId); if (!cur || cur.data.status === 'REFUNDED') return;
    if (cur.data.status !== 'COMPLETED' && cur.data.status !== 'PARTIALLY_REFUNDED') return;
    const already = cur.data.refundedMinor || 0, add = Math.min(refundMinor, cur.data.amountMinor - already);
    if (add <= 0) return;
    const total = already + add, isFull = total >= cur.data.amountMinor; const c = cur.data.currency, mk = monthKey(cur.data.completedAt || new Date());
    try {
      await commit(env, [{ path: 'donations/' + d.donationId, ifTime: cur.updateTime, data: { status: isFull ? 'REFUNDED' : 'PARTIALLY_REFUNDED', refundedMinor: total, refundedAt: new Date() } }], [
        { path: 'donationStats/main', field: 'all_' + c + '_sum', by: -add }, { path: 'donationStats/main', field: 'm' + mk + '_' + c + '_sum', by: -add },
        ...(isFull ? [{ path: 'donationStats/main', field: 'all_' + c + '_count', by: -1 }, { path: 'donationStats/main', field: 'm' + mk + '_' + c + '_count', by: -1 }] : [])]);
      return;
    } catch (e) { if (e.fs === 409 || e.fs === 400 || e.fs === 412) continue; throw e; }
  }
}

async function captureDonation(env, id, token) {
  const d = await getDoc(env, 'donations/' + id); if (!d) throw new HttpErr(404, 'Doação desconhecida', 'not_found');
  if (token && token !== d.data.paypalOrderId) throw new HttpErr(400, 'Encomenda não corresponde', 'order_mismatch');
  if (d.data.status === 'COMPLETED' || d.data.status === 'REFUNDED' || d.data.status === 'PARTIALLY_REFUNDED') return d.data;
  let r = await pp(env, 'POST', '/v2/checkout/orders/' + d.data.paypalOrderId + '/capture', {}, 'cap-' + id);
  if (!r.ok && r.j && r.j.details && r.j.details.some((x) => x.issue === 'ORDER_ALREADY_CAPTURED')) r = await pp(env, 'GET', '/v2/checkout/orders/' + d.data.paypalOrderId);
  if (!r.ok) { if (r.j && r.j.details && r.j.details.some((x) => x.issue === 'ORDER_NOT_APPROVED')) throw new HttpErr(409, 'O pagamento ainda não foi aprovado no PayPal', 'not_approved'); throw new HttpErr(502, 'O PayPal recusou a captura', 'capture_failed'); }
  const pu = (r.j.purchase_units || [])[0] || {}, cap = ((pu.payments || {}).captures || [])[0];
  if (!cap) throw new HttpErr(502, 'Sem captura no PayPal', 'no_capture');
  if (cap.amount.currency_code !== d.data.currency || minor(cap.amount.value, d.data.currency) !== d.data.amountMinor) { await setStatus(env, id, 'FAILED', { failReason: 'valor_diferente' }); throw new HttpErr(409, 'O valor cobrado não corresponde ao pedido', 'amount_mismatch'); }
  if (r.j.status === 'COMPLETED' && cap.status === 'COMPLETED') return finalize(env, id, cap.id);
  if (cap.status === 'PENDING') return (await setStatus(env, id, 'PENDING', { paypalCaptureId: cap.id })) || d.data;
  await setStatus(env, id, 'FAILED', { failReason: String(cap.status || r.j.status) }); throw new HttpErr(409, 'Pagamento não concluído (' + (cap.status || r.j.status) + ')', 'not_completed');
}

/* ---------- webhook ---------- */
async function webhook(env, req) {
  const raw = await req.text(); let ev; try { ev = JSON.parse(raw); } catch (e) { throw new HttpErr(400, 'JSON inválido', 'bad_json'); }
  const g = (n) => req.headers.get(n) || '';
  const v = await pp(env, 'POST', '/v1/notifications/verify-webhook-signature', { auth_algo: g('paypal-auth-algo'), cert_url: g('paypal-cert-url'), transmission_id: g('paypal-transmission-id'), transmission_sig: g('paypal-transmission-sig'), transmission_time: g('paypal-transmission-time'), webhook_id: env.PAYPAL_WEBHOOK_ID, webhook_event: ev });
  if (!v.ok || v.j.verification_status !== 'SUCCESS') throw new HttpErr(401, 'Assinatura inválida', 'bad_signature');
  if (!ev.id) throw new HttpErr(400, 'Evento sem id', 'bad_event');
  if (await getDoc(env, 'paypalEvents/' + ev.id)) return { duplicate: true };
  const res = ev.resource || {}; const t = ev.event_type;
  const find = async () => {
    if (res.custom_id) { const d = await getDoc(env, 'donations/' + res.custom_id); if (d) return d.data; }
    const up = (res.links || []).find((l) => l.rel === 'up'); const cid = t.indexOf('REFUND') > -1 && up ? up.href.split('/').pop() : res.id;
    const q = await query(env, 'donations', ['paypalCaptureId', cid], null, 1); return q[0] ? q[0].data : null;
  };
  const d = await find();
  if (d) {
    if (t === 'PAYMENT.CAPTURE.COMPLETED') { if (res.amount && res.amount.currency_code === d.currency && minor(res.amount.value, d.currency) === d.amountMinor) await finalize(env, d.donationId, res.id); else await setStatus(env, d.donationId, 'FAILED', { failReason: 'valor_diferente' }); }
    else if (t === 'PAYMENT.CAPTURE.PENDING') await setStatus(env, d.donationId, 'PENDING', { paypalCaptureId: res.id });
    else if (t === 'PAYMENT.CAPTURE.DENIED' || t === 'PAYMENT.CAPTURE.DECLINED') await setStatus(env, d.donationId, 'FAILED', { failReason: t });
    else if (t === 'PAYMENT.CAPTURE.REFUNDED' || t === 'PAYMENT.CAPTURE.REVERSED') await refundDonation(env, d, res.amount ? minor(res.amount.value, d.currency) : d.amountMinor);
  }
  try { await commit(env, [{ path: 'paypalEvents/' + ev.id, create: true, data: { type: t, at: new Date() } }]); } catch (e) { if (e.fs !== 409) throw e; }
  return { ok: true };
}

/* ---------- API pública (só dados autorizados) ---------- */
async function publicInfo(env) {
  const [st, set, rec] = await Promise.all([getDoc(env, 'donationStats/main'), getDoc(env, 'donationSettings/main'), query(env, 'donations', null, 'completedAt', 60)]);
  const mk = monthKey(new Date()); const all = {}, month = {};
  for (const k of Object.keys(st ? st.data : {})) {
    let m = /^all_([A-Z]{3})_(sum|count)$/.exec(k); if (m) { (all[m[1]] = all[m[1]] || { sum: 0, count: 0 })[m[2]] = st.data[k]; continue; }
    m = /^m(\d{6})_([A-Z]{3})_(sum|count)$/.exec(k); if (m && m[1] === mk) (month[m[2]] = month[m[2]] || { sum: 0, count: 0 })[m[3]] = st.data[k];
  }
  const fix = (o) => { const r = {}; for (const c of Object.keys(o)) if (o[c].sum > 0) r[c] = { amount: major(o[c].sum, c), count: o[c].count || 0 }; return r; };
  const recent = rec.filter((x) => x.data.status === 'COMPLETED' && x.data.env === (env.PAYPAL_ENV === 'live' ? 'live' : 'sandbox')).slice(0, 20).map((x) => ({ name: x.data.anonymous || !x.data.publicName ? null : x.data.publicName, amount: x.data.amount, currency: x.data.currency, date: x.data.completedAt ? x.data.completedAt.toISOString().slice(0, 10) : null }));
  const goal = set && set.data.goalAmount > 0 ? { amount: set.data.goalAmount, currency: String(set.data.goalCurrency || 'EUR') } : null;
  return { env: env.PAYPAL_ENV === 'live' ? 'live' : 'sandbox', currencies: currencies(env), month: mk, goal, monthTotals: fix(month), allTotals: fix(all), recent };
}


/* ---------- Login com a Epic Games ----------
   /api/epic/start?r=<endereço da página>  -> manda a pessoa para a Epic
   /api/epic/callback                      -> troca o código pela conta Epic (com o segredo guardado aqui),
                                              cria um token do Firebase para essa conta e devolve-o à página. */
const EPIC_AUTH = 'https://www.epicgames.com/id/authorize';
const EPIC_TOKEN = 'https://api.epicgames.dev/epic/oauth/v2/token';
const EPIC_ACC = 'https://api.epicgames.dev/epic/id/v2/accounts';
function returnOk(env, r) {
  const list = String(env.EPIC_RETURN || 'https://kingdrakone.github.io/elemental-tracker/,http://127.0.0.1:8765/,http://localhost:8765/').split(',').map((x) => x.trim()).filter(Boolean);
  return /^https?:\/\//.test(r) && !/[#\s]/.test(r) && list.some((a) => r === a || r === a.replace(/\/$/, '') || r.startsWith(a));
}
async function customToken(env, uid, claims) {
  const sa = JSON.parse(env.FIREBASE_SA), now = Math.floor(Date.now() / 1000);
  const head = b64uStr(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const body = b64uStr(JSON.stringify({ iss: sa.client_email, sub: sa.client_email, aud: 'https://identitytoolkit.googleapis.com/google.identity.identitytoolkit.v1.IdentityToolkit', iat: now, exp: now + 3000, uid, claims: claims || {} }));
  const pem = sa.private_key.replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const key = await crypto.subtle.importKey('pkcs8', Uint8Array.from(atob(pem), (c) => c.charCodeAt(0)), { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const sig = await crypto.subtle.sign('RSASSA-PKCS1-v1_5', key, enc.encode(head + '.' + body));
  return head + '.' + body + '.' + b64u(new Uint8Array(sig));
}
async function epicStart(env, url) {
  if (!env.EPIC_CLIENT_ID || !env.EPIC_CLIENT_SECRET) return page('Epic ainda não configurada', 'O administrador ainda não ligou o login da Epic Games.', false);
  const r = String(url.searchParams.get('r') || '');
  if (!returnOk(env, r)) return page('Endereço não permitido', 'Este endereço não está autorizado a usar o login da Epic.', false);
  const nonce = crypto.randomUUID().replace(/-/g, ''), state = nonce + '.' + b64uStr(r);
  const cb = url.origin + '/api/epic/callback';
  const loc = EPIC_AUTH + '?client_id=' + encodeURIComponent(env.EPIC_CLIENT_ID) + '&response_type=code&scope=basic_profile&redirect_uri=' + encodeURIComponent(cb) + '&state=' + encodeURIComponent(state);
  return new Response(null, { status: 302, headers: { location: loc, 'set-cookie': 'epst=' + nonce + '; HttpOnly; Secure; SameSite=Lax; Max-Age=600; Path=/api/epic', 'cache-control': 'no-store' } });
}
async function epicCallback(env, req, url) {
  const state = String(url.searchParams.get('state') || ''), code = String(url.searchParams.get('code') || '');
  const [nonce, r64] = state.split('.');
  const ck = /(?:^|;\s*)epst=([a-f0-9]{32})/.exec(req.headers.get('cookie') || '');
  let r = '';
  try { r = new TextDecoder().decode(Uint8Array.from(atob((r64 || '').replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0))); } catch (e) { r = ''; }
  if (!code || !ck || ck[1] !== nonce || !returnOk(env, r)) return page('Login não concluído', 'O pedido expirou ou não é válido. Volta ao Elementais e tenta outra vez.', false);
  const tr = await fetch(EPIC_TOKEN, { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded', authorization: 'Basic ' + btoa(env.EPIC_CLIENT_ID + ':' + env.EPIC_CLIENT_SECRET) }, body: 'grant_type=authorization_code&code=' + encodeURIComponent(code) + '&scope=basic_profile' });
  if (!tr.ok) { console.log('epic token', tr.status); return page('A Epic recusou o login', 'Não foi possível confirmar a tua conta Epic. Tenta outra vez.', false); }
  const tj = await tr.json();
  let id = String(tj.account_id || '');
  if (!id && tj.id_token) { try { id = JSON.parse(atob(String(tj.id_token).split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).sub || ''; } catch (e) { id = ''; } }
  if (!/^[a-f0-9]{32}$/i.test(id)) return page('Conta Epic inválida', 'A Epic não devolveu uma conta válida.', false);
  let name = '';
  try { const ar = await fetch(EPIC_ACC + '?accountId=' + id, { headers: { authorization: 'Bearer ' + tj.access_token } }); if (ar.ok) { const a = await ar.json(); name = cleanName(a && a[0] && a[0].displayName); } } catch (e) { name = ''; }
  const token = await customToken(env, 'epic_' + id.toLowerCase(), { epic: true });
  return new Response(null, { status: 302, headers: { location: r + '#epic=' + token + '&en=' + encodeURIComponent(name), 'set-cookie': 'epst=; Max-Age=0; Path=/api/epic', 'cache-control': 'no-store' } });
}

const page = (title, msg, ok) => new Response('<!doctype html><html lang="pt"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + esc(title) + '</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0a0524;color:#fff;font:16px system-ui,sans-serif}div{max-width:420px;margin:20px;padding:28px;border-radius:18px;background:linear-gradient(160deg,#1b0c52,#2c1478);border:1px solid #ffd34d;text-align:center}h1{margin:0 0 10px;color:#ffd34d;font-size:24px}p{opacity:.9;line-height:1.5}</style></head><body><div><h1>' + (ok ? '💜 ' : '') + esc(title) + '</h1><p>' + esc(msg) + '</p></div></body></html>', { headers: { 'content-type': 'text/html; charset=utf-8' } });

export default {
  async fetch(req, env) {
    const url = new URL(req.url), p = url.pathname.replace(/\/+$/, '') || '/';
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS });
    try {
      if (p === '/api/public' && req.method === 'GET') return J(await publicInfo(env), 200, { 'cache-control': 'public, max-age=20' });
      if (p === '/api/orders' && req.method === 'POST') return J(await createDonation(env, req));
      if (p === '/api/status' && req.method === 'GET') { const d = await getDoc(env, 'donations/' + String(url.searchParams.get('d') || '').replace(/[^a-f0-9-]/gi, '')); return J({ status: d ? d.data.status : 'UNKNOWN', amount: d ? d.data.amount : null, currency: d ? d.data.currency : null }); }
      if (p === '/api/capture' && req.method === 'POST') { const b = await req.json(); const d = await captureDonation(env, String(b.donationId || ''), null); return J({ status: d.status, amount: d.amount, currency: d.currency }); }
      if (p === '/api/return' && req.method === 'GET') {
        try { const d = await captureDonation(env, String(url.searchParams.get('d') || ''), url.searchParams.get('token')); if (d.status === 'COMPLETED') return page('Obrigado!', 'A tua doação de ' + d.amount + ' ' + d.currency + ' foi confirmada. Já podes fechar esta janela e voltar ao Elementais.', true); return page('Pagamento em análise', 'O PayPal ainda está a confirmar o pagamento. Assim que for confirmado, aparece no Elementais.', true); }
        catch (e) { return page('Não foi possível confirmar', e.message || 'Erro', false); }
      }
      if (p === '/api/cancel' && req.method === 'GET') return page('Doação cancelada', 'Não foi cobrado nada. Podes fechar esta janela e tentar de novo quando quiseres.', false);
      if (p === '/api/webhook' && req.method === 'POST') return J(await webhook(env, req));
      if (p === '/api/epic/start' && req.method === 'GET') return epicStart(env, url);
      if (p === '/api/epic/callback' && req.method === 'GET') return epicCallback(env, req, url);
      if (p === '/' || p === '/api') return J({ app: 'elementais-doacoes', env: env.PAYPAL_ENV === 'live' ? 'live' : 'sandbox' });
      return J({ error: 'nao_encontrado' }, 404);
    } catch (e) {
      if (e instanceof HttpErr) return J({ error: e.code, message: e.message }, e.st);
      console.log('erro', e && e.message, e && e.txt);
      return J({ error: 'erro', message: 'Erro no servidor' }, 500);
    }
  },
};
