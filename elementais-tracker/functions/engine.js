'use strict';
/* Motor puro do sistema de niveis (sem Firebase): facil de testar. */

function needFor(n, curve) {            /* XP para ir do nivel n ao n+1 */
  const o = curve.over && curve.over[n];
  if (o > 0) return Math.round(o);
  const k = n - 1;
  return Math.max(1, Math.round(curve.base + curve.lin * k + curve.quad * k * k));
}
function totalFor(level, curve) {       /* XP total para chegar a esse nivel */
  let t = 0;
  for (let n = 1; n < level; n++) t += needFor(n, curve);
  return t;
}
function levelFromXp(xp, curve, max) {
  let lv = 1, left = xp;
  while (lv < max) { const nd = needFor(lv, curve); if (left < nd) break; left -= nd; lv++; }
  return lv;
}
function progress(xp, curve, max) {
  const lv = levelFromXp(xp, curve, max);
  if (lv >= max) return { lv, cur: 0, need: 0, pct: 100 };
  const cur = xp - totalFor(lv, curve), need = needFor(lv, curve);
  return { lv, cur, need, pct: Math.min(100, Math.floor(cur * 100 / need)) };
}

/* datas no fuso horario escolhido (evita duplicar recompensas por mudar de fuso do aparelho) */
function dayKey(ms, tz) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms));
}
function dayNum(k) { const [y, m, d] = k.split('-').map(Number); return Math.round(Date.UTC(y, m - 1, d) / 864e5); }
function numDay(n) { return new Date(n * 864e5).toISOString().slice(0, 10); }
function weekKey(ms, tz) { const n = dayNum(dayKey(ms, tz)); const dow = (n + 3) % 7; return numDay(n - dow); } /* segunda-feira */
function monthKey(ms, tz) { return dayKey(ms, tz).slice(0, 7); }
function streakNext(st, today) {
  const last = st && st.last, cur = (st && st.cur) || 0;
  if (last === today) return { cur, last, isNew: false };
  const c = last && dayNum(today) - dayNum(last) === 1 ? cur + 1 : 1;
  return { cur: c, last: today, isNew: true };
}

function newPlayer(now) {
  return { xp: 0, lv: 0, ach: {}, titles: [], inv: {}, eq: {}, st: { last: '', cur: 0, best: 0 },
    stats: {}, day: { k: '', ev: {}, axp: 0 }, wk: { k: '', ev: {}, xp: 0 }, mo: { k: '', xp: 0 },
    once: {}, claimed: {}, susp: false, lastTradeTs: 0, lastColT: 0, likeBase: 0, cr: now, lastCall: 0 };
}
function newWallet() { return { bal: 0, inn: 0, out: 0 }; }

function rollPeriods(P, now, tz) {       /* abre o dia/semana/mes novo quando mudam */
  const d = dayKey(now, tz), w = weekKey(now, tz), m = monthKey(now, tz);
  if (P.day.k !== d) P.day = { k: d, ev: {}, axp: 0 };
  if (P.wk.k !== w) P.wk = { k: w, ev: {}, xp: 0 };
  if (P.mo.k !== m) P.mo = { k: m, xp: 0 };
}
function addXp(P, n) { P.xp += n; P.wk.xp += n; P.mo.xp += n; }
function addCoins(W, txs, n, type, desc) {
  if (!n) return;
  if (n > 0) { W.bal += n; W.inn += n; } else { W.bal += n; W.out -= n; }
  txs.push({ amt: n, type, desc, bal: W.bal });
}
function giveReward(P, W, txs, notes, r, why) {
  if (r.coins) { addCoins(W, txs, r.coins, 'reward', why); notes.coins += r.coins; }
  if (r.xp) { addXp(P, r.xp); notes.xp += r.xp; }
  if (r.title && P.titles.indexOf(r.title) < 0) { P.titles.push(r.title); notes.titles.push(r.title); }
  if (r.item && !P.inv[r.item]) { P.inv[r.item] = 1; notes.items.push(r.item); }
}
function condMet(c, P) {
  if (!c) return false;
  if (c.type === 'level') return P.lv >= c.value;
  if (c.type === 'streak') return P.st.best >= c.value;
  if (c.type === 'stat') return (P.stats[c.stat] || 0) >= c.value;
  return false;
}
/* sobe de nivel, entrega recompensas e desbloqueia medalhas ate estabilizar */
function settle(P, W, S, achs, now, txs, notes) {
  for (let pass = 0; pass < 8; pass++) {
    let ch = false;
    const nl = levelFromXp(P.xp, S.curve, S.maxLevel);
    while (P.lv < nl) {
      P.lv++; ch = true; notes.levelUps.push(P.lv);
      const r = S.levelRewards[P.lv]; if (r) giveReward(P, W, txs, notes, r, 'Nível ' + P.lv);
    }
    for (const a of achs) {
      if (!a.on || P.ach[a.id] || !condMet(a.cond, P)) continue;
      P.ach[a.id] = now; ch = true; notes.ach.push(a.id);
      if (a.reward) giveReward(P, W, txs, notes, a.reward, 'Medalha: ' + a.name);
    }
    if (!ch) break;
  }
}
function newNotes() { return { xp: 0, coins: 0, levelUps: [], ach: [], titles: [], items: [] }; }

module.exports = { needFor, totalFor, levelFromXp, progress, dayKey, dayNum, weekKey, monthKey, streakNext,
  newPlayer, newWallet, rollPeriods, addXp, addCoins, giveReward, settle, newNotes };
