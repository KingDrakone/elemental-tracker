"""Dados dos elementais (nomes, números, raridades), partilhados pelo painel e pela sobreposição."""
VN_PT = ["Normal", "Valioso", "Amaldiçoado", "Dourado"]
VN_EN = ["Normal", "Fortune", "Cursed", "Gold"]
RN_EN = {"Raro": "Rare", "Épico": "Epic", "Lendário": "Legendary", "Mítico": "Mythic"}
NUM = {0: 58, 1: 58, 2: 58, 3: 59, 4: 59, 5: 59, 6: 65, 7: 63, 8: 63, 9: 63, 10: 60, 11: 60, 12: 60, 13: 57, 14: 57, 15: 57, 16: 62, 17: 62, 18: 56, 19: 56, 20: 56, 21: 55, 22: 55, 23: 55, 24: 54, 25: 54, 26: 54, 27: 64, 28: 64, 29: 64, 30: 53, 31: 53, 32: 53, 33: 61, 34: 62, 35: 68, 36: 68, 37: 68, 38: 66, 39: 66, 40: 66, 41: 67, 42: 67, 43: 67, 44: 53, 45: 66, 46: 54, 47: 55, 48: 56, 49: 57, 50: 60, 51: 63, 52: 59, 53: 58, 54: 62, 55: 68, 56: 67, 57: 64, 58: 69}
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
VN_INF_PT = ["Normal", "Infinito", "Fora do Tempo", "Dourado", "Gelatinoso", "Galáctico", "Metalizado", "Quack", "Gema", "Cubo", "Congelado"]
VN_INF_EN = ["Normal", "Infinite", "Out of Time", "Golden", "Jelly", "Galactic", "Metallic", "Quack", "Gem", "Cube", "Frozen"]
COR_INF = ["#9fb3d9", "#ff6fd0", "#8b6cff", "#f0b429", "#ec5aa6", "#7a4fd8", "#e9a7ff", "#a98bff", "#d7e6ee", "#7fe0c8", "#7fc8ff"]
_INF_ROWS = [("Specks", 2), ("Stitchup", 2), ("Fixem", 2), ("Burdie", 2), ("Durrry", 2), ("Maddival", 2),
             ("Nox", 3), ("Cammo", 2), ("Dirk", 2), ("Fin", 2)]
INF_ORDEM = [(n, k) for n, q in _INF_ROWS for k in range(q)]     # posição 0..20 = ficheiros refs/inf_01..21.png
INF_ORDEM += [("Água", k) for k in (0, 3, 4, 5, 6, 7, 8)] + [("Fantasma", k) for k in (0, 3, 4, 5, 6)] \
    + [("Peeky Peely", k) for k in (0, 3, 4, 5, 6)]                  # posição 21..37 = inf_22..38 (acrescentados depois)
INF_ORDEM += [("Ar", k) for k in (0, 3, 4, 5, 6)]
INF_ORDEM += [("Seven", k) for k in (0, 3, 4, 5, 6)]
INF_ORDEM += [("Aura", k) for k in (0, 3, 4, 5, 8)]
INF_ORDEM += [("Ponto Zero", k) for k in (0, 3, 4, 5, 6, 7, 8, 9)]
INF_ORDEM += [(n, k) for n in ("Pepp", "Chiri", "Snowbud", "Glitch") for k in (0, 1)]
INF_ORDEM += [("Nox", 10)]                    # posição 69 = inf_70 (Nox Congelado, 19 dez)
INF_ORDEM += [(n, 10) for n in ("Cammo", "Burdie", "Stitchup", "Specks", "Snowbud", "Pepp", "Maddival", "Glitch", "Fixem", "Fin", "Durrry", "Dirk", "Chiri")]   # posição 70..82 = inf_71..83 (Congelado dos restantes 13, 23 dez)
# posição 61..68 = inf_62..69 (17 dez)      # posição 38..60 = inf_39..61 (Ar, Seven, Aura, Ponto Zero: chegaram a 12 dez)
import time as _t
if _t.time() < 1798120800:        # 24 dez 2026 14:00 (Portugal): os 13 Congelado novos só entram depois (reinicia o programa)
    del INF_ORDEM[70:]
TOTAL_INF = len(INF_ORDEM)
# elementais exclusivos da temporada (cartão do Elementário): os 10 originais + os 4 novos (só o Normal) = 25
_TEMP_N = {"Specks", "Stitchup", "Fixem", "Burdie", "Durrry", "Maddival", "Nox", "Cammo", "Dirk", "Fin"}
_TEMP_N2 = {"Pepp", "Chiri", "Snowbud", "Glitch"}
INF_TEMP = {i + 1 for i, (n, k) in enumerate(INF_ORDEM) if (n in _TEMP_N and k != 10) or (n in _TEMP_N2 and k == 0)}
TOTAL_TEMP = len(INF_TEMP)
EXCLUSIVOS = _TEMP_N | _TEMP_N2          # criaturas novas da temporada; as outras voltaram de temporadas anteriores


INF_PT = {"Stitchup": "Médico", "Specks": "Sabichinho", "Fixem": "Mecânico", "Burdie": "Piupiu", "Durrry": "Durr",
          "Maddival": "Cavaleiro", "Cammo": "Guerrilheiro", "Dirk": "Sombrio",
          "Pepp": "Pimento", "Chiri": "Pompom", "Snowbud": "Nevuxo", "Glitch": "Bugado"}


NUM_INF = {'Specks': 71, 'Stitchup': 72, 'Fixem': 73, 'Burdie': 74, 'Durrry': 76, 'Maddival': 75, 'Nox': 70, 'Cammo': 77, 'Dirk': 78, 'Fin': 79, 'Pepp': 80, 'Chiri': 81, 'Snowbud': 82, 'Glitch': 83, 'Água': 1, 'Fantasma': 5, 'Peeky Peely': 24, 'Ar': 17, 'Seven': 18, 'Aura': 14, 'Ponto Zero': 11}          # número oficial no jogo (igual em todas as temporadas)


def descricao_inf(i, en=False):
    n, k = INF_ORDEM[i]
    num = NUM_INF.get(n)
    if not en:
        n = INF_PT.get(n, n)
    if num:
        n = "#%d %s" % (num, n)
    return "%s (%s)" % (n, (VN_INF_EN if en else VN_INF_PT)[k])
