'use strict';
/* Valores iniciais. Tudo isto fica guardado no Firestore na primeira utilizacao e o administrador pode alterar. */

const SETTINGS = {
  tz: 'Europe/Lisbon',
  maxLevel: 500,
  curve: { base: 30, lin: 3, quad: 0.01, over: {} },   /* XP do nivel n ao n+1 = base + lin*(n-1) + quad*(n-1)^2 */
  dailyXpCap: 400,                                      /* maximo de XP por atividades num dia (missoes e sequencia ficam de fora) */
  minGapMs: 700,                                        /* espera minima entre chamadas do mesmo jogador */
  /* atividades: xp, coins, perDay (vezes por dia que pagam) ou once (so uma vez na vida) */
  xp: {
    first_open: { xp: 50, coins: 20, once: true },
    profile:    { xp: 40, coins: 10, once: true },
    open:       { xp: 10, coins: 2,  perDay: 1 },
    view:       { xp: 5,  coins: 0,  perDay: 3 },
    update:     { xp: 8,  coins: 0,  perDay: 3 },
    trade:      { xp: 25, coins: 5,  perDay: 2 },
    like:       { xp: 3,  coins: 0,  perDay: 10 }       /* por gosto recebido de outra pessoa */
  },
  streak: {                                             /* recompensa ao chegar a N dias seguidos */
    1:  { coins: 5,   xp: 10 },
    3:  { coins: 30 },
    7:  { coins: 70,  xp: 100 },
    14: { coins: 150, xp: 150 },
    30: { coins: 300, xp: 300, title: 'persistente' }
  },
  levelRewards: {
    1:   { title: 'iniciante' },
    5:   { coins: 100 },
    10:  { title: 'explorador' },
    20:  { coins: 150, item: 'emb_estrela' },
    30:  { coins: 250 },
    50:  { title: 'veterano' },
    75:  { coins: 400, item: 'emb_elite' },
    100: { title: 'lendario', coins: 500 },
    150: { coins: 800, item: 'fx_brilho' },
    200: { coins: 1000, item: 'emb_epico' },
    300: { title: 'mestre', coins: 1500 },
    400: { coins: 2500, item: 'fx_lendario' },
    500: { title: 'supremo', coins: 5000, item: 'emb_supremo' }
  }
};

const TITLES = {
  iniciante:   { name: 'Iniciante',          rarity: 'comum',   on: true },
  explorador:  { name: 'Explorador',         rarity: 'incomum', on: true },
  veterano:    { name: 'Veterano',           rarity: 'raro',    on: true },
  lendario:    { name: 'Lendário',           rarity: 'lendario',on: true },
  mestre:      { name: 'Mestre',             rarity: 'epico',   on: true },
  supremo:     { name: 'Elemental Supremo',  rarity: 'mitico',  on: true },
  persistente: { name: 'Persistente',        rarity: 'epico',   on: true },
  mercador:    { name: 'Mercador de Elementais', rarity: 'raro', on: true }
};

const ACHIEVEMENTS = {
  primeiro_passo: { name: 'Primeiro Passo', desc: 'Alcança o nível 5.',   ico: '👣', rarity: 'comum',    cond: { type: 'level', value: 5 },   reward: { coins: 20 }, on: true },
  explorador:     { name: 'Explorador',     desc: 'Alcança o nível 10.',  ico: '🧭', rarity: 'incomum',  cond: { type: 'level', value: 10 },  reward: { coins: 40 }, on: true },
  veterano:       { name: 'Veterano',       desc: 'Alcança o nível 50.',  ico: '🛡️', rarity: 'raro',     cond: { type: 'level', value: 50 },  reward: { coins: 150 }, on: true },
  lendario:       { name: 'Lendário',       desc: 'Alcança o nível 100.', ico: '🏆', rarity: 'lendario', cond: { type: 'level', value: 100 }, reward: { coins: 300 }, on: true },
  mestre:         { name: 'Mestre',         desc: 'Alcança o nível 300.', ico: '💎', rarity: 'epico',    cond: { type: 'level', value: 300 }, reward: { coins: 800 }, on: true },
  supremo:        { name: 'Elemental Supremo', desc: 'Alcança o nível 500.', ico: '👑', rarity: 'mitico', cond: { type: 'level', value: 500 }, reward: { coins: 3000 }, on: true },
  colecionador:   { name: 'Colecionador',   desc: 'Atualiza a tua coleção em 25 dias diferentes.', ico: '📚', rarity: 'raro', cond: { type: 'stat', stat: 'updateDays', value: 25 }, reward: { coins: 100 }, on: true },
  participante:   { name: 'Participante',   desc: 'Faz uma contribuição válida na Troca de Elementais.', ico: '🤝', rarity: 'incomum', cond: { type: 'stat', stat: 'trades', value: 1 }, reward: { coins: 30, title: 'mercador' }, on: true },
  sequencia7:     { name: 'Semana Perfeita', desc: 'Entra 7 dias seguidos.', ico: '🔥', rarity: 'epico', cond: { type: 'streak', value: 7 }, reward: { coins: 50 }, on: true }
};

const MISSIONS = {
  d_entrar:   { kind: 'daily',  name: 'Entrar no aplicativo',   desc: 'Abre o Elementais hoje.',            ev: 'open',   n: 1, xp: 15, coins: 5,  on: true },
  d_colecao:  { kind: 'daily',  name: 'Consultar a coleção',    desc: 'Vê a tua coleção 2 vezes.',          ev: 'view',   n: 2, xp: 15, coins: 5,  on: true },
  d_atualizar:{ kind: 'daily',  name: 'Atualizar a coleção',    desc: 'Marca ou desmarca elementais e deixa sincronizar.', ev: 'update', n: 1, xp: 20, coins: 5, on: true },
  d_troca:    { kind: 'daily',  name: 'Participar na Troca',    desc: 'Faz uma publicação válida na Troca de Elementais.', ev: 'trade', n: 1, xp: 30, coins: 10, on: true },
  w_diarias:  { kind: 'weekly', name: 'Missões diárias',        desc: 'Conclui 5 missões diárias esta semana.', ev: 'missions_done', n: 5, xp: 120, coins: 40, on: true },
  w_troca:    { kind: 'weekly', name: 'Semana de trocas',       desc: 'Participa na Troca em 3 ocasiões esta semana.', ev: 'trade', n: 3, xp: 100, coins: 40, on: true },
  w_atividade:{ kind: 'weekly', name: 'Meta de atividade',      desc: 'Entra no aplicativo em 5 dias desta semana.', ev: 'open_days', n: 5, xp: 100, coins: 30, on: true }
};

/* itens da loja: ico = emoji; c1/c2 = cores. cat: avatar | frame | title | medal | emblem | theme | fx */
const ITEMS = {
  av_fogo:   { cat: 'avatar', name: 'Avatar Fogo',      desc: 'Um elemental em chamas.',   ico: '🔥', rarity: 'comum',   price: 60,  on: true },
  av_agua:   { cat: 'avatar', name: 'Avatar Água',      desc: 'Calmo como o mar.',         ico: '💧', rarity: 'comum',   price: 60,  on: true },
  av_terra:  { cat: 'avatar', name: 'Avatar Terra',     desc: 'Forte como a rocha.',       ico: '🌱', rarity: 'comum',   price: 60,  on: true },
  av_pato:   { cat: 'avatar', name: 'Avatar Pato',      desc: 'Quack!',                    ico: '🦆', rarity: 'incomum', price: 120, on: true },
  av_fantasma:{cat: 'avatar', name: 'Avatar Fantasma',  desc: 'Quase invisível.',          ico: '👻', rarity: 'raro',    price: 250, on: true },
  av_rei:    { cat: 'avatar', name: 'Avatar Rei',       desc: 'Coroa à vista.',            ico: '👑', rarity: 'epico',   price: 600, on: true },
  av_dragao: { cat: 'avatar', name: 'Avatar Dragão',    desc: 'Raro e temido.',            ico: '🐉', rarity: 'lendario',price: 1500,on: true },
  fr_bronze: { cat: 'frame',  name: 'Moldura Bronze',   desc: 'Moldura simples.',          c1: '#b87333', c2: '#6b3f12', rarity: 'comum',   price: 80,  on: true },
  fr_azul:   { cat: 'frame',  name: 'Moldura Azul',     desc: 'Brilho azul gelado.',       c1: '#3fa9ff', c2: '#1b3f9e', rarity: 'incomum', price: 160, on: true },
  fr_roxa:   { cat: 'frame',  name: 'Moldura Roxa',     desc: 'Energia roxa.',             c1: '#b46cff', c2: '#4a1b9e', rarity: 'raro',    price: 320, on: true },
  fr_ouro:   { cat: 'frame',  name: 'Moldura Dourada',  desc: 'Para campeões.',            c1: '#ffd34d', c2: '#a8730a', rarity: 'epico',   price: 700, on: true },
  fr_mitica: { cat: 'frame',  name: 'Moldura Mítica',   desc: 'Cores que mudam.',          c1: '#ff4fd8', c2: '#25e2f5', rarity: 'mitico',  price: 2500,on: true },
  ti_cacador:{ cat: 'title',  name: 'Título Caçador de Raros', desc: 'Mostra que procuras os raros.', val: 'Caçador de Raros', rarity: 'raro', price: 200, on: true },
  ti_coleciona:{cat:'title',  name: 'Título Colecionador Nato', desc: 'Para quem junta tudo.', val: 'Colecionador Nato', rarity: 'epico', price: 450, on: true },
  me_cristal:{ cat: 'medal',  name: 'Medalha Cristal',  desc: 'Medalha de coleção.',       ico: '💠', rarity: 'raro',    price: 220, on: true },
  me_chama:  { cat: 'medal',  name: 'Medalha Chama',    desc: 'Medalha ardente.',          ico: '🏅', rarity: 'epico',   price: 500, on: true },
  emb_estrela:{cat: 'emblem', name: 'Emblema Estrela',  desc: 'Oferta do nível 20.',       ico: '⭐', rarity: 'incomum', price: 0,   on: true, gift: true },
  emb_elite: { cat: 'emblem', name: 'Emblema Elite',    desc: 'Oferta do nível 75.',       ico: '🎖️', rarity: 'raro',    price: 0,   on: true, gift: true },
  emb_epico: { cat: 'emblem', name: 'Emblema Épico',    desc: 'Oferta do nível 200.',      ico: '🔱', rarity: 'epico',   price: 0,   on: true, gift: true },
  emb_supremo:{cat: 'emblem', name: 'Emblema Supremo',  desc: 'Exclusivo do nível 500.',   ico: '🌟', rarity: 'mitico',  price: 0,   on: true, gift: true },
  emb_raio:  { cat: 'emblem', name: 'Emblema Raio',     desc: 'Energia pura.',             ico: '⚡', rarity: 'incomum', price: 140, on: true },
  th_futurista:{cat:'theme',  name: 'Tema Futurista',   desc: 'Aplica o tema Futurista à página.', theme: 'futurista', rarity: 'raro', price: 300, on: true },
  th_infinito:{ cat: 'theme', name: 'Tema Infinito',    desc: 'Aplica o tema Infinito à página.',  theme: 'infinito',  rarity: 'epico', price: 650, on: true },
  fx_brilho: { cat: 'fx',     name: 'Efeito Brilho',    desc: 'Brilho suave no perfil.',   fx: 'glow',    rarity: 'epico',    price: 0,   on: true, gift: true },
  fx_faiscas:{ cat: 'fx',     name: 'Efeito Faíscas',   desc: 'Faíscas à volta do perfil.',fx: 'spark',   rarity: 'raro',     price: 400, on: true },
  fx_lendario:{cat: 'fx',     name: 'Efeito Lendário',  desc: 'Aura dourada.',             fx: 'gold',    rarity: 'lendario', price: 0,   on: true, gift: true }
};

module.exports = { SETTINGS, TITLES, ACHIEVEMENTS, MISSIONS, ITEMS };
