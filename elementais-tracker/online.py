"""Contador anónimo de pessoas online.

Cada aparelho (PC ou telemóvel) envia, de 2 em 2 minutos, um código aleatório de 12 letras/números (sem nome, perfil nem coleção)
para um canal público do ntfy.sh. O número de pessoas online é o de códigos diferentes vistos nos últimos 5 minutos.
Pode ser desligado em Definições ("Contador de pessoas online"). Se a internet falhar, o contador simplesmente não aparece."""
import json, os, re, secrets, threading, time, urllib.request

CANAL = "https://ntfy.sh/elementais-online-v1"
INTERVALO = 120
JANELA = "5m"
_ID = re.compile(r"^[0-9a-f]{12}$")
ESTADO = {"n": None}


def novo_id():
    return secrets.token_hex(6)


def _pedido(url, dados=None):
    req = urllib.request.Request(url, data=dados, method="POST" if dados is not None else "GET",
                                 headers={"User-Agent": "Elementais-Tracker", "Cache": "yes"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8", "replace")


def enviar(i):
    _pedido(CANAL, i.encode("ascii"))


def contar(texto):
    """Número de códigos diferentes nas linhas JSON devolvidas pelo ntfy (ignora lixo)."""
    ids = set()
    for linha in (texto or "").splitlines():
        try:
            o = json.loads(linha)
        except Exception:
            continue
        m = str(o.get("message", "")).strip() if isinstance(o, dict) and o.get("event") == "message" else ""
        if _ID.match(m):
            ids.add(m)
        if len(ids) >= 100000:
            break
    return len(ids)


def ler():
    return contar(_pedido(CANAL + "/json?poll=1&since=" + JANELA))


def vigiar(cfg_ler, cfg_guardar, parar, log=None):
    """Thread: enquanto 'online' estiver ligado nas definições, envia o código e lê quantos estão online."""
    def _correr():
        while not parar.is_set():
            try:
                c = cfg_ler()
                if c.get("online", True):
                    i = c.get("online_id", "")
                    if not _ID.match(str(i)):
                        i = novo_id()
                        cfg_guardar(online_id=i)
                    enviar(i)
                    ESTADO["n"] = ler()
                else:
                    ESTADO["n"] = None
            except Exception:
                ESTADO["n"] = None
            parar.wait(INTERVALO)
    t = threading.Thread(target=_correr, daemon=True)
    t.start()
    return t
