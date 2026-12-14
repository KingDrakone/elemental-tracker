"""EXPERIMENTAL: quando uma partida acaba, procura no ficheiro .replay do Fortnite referências aos elementais.
Os replays são comprimidos/cifrados: esta leitura pode não encontrar nada. Nunca altera a coleção; só escreve no registo
e guarda um relatório em replays/ (para se poder melhorar a leitura com um ficheiro real)."""
import json, os, re, threading, time

import dados

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA_REL = os.path.join(AQUI, "replays")
ESTABILIZAR = 20          # segundos sem alterações = partida terminada
MAX_BYTES = 400 * 1024 * 1024


def pasta_demos():
    base = os.environ.get("LOCALAPPDATA") or ""
    return os.path.join(base, "FortniteGame", "Saved", "Demos") if base else ""


def nomes():
    """{nome a procurar (minúsculas): nome mostrado} com os nomes em inglês e português dos elementais."""
    r = {}
    for n in {v[0] for v in dados.INFO.values()}:
        for x in (n, dados.nome_l(n, False)):
            if len(x) >= 5:
                r[x.lower()] = dados.nome_l(n, False)
    return r


def analisar(caminho):
    """Devolve {'bytes': n, 'mencoes': {nome: vezes}, 'cabecalho': bool}."""
    alvo = nomes()
    pads = []
    for k in alvo:
        pads.append((k, re.compile(re.escape(k.encode("utf-8")), re.I)))
        pads.append((k, re.compile(re.escape(k.encode("utf-16le")), re.I)))
    cont, total, cab = {}, 0, False
    with open(caminho, "rb") as f:
        cab = f.read(4) == b"\x2f\x0d\x2b\x1d"          # número mágico dos .replay do Unreal
        f.seek(0)
        resto = b""
        while total < MAX_BYTES:
            bloco = f.read(4 * 1024 * 1024)
            if not bloco:
                break
            total += len(bloco)
            dados_ = resto + bloco
            for k, p in pads:
                n = len(p.findall(dados_))
                if n:
                    cont[alvo[k]] = cont.get(alvo[k], 0) + n
            resto = bloco[-64:]
    return {"bytes": total, "cabecalho": cab, "mencoes": cont}


def relatorio(caminho, res):
    os.makedirs(PASTA_REL, exist_ok=True)
    f = os.path.join(PASTA_REL, "relatorio %s.json" % time.strftime("%Y-%m-%d %H%M%S"))
    with open(f, "w", encoding="utf-8") as fh:
        json.dump({"ficheiro": os.path.basename(caminho), **res}, fh, ensure_ascii=False, indent=1)
    return f


def vigiar(log, ligado, pasta=None, passo=5):
    """Corre numa thread: quando um .replay novo (ou alterado) fica parado ESTABILIZAR segundos, analisa-o."""
    visto, feitos = {}, {}
    primeira = True
    while True:
        time.sleep(passo)
        try:
            d = pasta or pasta_demos()
            if not ligado() or not d or not os.path.isdir(d):
                primeira = True
                continue
            agora = time.time()
            for n in os.listdir(d):
                if not n.lower().endswith(".replay"):
                    continue
                p = os.path.join(d, n)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                sig = (st.st_mtime, st.st_size)
                if primeira:
                    feitos[p] = sig                # o que já existia ao ligar não é analisado
                    continue
                if visto.get(p) != sig:
                    visto[p] = sig
                    continue
                if feitos.get(p) == sig or agora - st.st_mtime < ESTABILIZAR:
                    continue
                feitos[p] = sig
                try:
                    log("Replay: a ler '%s'…" % n)
                    res = analisar(p)
                    relatorio(p, res)
                    if res["mencoes"]:
                        top = ", ".join("%s ×%d" % kv for kv in sorted(res["mencoes"].items(), key=lambda x: -x[1])[:8])
                        log("Replay lido. Referências a elementais (não contadas na coleção): " + top)
                    else:
                        log("Replay lido: não encontrei elementais (o ficheiro é cifrado; relatório guardado na pasta 'replays').")
                except Exception as e:
                    log("Replay: erro a ler (%s)." % str(e)[:80], "erro")
            primeira = False
        except Exception:
            pass
