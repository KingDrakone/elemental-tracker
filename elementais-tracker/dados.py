"""Dados dos elementais (nomes, números, raridades), partilhados pelo painel e pela sobreposição."""
VN_PT = ["Normal", "Valioso", "Amaldiçoado", "Dourado"]
VN_EN = ["Normal", "Fortune", "Cursed", "Gold"]
RN_EN = {"Raro": "Rare", "Épico": "Epic", "Lendário": "Legendary", "Mítico": "Mythic"}
NUM = {32: 1, 30: 2, 31: 3, 26: 5, 24: 6, 25: 7, 23: 9, 21: 10, 22: 11, 20: 13, 18: 14, 19: 15, 15: 17, 13: 18, 14: 19, 2: 21, 0: 22, 1: 23, 5: 25, 3: 26, 4: 27, 12: 29, 10: 30, 11: 31, 34: 37, 16: 38, 17: 39, 9: 41, 7: 42, 8: 43, 29: 49, 27: 50, 28: 51, 33: 57, 6: 58, 35: 53, 36: 54, 37: 55, 38: 33, 39: 34, 40: 35, 41: 45, 42: 46, 43: 47, 44: 4, 45: 36, 46: 8, 47: 12, 48: 16, 49: 20, 50: 32, 51: 44, 52: 28, 53: 24, 54: 40, 55: 56, 56: 48, 57: 52, 58: 59}
PT = {"Squiplash": 'Mô Lusco', "Halfpeel'd": 'Descascadinho', 'Re-Pete': 'Repetácio', "Barry O'Fish": 'Barrilson', 'Wayfinder': 'Localizador', 'Chester': 'Baunardo', 'Exmarks': 'Xisconde', 'Kelper': 'Apatilda', "Lil' Squibbly": 'Polvitozinho', "Lil' Flacko": 'Flacko Jr.', "Lil' Uzi Vert Jr.": "Lil' Uzi Vert Jr.", 'Transponder Snail': 'Caracol Telepático', 'Doces Sonhos': 'Bons Sonhos', 'Ponto Zee': 'Ponto Zee', 'Plundarrgh': 'Moedonho', 'Mini Miku': 'Mini Miku', 'Mô Lusco': 'Mô Lusco', 'Oscar II': 'Oscar II'}
VN = VN_PT
CORES = {"Raro": "#4d9bff", "Épico": "#b565ff", "Lendário": "#ffb02e", "Mítico": "#ff5a5a"}
RARS = [
    ("Raro", [("Halfpeel'd", [32, 30, 31, 44]), ("Re-Pete", [26, 24, 25, 46]), ("Barry O'Fish", [23, 21, 22, 47]), ("Wayfinder", [20, 18, 19, 48])]),
    ("Épico", [("Chester", [15, 13, 14, 49]), ("Exmarks", [5, 3, 4, 52]), ("Kelper", [2, 0, 1, 53]), ("Lil' Squibbly", [12, 10, 11, 50])]),
    ("Lendário", [("Lil' Flacko", [34, 16, 17, 54]), ("Lil' Uzi Vert Jr.", [9, 7, 8, 51]), ("Transponder Snail", [33]), ("Squiplash", [38, 39, 40, 45]), ("Oscar II", [41, 42, 43, 56])]),
    ("Mítico", [("Doces Sonhos", [6]), ("Plundarrgh", [29, 27, 28, 57]), ("Mini Miku", [35, 36, 37, 55]), ("Ponto Zee", [58])]),
]
INFO = {}
for rar, grupos in RARS:
    for nome, idx in grupos:
        for k, i in enumerate(idx):
            INFO[i] = (nome, k, rar)
TOTAL = len(INFO)
ORDEM = [i for _, grupos in RARS for _, idx in grupos for i in idx]   # ordem da grelha


def nome_l(n, en=False):
    """Nome do elemental no idioma pedido (n é o nome em inglês do jogo)."""
    if n == "Doces Sonhos":
        return "Sweet Dreams" if en else "Bons Sonhos"
    return n if en else PT.get(n, n)


def descricao(i, en=False):
    """'#57 Caracol Telepático (Normal)' para o índice i (0-based)."""
    n, k, r = INFO[i]
    vn = VN_EN if en else VN_PT
    return "%s%s (%s)" % ("#%d " % NUM[i] if i in NUM else "", nome_l(n, en), vn[k])


# ---- Temporada Infinito (Capítulo 8 Temporada 1): 38 elementais, marcados na página (o rastreador não os reconhece no ecrã)
VN_INF_PT = ["Normal", "Infinito", "Fora do Tempo", "Dourado", "Gelatinoso", "Galáctico", "Metalizado", "Quack", "Gema", "Cubo"]
VN_INF_EN = ["Normal", "Infinite", "Out of Time", "Golden", "Jelly", "Galactic", "Metallic", "Quack", "Gem", "Cube"]
COR_INF = ["#9fb3d9", "#ff6fd0", "#8b6cff", "#f0b429", "#ec5aa6", "#7a4fd8", "#e9a7ff", "#a98bff", "#d7e6ee", "#7fe0c8"]
_INF_ROWS = [("Specks", 2), ("Stitchup", 2), ("Fixem", 2), ("Burdie", 2), ("Durrry", 2), ("Maddival", 2),
             ("Nox", 3), ("Cammo", 2), ("Dirk", 2), ("Fin", 2)]
INF_ORDEM = [(n, k) for n, q in _INF_ROWS for k in range(q)]     # posição 0..20 = ficheiros refs/inf_01..21.png
INF_ORDEM += [("Água", k) for k in (0, 3, 4, 5, 6, 7, 8)] + [("Fantasma", k) for k in (0, 3, 4, 5, 6)] \
    + [("Peeky Peely", k) for k in (0, 3, 4, 5, 6)]                  # posição 21..37 = inf_22..38 (acrescentados depois)
INF_ORDEM += [("Ar", k) for k in (0, 3, 4, 5, 6)]
INF_ORDEM += [("Seven", k) for k in (0, 3, 4, 5, 6)]
INF_ORDEM += [("Aura", k) for k in (0, 3, 4, 5, 8)]
INF_ORDEM += [("Ponto Zero", k) for k in (0, 3, 4, 5, 6, 7, 8, 9)]      # posição 38..60 = inf_39..61 (Ar, Seven, Aura, Ponto Zero: chegaram a 12 dez)
TOTAL_INF = len(INF_ORDEM)


INF_PT = {"Stitchup": "Médico", "Specks": "Sabichinho", "Fixem": "Mecânico", "Burdie": "Piupiu", "Durrry": "Durr",
          "Maddival": "Cavaleiro", "Cammo": "Guerrilheiro", "Dirk": "Sombrio"}


def descricao_inf(i, en=False):
    n, k = INF_ORDEM[i]
    if not en:
        n = INF_PT.get(n, n)
    return "%s (%s)" % (n, (VN_INF_EN if en else VN_INF_PT)[k])
