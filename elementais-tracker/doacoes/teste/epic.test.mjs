// Teste do login Epic com a Epic SIMULADA (nada sai para a internet).
import { generateKeyPairSync, createVerify } from 'node:crypto';
import assert from 'node:assert/strict';
import worker from '../servidor/index.js';
const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const SA = { client_email: 'x@y.iam.gserviceaccount.com', private_key: privateKey.export({ type: 'pkcs8', format: 'pem' }) };
const env = { EPIC_CLIENT_ID: 'cid', EPIC_CLIENT_SECRET: 'sec', FIREBASE_SA: JSON.stringify(SA), FIREBASE_PROJECT_ID: 'proj' };
const ACC = 'a'.repeat(32);
let seen = [];
globalThis.fetch = async (url, init = {}) => {
  seen.push([String(url), init]);
  if (String(url).startsWith('https://api.epicgames.dev/epic/oauth/v2/token')) {
    assert.equal(init.headers.authorization, 'Basic ' + btoa('cid:sec'));
    return new Response(JSON.stringify(init.body.includes('code=good') ? { access_token: 'AT', account_id: ACC } : { error: 'bad' }), { status: init.body.includes('code=good') ? 200 : 400 });
  }
  if (String(url).startsWith('https://api.epicgames.dev/epic/id/v2/accounts')) return new Response(JSON.stringify([{ accountId: ACC, displayName: 'KingTeste' }]));
  throw new Error('fetch inesperado ' + url);
};
const R = 'https://kingdrakone.github.io/elemental-tracker/';
let r = await worker.fetch(new Request('https://w.dev/api/epic/start?r=' + encodeURIComponent(R)), env);
assert.equal(r.status, 302);
const loc = new URL(r.headers.get('location')); assert.equal(loc.hostname, 'www.epicgames.com'); assert.equal(loc.searchParams.get('client_id'), 'cid');
assert.equal(loc.searchParams.get('redirect_uri'), 'https://w.dev/api/epic/callback');
const state = loc.searchParams.get('state'); const cookie = r.headers.get('set-cookie').split(';')[0];
r = await worker.fetch(new Request('https://w.dev/api/epic/start?r=' + encodeURIComponent('https://evil.example/')), env);
assert.equal(r.status, 200); assert.ok((await r.text()).includes('não está autorizado'));
// callback bom
r = await worker.fetch(new Request('https://w.dev/api/epic/callback?code=good&state=' + encodeURIComponent(state), { headers: { cookie } }), env);
assert.equal(r.status, 302);
const back = r.headers.get('location'); assert.ok(back.startsWith(R + '#epic='));
const tok = back.split('#epic=')[1].split('&')[0]; const [h, b, sg] = tok.split('.');
const ok = createVerify('RSA-SHA256').update(h + '.' + b).verify(publicKey, Buffer.from(sg.replace(/-/g, '+').replace(/_/g, '/'), 'base64'));
assert.ok(ok, 'assinatura');
const pl = JSON.parse(Buffer.from(b, 'base64url').toString()); assert.equal(pl.uid, 'epic_' + ACC); assert.equal(pl.iss, SA.client_email);
assert.ok(pl.exp - pl.iat <= 3600); assert.ok(back.includes('&en=KingTeste'));
// sem cookie / estado errado / código mau
for (const [c, st, ck] of [['good', state, ''], ['good', 'x.y', cookie], ['bad', state, cookie]]) {
  r = await worker.fetch(new Request('https://w.dev/api/epic/callback?code=' + c + '&state=' + encodeURIComponent(st), { headers: ck ? { cookie: ck } : {} }), env);
  assert.equal(r.status, 200, 'deve recusar');
}
console.log('epic: tudo OK');
