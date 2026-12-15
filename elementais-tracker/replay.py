"""EXPERIMENTAL: quando uma partida acaba, procura no ficheiro .replay do Fortnite referências aos elementais.
Os replays são comprimidos/cifrados: esta leitura pode não encontrar nada. Nunca altera a coleção; só escreve no registo
e guarda um relatório em replays/ (para se poder melhorar a leitura com um ficheiro real)."""
import json, os, re, threading, time

import dados

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA_REL = os.path.join(AQUI, "replays")
ESTABILIZAR = 20          # segundos sem alterações = partida terminada
MAX_BYTES = 400 * 1024 * 1024


# nome do sprite no jogo -> nome na coleção (Infinito)
SPRITES = {"BookwyrmSprite": "Sabichinho", "TriageSprite": "Médico", "MotorheadSprite": "Mecânico", "BurdeeSprite": "Piupiu",
           "ForageableSprite": "Durr", "KnightSprite": "Cavaleiro", "NoxSprite": "Nox", "AssassinSprite": "Guerrilheiro",
           "Water": "Água", "GhostSprite": "Fantasma", "PeelySprite": "Peeky Peely", "AirSprite": "Ar"}
VARIANTES = {"base": "Normal", "a": "Normal", "i": "Infinito", "gold": "Dourado", "candy": "Gelatinoso", "galaxy": "Galáctico",
             "metal": "Metalizado", "chrome": "Metalizado", "quack": "Quack", "gem": "Gema", "cube": "Cubo"}
FERRAMENTA = ("replay", "ChestCounter.exe")


def indice(esd):
    """'ESD_Water_Variant_Base' -> n.º (1-61) do elemental Infinito, ou None se ainda não o conheço."""
    m = re.match(r"ESD_(\w+?)_Variant_(\w+)$", esd or "")
    if not m:
        return None
    nome, var = SPRITES.get(m.group(1)), None
    v = m.group(2).lower()
    for k, val in VARIANTES.items():
        if v == k or (len(k) > 2 and v.startswith(k)):
            var = val
            break
    if not nome or not var:
        return None
    alvo = "(%s)" % var
    for i in range(dados.TOTAL_INF):
        d = dados.descricao_inf(i)
        if nome in d and d.endswith(alvo):
            return i + 1
    return None


def ferramenta():
    for base in (AQUI, os.path.dirname(AQUI)):
        p = os.path.join(base, *FERRAMENTA)
        if os.path.isfile(p):
            return p
    return None


PROPOSTAS = os.path.join(PASTA_REL, "propostas.json")


def ler_propostas():
    try:
        with open(PROPOSTAS, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"ficheiro": "", "itens": []}


def limpar_propostas():
    try:
        os.remove(PROPOSTAS)
    except OSError:
        pass


def ler_com_ferramenta(exe, replay_f, log):
    """Corre o ChestCounter.exe --elementais; guarda os elementais achados em propostas.json. Devolve a lista ou None."""
    import subprocess
    os.makedirs(PASTA_REL, exist_ok=True)
    out = os.path.join(PASTA_REL, "elementais.json")
    try:
        os.remove(out)
    except OSError:
        pass
    subprocess.run([exe, "--elementais", replay_f, out], timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    with open(out, encoding="utf-8-sig") as f:
        d = json.load(f)
    if d.get("erro"):
        log("Replay: a ferramenta avisou: %s" % d["erro"][:90], "erro")
    itens, vistos = [], set()
    for x in d.get("itens", []):
        if x.get("tipo") != "deposito":
            continue
        n = indice(x["esd"])
        chave = (n, x["esd"])
        if chave in vistos:
            continue
        vistos.add(chave)
        itens.append({"i": n, "esd": x["esd"], "t": x["t"], "nome": dados.descricao_inf(n - 1) if n else x["esd"] + " (desconhecido)"})
    with open(PROPOSTAS, "w", encoding="utf-8") as f:
        json.dump({"ficheiro": os.path.basename(replay_f), "itens": itens}, f, ensure_ascii=False)
    return itens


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
                    exe = ferramenta()
                    if exe:
                        itens = ler_com_ferramenta(exe, p, log)
                        if itens:
                            log("Replay lido. Elementais depositados na partida (de qualquer jogador): " + ", ".join(i["nome"] for i in itens) + ". Abre a aba Estatísticas e marca os teus.")
                        else:
                            log("Replay lido: não vi nenhuma extração de elementais.")
                        continue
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
