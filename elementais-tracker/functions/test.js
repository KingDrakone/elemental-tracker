'use strict';
const assert = require('assert');
const E = require('./engine'); const D = require('./defaults');
const S = JSON.parse(JSON.stringify(D.SETTINGS));
const achs = Object.keys(D.ACHIEVEMENTS).map((id) => Object.assign({ id }, D.ACHIEVEMENTS[id]));

/* curva */
assert.strictEqual(E.needFor(1, S.curve), 30);
assert.strictEqual(E.levelFromXp(0, S.curve, 500), 1);
assert.strictEqual(E.levelFromXp(29, S.curve, 500), 1);
assert.strictEqual(E.levelFromXp(30, S.curve, 500), 2);
assert.strictEqual(E.levelFromXp(1e12, S.curve, 500), 500);
const t100 = E.totalFor(100, S.curve); assert.strictEqual(E.levelFromXp(t100, S.curve, 500), 100); assert.strictEqual(E.levelFromXp(t100 - 1, S.curve, 500), 99);
const pr = E.progress(E.totalFor(10, S.curve) + 5, S.curve, 500); assert.strictEqual(pr.lv, 10); assert.strictEqual(pr.cur, 5);
console.log('XP total ate nivel 100:', t100, ' ate 500:', E.totalFor(500, S.curve));

/* datas e fuso */
const tz = 'Europe/Lisbon';
assert.strictEqual(E.dayKey(Date.UTC(2026, 11, 22, 23, 30), tz), '2026-12-22');
assert.strictEqual(E.dayKey(Date.UTC(2026, 6, 22, 23, 30), tz), '2026-07-23');      /* verao: UTC+1 */
assert.strictEqual(E.weekKey(Date.UTC(2026, 11, 22, 12), tz), '2026-12-21');          /* terca -> segunda */
assert.strictEqual(E.weekKey(Date.UTC(2026, 11, 20, 12), tz), '2026-12-14');          /* domingo */
assert.strictEqual(E.monthKey(Date.UTC(2027, 0, 1, 0, 0), tz), '2027-01');
assert.deepStrictEqual(E.streakNext({ last: '2026-12-21', cur: 3 }, '2026-12-22'), { cur: 4, last: '2026-12-22', isNew: true });
assert.strictEqual(E.streakNext({ last: '2026-12-22', cur: 3 }, '2026-12-22').isNew, false);
assert.strictEqual(E.streakNext({ last: '2026-12-19', cur: 9 }, '2026-12-22').cur, 1);
assert.strictEqual(E.streakNext({ last: '2026-12-31', cur: 2 }, '2027-01-01').cur, 3);

/* subir de nivel + recompensas + medalhas, sem duplicar */
const P = E.newPlayer(1), W = E.newWallet(); const txs = [], notes = E.newNotes();
E.rollPeriods(P, Date.UTC(2026, 11, 22), tz);
E.settle(P, W, S, achs, 1, txs, notes);
assert.strictEqual(P.lv, 1); assert.ok(P.titles.includes('iniciante'));
E.addXp(P, E.totalFor(10, S.curve));
E.settle(P, W, S, achs, 2, txs, notes);
assert.strictEqual(P.lv, 10);
assert.strictEqual(W.bal, 100 + 20 + 40);                          /* nivel 5 (100) + medalhas 5 (20) e 10 (40) */
assert.ok(P.titles.includes('explorador') && P.ach.primeiro_passo && P.ach.explorador);
const before = JSON.stringify([P, W]);
E.settle(P, W, S, achs, 3, [], E.newNotes());
assert.strictEqual(JSON.stringify([P, W]), before);               /* repetir nao paga outra vez */
assert.strictEqual(W.bal, W.inn - W.out);
/* varios niveis de uma vez */
E.addXp(P, E.totalFor(100, S.curve));
E.settle(P, W, S, achs, 4, [], E.newNotes());
assert.strictEqual(P.lv, 100); assert.ok(P.titles.includes('lendario') && P.inv.emb_elite && P.inv.emb_estrela);
/* semana: mudar de dia limpa contadores diarios */
P.day.ev.open = 1; E.rollPeriods(P, Date.UTC(2026, 11, 23), tz); assert.strictEqual(P.day.ev.open, undefined);
console.log('todos os testes passaram');
