"""Definições partilhadas (guardadas em config.json): painel, sobreposições e página."""
import json, os

CAMINHO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
PADRAO = {
    "opacidade": 0.6,        # 0.1 a 1 (a página também a muda)
    "tamanho": 100,          # % do overlay do jogo
    "idioma": "pt",          # pt | en  (overlays)
    "overlay_jogo": True,
    "temporada": "infinito",  # infinito (83, marcados na página) | tesouro (59, reconhecidos no ecrã)
    "temp_v3": False,        # interno: passa uma vez o overlay para "infinito"
    "celular": False,        # True: a página fica acessível no celular pelo Wi-Fi de casa (http://IP-do-PC:8765/pagina)
    "replay": False,         # EXPERIMENTAL: ler o .replay quando a partida acaba
    "online": True,          # contador anónimo de pessoas online (envia um código aleatório, sem dados teus)
    "online_id": "",         # código aleatório deste aparelho
    "versao_vista": "",      # última versão cujas novidades já foste mostradas
    "som": True,             # som curto quando é reconhecido um elemental novo (Windows)
    "notificar": True,       # aviso do Windows quando é reconhecido um elemental novo
    "estilo": "completo",    # completo (grelha + cartão) | simples (só contador + cartão)
    "rastreio": True,
    "obs": True,
    "monitor": 1,
    "verificar_texto": False,  # exigir o texto "FOI PARA A COLEÇÃO" (menos falsos, mas pode falhar com algumas placas)
    "placa_modo": 0,         # qualidade da placa: 0 automático (4K60 → 4K30 → 1080p60 → 1080p30) | 1 4K60 | 2 1080p60 | 3 1080p30
    "camara": 0,             # 0 = ler o ecrã do PC; 1..4 = placa de captura (consola ligada ao PC)
    "x": 20,
    "y": 140,
    "abrir_painel": True,    # abrir o painel (janela) ao iniciar
    "abrir_pagina": False,   # abrir a página numa janela ao iniciar o painel
    "auto_perfil": True,     # troca de perfil sozinho quando mudas de conta no Fortnite
    "bloqueado": True,       # True: os cliques passam para o jogo; False: podes arrastar o overlay
}


def _limpa(c):
    c["opacidade"] = min(1.0, max(0.1, float(c["opacidade"])))
    c["tamanho"] = int(min(200, max(50, int(c["tamanho"]))))
    c["idioma"] = c["idioma"] if c["idioma"] in ("pt", "en") else "pt"
    c["temporada"] = c["temporada"] if c["temporada"] in ("infinito", "tesouro") else "infinito"
    c["estilo"] = c["estilo"] if c["estilo"] in ("completo", "simples") else "completo"
    c["monitor"] = max(1, int(c["monitor"]))
    c["camara"] = min(9, max(0, int(c["camara"])))
    c["placa_modo"] = min(3, max(0, int(c["placa_modo"])))
    c["x"], c["y"] = int(c["x"]), int(c["y"])
    for k in ("overlay_jogo", "rastreio", "obs", "bloqueado", "auto_perfil", "abrir_pagina", "abrir_painel", "celular", "notificar", "som", "replay", "online"):
        c[k] = bool(c[k])
    return c


_CACHE = {"sig": None, "c": None}


def _assinatura():
    try:
        st = os.stat(CAMINHO)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def ler():
    """Definições. Só volta a ler o ficheiro quando ele muda (é chamada muitas vezes por segundo)."""
    sig = _assinatura()
    if _CACHE["c"] is not None and sig == _CACHE["sig"]:
        return dict(_CACHE["c"])
    c = dict(PADRAO)
    try:
        with open(CAMINHO, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            c.update({k: v for k, v in d.items() if k in PADRAO})
    except Exception:
        pass
    try:
        if not c.get("temp_v3"):         # atualização: o overlay volta a mostrar só a temporada atual (uma só vez)
            c["temporada"] = "infinito"
        c = _limpa(c)
    except Exception:
        c = dict(PADRAO)
    _CACHE["sig"], _CACHE["c"] = sig, dict(c)
    return c


def guardar(**novos):
    c = ler()
    c.update({k: v for k, v in novos.items() if k in PADRAO})
    c["temp_v3"] = True
    c = _limpa(c)
    _CACHE["c"] = None
    try:
        with open(CAMINHO, "w", encoding="utf-8") as f:
            json.dump(c, f, indent=1)
    except Exception:
        pass
    _CACHE["c"] = None
    return c
