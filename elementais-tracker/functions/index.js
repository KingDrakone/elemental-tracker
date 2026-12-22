'use strict';
/* Elementais Fortnite - Niveis e Recompensas (servidor).
   O cliente NUNCA decide XP, moedas, niveis ou compras: so pede uma acao e o servidor valida e paga. */
const { onCall, HttpsError } = require('firebase-functions/v2/https');
const { setGlobalOptions } = require('firebase-functions/v2');
const admin = require('firebase-admin');
const E = require('./engine');
const D = require('./defaults');

admin.initializeApp();
const db = admin.firestore();
const TS = admin.firestore.FieldValue.serverTimestamp;
setGlobalOptions({ region: 'europe-west1', maxInstances: 10 });

const ADMIN_EMAIL = 'patrickmartinspecorari@gmail.com';
const CATS = ['avatar', 'frame', 'title', 'medal', 'emblem', 'theme', 'fx'];
const RAR = ['comum', 'incomum', 'raro', 'epico', 'lendario', 'mitico'];
const SLOT_OF = { avatar: 'avatar', frame: 'frame', title: 'title', emblem: 'emblem', theme: 'theme', fx: 'fx', medal: 'medal' };

const C = (n) => db.collection(n);
const fail = (c, m) => { throw new HttpsError(c, m); };

/* ---------- configuracao e catalogos (com cache curto) ---------- */
let cache = { at: 0 };
async function seedIfNeeded() {
  const meta = C('gameSettings').doc('meta');
  if ((await meta.get()).exists) return;
  const b = db.batch();
  b.set(C('gameSettings').doc('main'), D.SETTINGS);
  for (const [col, obj] of [['titles', D.TITLES], ['achievements', D.ACHIEVEMENTS], ['missions', D.MISSIONS], ['rewardItems', D.ITEMS]])
    for (const id of Object.keys(obj)) b.set(C(col).doc(id), obj[id]);
  b.set(meta, { seeded: true, ts: TS() });
  await b.commit();
}
async function load() {
  if (Date.now() - cache.at < 30000 && cache.S) return cache;
  await seedIfNeeded();
  const [m, t, a, ms, it] = await Promise.all([C('gameSettings').doc('main').get(), C('titles').get(), C('achievements').get(), C('missions').get(), C('rewardItems').get()]);
  const S = Object.assign({}, D.SETTINGS, m.data() || {});
  S.curve = Object.assign({}, D.SETTINGS.curve, S.curve || {});
  const list = (s) => s.docs.map((d) => Object.assign({ id: d.id }, d.data()));
  const map = (s) => { const o = {}; s.docs.forEach((d) => { o[d.id] = d.data(); }); return o; };
  cache = { at: Date.now(), S, titles: map(t), achs: list(a), missions: map(ms), items: map(it) };
  return cache;
}
const dropCache = () => { cache = { at: 0 }; };

/* ---------- identidade ---------- */
function who(req) {
  const a = req.auth;
  if (!a) fail('unauthenticated', 'Inicia sessão (pode ser anónima).');
  const p = a.token && a.token.firebase && a.token.firebase.sign_in_provider;
  if (p !== 'anonymous' && p !== 'google.com') fail('permission-denied', 'Tipo de conta não permitido.');
  return a.uid;
}
function needAdmin(req) {
  const a = req.auth, t = a && a.token;
  if (!(t && t.firebase && t.firebase.sign_in_provider === 'google.com' && t.email_verified === true && t.email === ADMIN_EMAIL))
    fail('permission-denied', 'Só o administrador.');
  return a.uid;
}

/* ---------- ler/escrever o estado de um jogador dentro de uma transacao ---------- */
const refs = (u) => ({ P: C('playerProgress').doc(u), W: C('playerWallets').doc(u), L: C('leaderboard').doc(u), S: C('dailyStreaks').doc(u), N: C('prof').doc(u) });

async function readState(tx, u) {
  const r = refs(u);
  const [p, w, n] = await Promise.all([tx.get(r.P), tx.get(r.W), tx.get(r.N)]);
  const now = Date.now();
  const P = p.exists ? Object.assign(E.newPlayer(now), p.data()) : E.newPlayer(now);
  const W = w.exists ? Object.assign(E.newWallet(), w.data()) : E.newWallet();
  const name = n.exists && n.data().n ? n.data().n : 'Jogador ' + u.slice(0, 4);
  return { r, P, W, name };
}
function writeState(tx, u, st, txs, now) {
  const { r, P, W, name } = st;
  tx.set(r.P, Object.assign({}, P, { ts: TS() }));
  tx.set(r.W, Object.assign({}, W, { ts: TS() }));
  tx.set(r.S, { cur: P.st.cur, best: P.st.best, last: P.st.last, ts: TS() });
  if (P.susp) tx.delete(r.L);
  else tx.set(r.L, { n: name, lv: P.lv, xp: P.xp, med: Object.keys(P.ach).length, av: P.eq.avatar || '', fr: P.eq.frame || '',
    ti: P.eq.title || '', wk: P.wk.k, wxp: P.wk.xp, mk: P.mo.k, mxp: P.mo.xp, ts: TS() });
  txs.forEach((t) => tx.set(C('coinTransactions').doc(), { u, amt: t.amt, type: t.type, desc: String(t.desc).slice(0, 120), bal: t.bal, ts: TS() }));
}
function pub(P, W, notes) {
  return { lv: P.lv, xp: P.xp, bal: W.bal, notes };
}
function gap(P, S, now) {
  if (now - P.lastCall < S.minGapMs) fail('resource-exhausted', 'Devagar: espera um instante.');
  P.lastCall = now;
}

/* paga uma atividade respeitando os limites (dentro da transacao) */
function payAction(P, W, S, key, txs, notes) {
  const cfg = S.xp[key]; if (!cfg) return false;
  if (cfg.once) { if (P.once[key]) return false; P.once[key] = 1; }
  else if ((P.day.ev['pay_' + key] || 0) >= (cfg.perDay || 1)) return false;
  let xp = cfg.xp || 0;
  const room = Math.max(0, S.dailyXpCap - P.day.axp);
  xp = Math.min(xp, room);
  if (!cfg.once) P.day.ev['pay_' + key] = (P.day.ev['pay_' + key] || 0) + 1;
  if (xp > 0) { E.addXp(P, xp); P.day.axp += xp; notes.xp += xp; }
  if (cfg.coins) { E.addCoins(W, txs, cfg.coins, 'earn', 'Atividade: ' + key); notes.coins += cfg.coins; }
  return xp > 0 || !!cfg.coins;
}
const bump = (P, ev, n) => { n = n || 1; P.day.ev[ev] = (P.day.ev[ev] || 0) + n; P.wk.ev[ev] = (P.wk.ev[ev] || 0) + n; };

/* ======================= acoes do jogador ======================= */
const ACTIONS = ['open', 'view', 'update', 'profile', 'trade', 'likes'];

exports.lpAction = onCall({ cors: true }, async (req) => {
  const u = who(req);
  const a = String((req.data && req.data.a) || '');
  if (ACTIONS.indexOf(a) < 0) fail('invalid-argument', 'Ação desconhecida.');
  const cat = await load();
  const S = cat.S;

  /* leituras fora da transacao (so servem para validar; a decisao final e dentro) */
  let prep = {};
  if (a === 'update') { const s = await C('users').doc(u).get(); prep.colT = s.exists ? +s.data().t || 0 : 0; }
  if (a === 'profile') { const s = await C('prof').doc(u).get(); prep.ok = s.exists && typeof s.data().n === 'string' && s.data().n.length >= 2; }
  if (a === 'trade') {
    const q = await C('posts').where('a', '==', u).orderBy('ts', 'desc').limit(1).get();
    const d = q.empty ? null : q.docs[0].data();
    prep.postTs = d && d.st === 'ok' && d.ts ? d.ts.toMillis() : 0;
  }
  if (a === 'likes') {
    const q = await C('posts').where('a', '==', u).orderBy('ts', 'desc').limit(20).get();
    let total = 0;
    const mine = await Promise.all(q.docs.map((d) => d.ref.collection('likes').doc(u).get()));
    q.docs.forEach((d, i) => { total += Math.max(0, (+d.data().lk || 0) - (mine[i].exists ? 1 : 0)); });
    prep.likes = total;
  }

  return db.runTransaction(async (tx) => {
    const st = await readState(tx, u);
    const { P, W } = st;
    const now = Date.now();
    if (P.susp) fail('permission-denied', 'Conta suspensa.');
    gap(P, S, now);
    E.rollPeriods(P, now, S.tz);
    const txs = [], notes = E.newNotes();
    let paid = false;

    if (a === 'open') {
      if (!P.once.first_open) { paid = payAction(P, W, S, 'first_open', txs, notes) || paid; }
      if (!P.day.ev.open) {                                  /* primeira abertura do dia */
        bump(P, 'open'); P.wk.ev.open_days = (P.wk.ev.open_days || 0) + 1;
        const sn = E.streakNext(P.st, P.day.k);
        P.st = { last: sn.last, cur: sn.cur, best: Math.max(P.st.best, sn.cur) };
        P.stats.openDays = (P.stats.openDays || 0) + 1;
        paid = payAction(P, W, S, 'open', txs, notes) || paid;
        const sr = S.streak[P.st.cur];
        if (sr) { E.giveReward(P, W, txs, notes, sr, 'Sequência de ' + P.st.cur + ' dias'); paid = true; }
      }
    } else if (a === 'view') {
      bump(P, 'view'); P.stats.views = (P.stats.views || 0) + 1;
      paid = payAction(P, W, S, 'view', txs, notes);
    } else if (a === 'update') {
      if (prep.colT > P.lastColT) {
        P.lastColT = prep.colT; bump(P, 'update');
        if (!P.day.ev.upd_day) { P.day.ev.upd_day = 1; P.stats.updateDays = (P.stats.updateDays || 0) + 1; }
        paid = payAction(P, W, S, 'update', txs, notes);
      }
    } else if (a === 'profile') {
      if (prep.ok) paid = payAction(P, W, S, 'profile', txs, notes);
    } else if (a === 'trade') {
      if (prep.postTs > P.lastTradeTs) {
        P.lastTradeTs = prep.postTs; bump(P, 'trade'); P.stats.trades = (P.stats.trades || 0) + 1;
        paid = payAction(P, W, S, 'trade', txs, notes);
      }
    } else if (a === 'likes') {
      const delta = Math.max(0, prep.likes - P.likeBase);
      if (prep.likes !== P.likeBase) P.likeBase = prep.likes;   /* tambem acompanha quando descem */
      const cfg = S.xp.like || { xp: 0, coins: 0, perDay: 0 };
      const left = Math.max(0, (cfg.perDay || 0) - (P.day.ev.pay_like || 0));
      const n = Math.min(delta, left);
      if (n > 0) {
        P.day.ev.pay_like = (P.day.ev.pay_like || 0) + n;
        const xp = Math.min((cfg.xp || 0) * n, Math.max(0, S.dailyXpCap - P.day.axp));
        if (xp) { E.addXp(P, xp); P.day.axp += xp; notes.xp += xp; }
        if (cfg.coins) { E.addCoins(W, txs, cfg.coins * n, 'earn', 'Gostos recebidos'); notes.coins += cfg.coins * n; }
        P.stats.likes = (P.stats.likes || 0) + n; paid = true;
      }
    }
    E.settle(P, W, S, cat.achs, now, txs, notes);
    writeState(tx, u, st, txs, now);
    return Object.assign(pub(P, W, notes), { paid });
  });
});

/* ======================= missoes ======================= */
exports.lpClaimMission = onCall({ cors: true }, async (req) => {
  const u = who(req);
  const id = String((req.data && req.data.id) || '');
  const cat = await load(); const S = cat.S;
  const m = cat.missions[id];
  if (!m || !m.on) fail('not-found', 'Missão inexistente.');
  return db.runTransaction(async (tx) => {
    const st = await readState(tx, u);
    const { P, W } = st; const now = Date.now();
    if (P.susp) fail('permission-denied', 'Conta suspensa.');
    gap(P, S, now);
    E.rollPeriods(P, now, S.tz);
    const per = m.kind === 'weekly' ? P.wk : P.day;
    if (P.claimed[id] === per.k) fail('already-exists', 'Já recebeste esta recompensa.');
    if ((per.ev[m.ev] || 0) < m.n) fail('failed-precondition', 'A missão ainda não está completa.');
    P.claimed[id] = per.k;
    const txs = [], notes = E.newNotes();
    if (m.kind === 'daily') { P.wk.ev.missions_done = (P.wk.ev.missions_done || 0) + 1; P.stats.missions = (P.stats.missions || 0) + 1; }
    E.giveReward(P, W, txs, notes, { xp: m.xp, coins: m.coins }, 'Missão: ' + m.name);
    E.settle(P, W, S, cat.achs, now, txs, notes);
    tx.set(C('playerMissions').doc(u + '_' + id + '_' + per.k), { u, m: id, p: per.k, xp: m.xp || 0, coins: m.coins || 0, ts: TS() });
    writeState(tx, u, st, txs, now);
    return pub(P, W, notes);
  });
});

/* ======================= loja ======================= */
exports.lpBuy = onCall({ cors: true }, async (req) => {
  const u = who(req);
  const id = String((req.data && req.data.id) || '');
  const cat = await load(); const S = cat.S;
  const it = cat.items[id];
  if (!it || !it.on) fail('not-found', 'Item inexistente.');
  if (it.gift) fail('failed-precondition', 'Este item só se ganha por nível.');
  return db.runTransaction(async (tx) => {
    const st = await readState(tx, u);
    const { P, W } = st; const now = Date.now();
    if (P.susp) fail('permission-denied', 'Conta suspensa.');
    gap(P, S, now);
    if (P.inv[id]) fail('already-exists', 'Já tens este item.');
    if (it.minLv && P.lv < it.minLv) fail('failed-precondition', 'Precisas do nível ' + it.minLv + '.');
    const price = Math.max(0, Math.floor(+it.price || 0));
    if (W.bal < price) fail('failed-precondition', 'Moedas insuficientes.');
    const txs = [];
    E.addCoins(W, txs, -price, 'spend', 'Loja: ' + it.name);
    P.inv[id] = 1;
    if (it.cat === 'title' && it.val && P.titles.indexOf(it.val) < 0) P.titles.push(it.val);
    tx.set(C('playerInventory').doc(u + '_' + id), { u, id, cat: it.cat, price, ts: TS() });
    const notes = E.newNotes();
    E.settle(P, W, S, cat.achs, now, txs, notes);
    writeState(tx, u, st, txs, now);
    return pub(P, W, notes);
  });
});

exports.lpEquip = onCall({ cors: true }, async (req) => {
  const u = who(req);
  const slot = String((req.data && req.data.slot) || ''), id = (req.data && req.data.id) || null;
  if (!SLOT_OF[slot]) fail('invalid-argument', 'Ranhura inválida.');
  const cat = await load(); const S = cat.S;
  return db.runTransaction(async (tx) => {
    const st = await readState(tx, u);
    const { P, W } = st; const now = Date.now();
    if (P.susp) fail('permission-denied', 'Conta suspensa.');
    gap(P, S, now);
    if (id === null) delete P.eq[slot];
    else {
      const sid = String(id);
      if (slot === 'title' && !cat.items[sid] && cat.titles[sid]) {           /* titulo de nivel/medalha */
        if (P.titles.indexOf(sid) < 0) fail('permission-denied', 'Título não desbloqueado.');
        P.eq.title = sid;
      } else {
        const it = cat.items[sid];
        if (!it || it.cat !== slot) fail('invalid-argument', 'Item inválido para esta ranhura.');
        if (!P.inv[sid]) fail('permission-denied', 'Ainda não tens este item.');
        P.eq[slot] = sid;
      }
    }
    writeState(tx, u, st, [], now);
    return { eq: P.eq };
  });
});

/* ======================= administracao ======================= */
const num = (v, lo, hi) => { v = +v; if (!isFinite(v) || v < lo || v > hi) fail('invalid-argument', 'Número fora do intervalo.'); return v; };
const str = (v, max) => { v = String(v == null ? '' : v).trim(); if (v.length > max) fail('invalid-argument', 'Texto demasiado longo.'); return v; };
const rarity = (v) => { if (RAR.indexOf(v) < 0) fail('invalid-argument', 'Raridade inválida.'); return v; };
const reward = (r) => { r = r || {}; const o = {}; if (r.coins) o.coins = num(r.coins, 0, 1e6); if (r.xp) o.xp = num(r.xp, 0, 1e6); if (r.title) o.title = str(r.title, 40); if (r.item) o.item = str(r.item, 40); return o; };

const CLEAN = {
  rewardItems: (d) => { const o = { cat: CATS.indexOf(d.cat) >= 0 ? d.cat : fail('invalid-argument', 'Categoria inválida.'), name: str(d.name, 60), desc: str(d.desc, 160),
    rarity: rarity(d.rarity), price: num(d.price, 0, 1e7), on: d.on !== false, gift: !!d.gift };
    ['ico', 'val', 'theme', 'fx', 'c1', 'c2'].forEach((k) => { if (d[k]) o[k] = str(d[k], 40); });
    if (d.minLv) o.minLv = num(d.minLv, 1, 500); return o; },
  achievements: (d) => { const c = d.cond || {}; if (['level', 'streak', 'stat'].indexOf(c.type) < 0) fail('invalid-argument', 'Condição inválida.');
    const cond = { type: c.type, value: num(c.value, 1, 1e6) }; if (c.type === 'stat') cond.stat = str(c.stat, 30);
    return { name: str(d.name, 60), desc: str(d.desc, 160), ico: str(d.ico, 8), rarity: rarity(d.rarity), cond, reward: reward(d.reward), on: d.on !== false }; },
  missions: (d) => ({ kind: d.kind === 'weekly' ? 'weekly' : 'daily', name: str(d.name, 60), desc: str(d.desc, 160), ev: str(d.ev, 30), n: num(d.n, 1, 1000), xp: num(d.xp || 0, 0, 1e5), coins: num(d.coins || 0, 0, 1e5), on: d.on !== false }),
  titles: (d) => ({ name: str(d.name, 40), rarity: rarity(d.rarity), on: d.on !== false })
};

exports.lpAdmin = onCall({ cors: true }, async (req) => {
  const adm = needAdmin(req);
  const op = String((req.data && req.data.op) || ''), d = (req.data && req.data.d) || {};
  const log = async (extra) => C('adminLogs').add({ by: req.auth.token.email, uid: adm, op, args: JSON.stringify(d).slice(0, 1500), ts: TS(), extra: extra || '' });
  const cat = await load(); const S0 = cat.S;
  let out = { ok: true };

  if (op === 'settings') {
    const s = {};
    if (d.curve) s.curve = { base: num(d.curve.base, 1, 1e6), lin: num(d.curve.lin, 0, 1e5), quad: num(d.curve.quad, 0, 1e3), over: {} };
    if (d.curve && d.curve.over) Object.keys(d.curve.over).slice(0, 500).forEach((k) => { s.curve.over[num(k, 1, 499)] = num(d.curve.over[k], 1, 1e7); });
    if (d.xp) { s.xp = {}; Object.keys(d.xp).forEach((k) => { const v = d.xp[k]; s.xp[str(k, 20)] = { xp: num(v.xp || 0, 0, 1e5), coins: num(v.coins || 0, 0, 1e5), ...(v.once ? { once: true } : { perDay: num(v.perDay || 1, 1, 1000) }) }; }); }
    if (d.dailyXpCap != null) s.dailyXpCap = num(d.dailyXpCap, 0, 1e6);
    if (d.levelRewards) { s.levelRewards = {}; Object.keys(d.levelRewards).forEach((k) => { s.levelRewards[num(k, 1, 500)] = reward(d.levelRewards[k]); }); }
    if (d.streak) { s.streak = {}; Object.keys(d.streak).forEach((k) => { s.streak[num(k, 1, 3650)] = reward(d.streak[k]); }); }
    if (d.tz) { try { E.dayKey(Date.now(), d.tz); } catch (e) { fail('invalid-argument', 'Fuso inválido.'); } s.tz = d.tz; }
    await C('gameSettings').doc('main').set(s, { merge: true });
  } else if (op === 'upsert') {
    const col = String(d.col || ''), id = str(d.id, 40).replace(/[^A-Za-z0-9_]/g, '');
    if (!CLEAN[col] || !id) fail('invalid-argument', 'Coleção ou id inválidos.');
    await C(col).doc(id).set(CLEAN[col](d.data || {}));
  } else if (op === 'disable') {                                  /* nunca apaga: so desliga, para nao estragar compras */
    const col = String(d.col || ''), id = str(d.id, 40);
    if (!CLEAN[col]) fail('invalid-argument', 'Coleção inválida.');
    await C(col).doc(id).set({ on: d.on === true }, { merge: true });
  } else if (op === 'grant') {
    const uid = str(d.uid, 60), xp = num(d.xp || 0, -1e6, 1e6), coins = num(d.coins || 0, -1e6, 1e6), why = str(d.reason, 120);
    if (!uid || why.length < 4) fail('invalid-argument', 'Indica o jogador e o motivo.');
    out = await db.runTransaction(async (tx) => {
      const st = await readState(tx, uid); const { P, W } = st; const now = Date.now();
      E.rollPeriods(P, now, S0.tz);
      const txs = [], notes = E.newNotes();
      if (xp) { E.addXp(P, xp); if (P.xp < 0) P.xp = 0; notes.xp = xp; }
      if (coins) { if (W.bal + coins < 0) fail('failed-precondition', 'Saldo ficaria negativo.'); E.addCoins(W, txs, coins, 'admin', 'Correção do administrador: ' + why); }
      if (P.lv > 0) { const nl = E.levelFromXp(P.xp, S0.curve, S0.maxLevel); if (nl < P.lv) P.lv = nl; }
      E.settle(P, W, S0, cat.achs, now, txs, notes);
      writeState(tx, uid, st, txs, now);
      return pub(P, W, notes);
    });
  } else if (op === 'suspend') {
    const uid = str(d.uid, 60), on = d.on === true;
    await db.runTransaction(async (tx) => {
      const st = await readState(tx, uid); st.P.susp = on; st.P.suspWhy = on ? str(d.reason, 120) : '';
      writeState(tx, uid, st, [], Date.now());
    });
  } else if (op === 'player') {
    const uid = str(d.uid, 60);
    const [p, w, t] = await Promise.all([C('playerProgress').doc(uid).get(), C('playerWallets').doc(uid).get(), C('coinTransactions').where('u', '==', uid).orderBy('ts', 'desc').limit(30).get()]);
    out = { P: p.data() || null, W: w.data() || null, tx: t.docs.map((x) => { const o = x.data(); o.ts = o.ts && o.ts.toMillis(); return o; }) };
  } else fail('invalid-argument', 'Operação desconhecida.');

  dropCache();
  await log();
  return out;
});
