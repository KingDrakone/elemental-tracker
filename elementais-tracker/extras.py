"""Extras do painel: histórico, estatísticas, em falta, desfazer, backup, imagem para partilhar e atualização automática."""
import base64, io, json, os, shutil, tempfile, threading, time, zipfile

import dados, perfis

AQUI = os.path.dirname(os.path.abspath(__file__))
HIST = os.path.join(AQUI, "historico.json")
PASTA_EXP = os.path.join(AQUI, "exportar")
PASTA_PART = os.path.join(AQUI, "partilhas")
SESSAO = {"inicio": time.time(), "n": 0, "c": 0}
_L = threading.Lock()
# ficheiros do utilizador que a atualização nunca toca
DADOS_UTILIZADOR = {"config.json", "elementais.json", "perfis.json", "historico.json", "pendentes.json"}
PASTAS_UTILIZADOR = {"perfis", "copias", "falhas", "novos", "exportar", "partilhas", "capturas", "__pycache__", ".git"}


def _ler():
    try:
        with open(HIST, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _pid():
    try:
        return perfis.ativo()["id"]
    except Exception:
        return "x"


def registar(tipo, i):
    """tipo 'n' (elemental novo) ou 'c' (coroa X1); i = número do elemental como o rastreador o usa (>100 = Infinito)."""
    with _L:
        d = _ler()
        d.setdefault(_pid(), []).append([int(time.time()), tipo, int(i)])
        d[_pid()] = d[_pid()][-3000:]
        perfis.escrever_atomico(HIST, d, indent=None)
        SESSAO[tipo] = SESSAO.get(tipo, 0) + 1


def historico():
    return _ler().get(_pid(), [])


def desfazer(tracker):
    """Anula o último elemental (ou coroa) registado pelo rastreador. Devolve o texto do que foi anulado, ou ''."""
    with _L:
        d = _ler()
        h = d.get(_pid(), [])
        if not h:
            return ""
        _, tipo, i = h.pop()
        d[_pid()] = h
        perfis.escrever_atomico(HIST, d, indent=None)
    if tipo in SESSAO and SESSAO[tipo] > 0:
        SESSAO[tipo] -= 1
    inf = i > 100
    n = i - 100 if inf else i
    if inf:
        lista, dom = tracker.ler_inf(), tracker.ler_infdom()
        if tipo == "n":
            lista = [x for x in lista if x != n]
            dom = [x for x in dom if x != n]
        else:
            dom = [x for x in dom if x != n]
        tracker.guardar(tracker.ler_estado(), None, lista, dom)
        return dados.descricao_inf(n - 1)
    lista, dom = tracker.ler_estado(), tracker.ler_dominados()
    if tipo == "n":
        lista = [x for x in lista if x != n]
        dom = [x for x in dom if x != n]
    else:
        dom = [x for x in dom if x != n]
    tracker.guardar(lista, dom)
    return dados.descricao(n - 1)


def estatisticas(achados, en=False):
    h = historico()
    hoje0 = time.mktime(time.strptime(time.strftime("%Y-%m-%d"), "%Y-%m-%d"))
    dias = []
    for k in range(13, -1, -1):
        a = hoje0 - k * 86400
        b = a + 86400
        n = sum(1 for t, tp, _ in h if tp == "n" and a <= t < b)
        dias.append({"d": time.strftime("%d/%m", time.localtime(a)), "n": n})
    return {
        "hoje": dias[-1]["n"], "semana": sum(x["n"] for x in dias[-7:]), "dias": dias,
        "registados": sum(1 for _, tp, _ in h if tp == "n"), "coroas_reg": sum(1 for _, tp, _ in h if tp == "c"),
        "sessao_n": SESSAO["n"], "sessao_c": SESSAO["c"], "sessao_min": int((time.time() - SESSAO["inicio"]) // 60),
        "pode_desfazer": bool(h),
    }


def em_falta(achados, en=False):
    """[{nome: raridade, itens: ['#12 Nome (Variante)', ...]}] só com o que ainda não tens (Caçadores de Tesouro)."""
    out = []
    a = set(achados)
    for rar, grupos in dados.RARS:
        itens = [dados.descricao(i, en) for _, idx in grupos for i in idx if i not in a]
        out.append({"nome": dados.RN_EN.get(rar, rar) if en else rar, "itens": itens})
    return out


# ---------------------------------------------------------------- backup
def exportar(tracker):
    pf = perfis.ativo()
    corpo = {"formato": "elementais-backup", "v": 1, "perfil": pf["nome"], "data": time.strftime("%Y-%m-%d %H:%M:%S"),
             "found": tracker.ler_estado(), "dominated": tracker.ler_dominados(), "inf": tracker.ler_inf(),
             "infdom": tracker.ler_infdom(), "extra": tracker.ler_extra(), "historico": historico()}
    os.makedirs(PASTA_EXP, exist_ok=True)
    nome = "".join(c for c in pf["nome"] if c.isalnum() or c in " -_")[:20].strip() or "perfil"
    f = os.path.join(PASTA_EXP, "elementais %s %s.json" % (nome, time.strftime("%Y-%m-%d %H%M")))
    perfis.escrever_atomico(f, corpo, indent=1)
    return f


def importar(tracker, d):
    """Repõe a coleção do perfil ativo a partir de um backup. Devolve (ok, nº de elementais)."""
    if not isinstance(d, dict) or d.get("formato") != "elementais-backup":
        return False, 0

    def lim(k, mx):
        r = []
        for x in d.get(k, []) or []:
            try:
                x = int(x)
            except Exception:
                continue
            if 1 <= x <= mx and x not in r:
                r.append(x)
        return r
    found, dom, inf, infdom = lim("found", tracker.TOTAL), lim("dominated", tracker.TOTAL), lim("inf", 70), lim("infdom", 70)
    extra = tracker._extra_valido(d.get("extra")) if d.get("extra") else None
    tracker.guardar(found, dom, inf, infdom, extra)
    h = []
    for r in (d.get("historico") or [])[-3000:]:
        try:
            h.append([int(r[0]), "c" if r[1] == "c" else "n", int(r[2])])
        except Exception:
            pass
    with _L:
        x = _ler()
        x[_pid()] = h
        perfis.escrever_atomico(HIST, x, indent=None)
    return True, len(found) + len(inf)


def abrir_pasta(p):
    try:
        if os.name == "nt":
            os.startfile(p)
    except Exception:
        pass


# ---------------------------------------------------------------- imagem para partilhar
def guardar_imagem(url_dados):
    """Recebe 'data:image/png;base64,...' do painel e guarda em partilhas/. Devolve o caminho."""
    if not isinstance(url_dados, str) or not url_dados.startswith("data:image/png;base64,"):
        raise ValueError("imagem inválida")
    raw = base64.b64decode(url_dados.split(",", 1)[1], validate=False)
    if len(raw) > 10_000_000 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("imagem inválida")
    os.makedirs(PASTA_PART, exist_ok=True)
    f = os.path.join(PASTA_PART, "colecao %s.png" % time.strftime("%Y-%m-%d %H%M%S"))
    with open(f, "wb") as fh:
        fh.write(raw)
    return f


# ---------------------------------------------------------------- atualização automática
def atualizar(url, log, versao_esperada=None):
    """Descarrega o zip do GitHub e copia os ficheiros novos por cima (sem tocar nos teus dados). Devolve True se correu bem."""
    import urllib.request
    try:
        log("A descarregar a atualização…")
        tmp = tempfile.mkdtemp(prefix="elementais-upd-")
        zp = os.path.join(tmp, "u.zip")
        if url.startswith("file://") or os.path.isfile(url):
            shutil.copyfile(url.replace("file://", ""), zp)
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "elementais-tracker"})
            with urllib.request.urlopen(req, timeout=60) as r, open(zp, "wb") as o:
                shutil.copyfileobj(r, o)
        with zipfile.ZipFile(zp) as z:
            if z.testzip() is not None:
                raise RuntimeError("zip danificado")
            z.extractall(os.path.join(tmp, "x"))
        raiz = None
        for dp, dn, fn in os.walk(os.path.join(tmp, "x")):
            if "iniciar.py" in fn and "tracker.py" in fn:
                raiz = dp
                break
        if not raiz:
            raise RuntimeError("pacote sem os ficheiros do programa")
        n = 0
        for dp, dn, fn in os.walk(raiz):
            rel = os.path.relpath(dp, raiz)
            partes = [] if rel == "." else rel.split(os.sep)
            if partes and partes[0] in PASTAS_UTILIZADOR:
                dn[:] = []
                continue
            dn[:] = [d for d in dn if not (not partes and d in PASTAS_UTILIZADOR)]
            for f in fn:
                if not partes and f in DADOS_UTILIZADOR:
                    continue
                dest = os.path.join(AQUI, *partes, f)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                try:
                    if os.path.isfile(dest) and open(dest, "rb").read() == open(os.path.join(dp, f), "rb").read():
                        continue
                    shutil.copyfile(os.path.join(dp, f), dest)
                    n += 1
                except PermissionError:
                    pass            # ficheiro em uso (ex.: Instalar.bat); o resto continua
        shutil.rmtree(tmp, ignore_errors=True)
        log("Atualização instalada (%d ficheiros). Fecha e abre o programa para usar a versão nova." % n)
        return True
    except Exception as e:
        log("Não consegui atualizar: %s" % str(e)[:100], "erro")
        return False
