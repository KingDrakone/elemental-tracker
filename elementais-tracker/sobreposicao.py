#!/usr/bin/env python3
"""
Sobreposição sobre o ecrã do jogo (Fortnite em "Ecrã inteiro em janela").

Mostra por cima do jogo o contador de elementais e, quando apanhas um novo, um cartão
com a imagem e o nome durante 8 segundos. Lê o elementais.json que o tracker.py escreve,
por isso corre os dois ao mesmo tempo (duas janelas do Prompt de Comando):
    python tracker.py
    python sobreposicao.py

Opções:  --x 20 --y 140     posição no ecrã (pixeis, a partir do canto superior esquerdo)
         --tamanho 1.5      aumenta tudo
Fechar: Ctrl+C na janela do Prompt de Comando.
"""
import argparse, json, os, sys, time
import tkinter as tk

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "elementais.json")
REFS = os.path.join(AQUI, "refs")
from dados import (VN_PT, VN_EN, RN_EN, NUM, PT, CORES, RARS, INFO, TOTAL, ORDEM, nome_l as _nome_l,
                   VN_INF_PT, VN_INF_EN, COR_INF, INF_ORDEM, TOTAL_INF, NUM_INF, INF_PT, EXCLUSIVOS)
import config
import perfis
FUNDO, PAINEL, TXT = "#010101", "#3d008e", "#ffffff"   # #010101 fica transparente no Windows


def ler_opacidade():
    """Transparência escolhida (painel ou página), guardada em config.json."""
    return config.ler()["opacidade"]


_ULTIMO = {}
_PERF = {}


def _assin(caminho):
    try:
        st = os.stat(caminho)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _json_ok():
    """elementais.json; só é lido outra vez quando muda. Se estiver a ser trocado/escrito (troca de perfil) usa a última leitura boa."""
    sig = _assin(SAIDA)
    if sig is None:
        _ULTIMO["d"], _ULTIMO["sig"] = {}, None
        return {}
    if "d" in _ULTIMO and sig == _ULTIMO.get("sig"):
        return _ULTIMO["d"]
    for _ in range(3):
        try:
            with open(SAIDA, encoding="utf-8") as f:
                _ULTIMO["d"] = json.load(f)
            _ULTIMO["sig"] = sig
            break
        except FileNotFoundError:
            _ULTIMO["d"], _ULTIMO["sig"] = {}, None
            break
        except Exception:
            time.sleep(0.04)
    return _ULTIMO.get("d", {})


def _perfil_ativo():
    """Perfil ativo; só consulta o perfis.json quando ele muda."""
    sig = _assin(perfis.INDICE)
    if sig is None or sig != _PERF.get("sig") or "p" not in _PERF:
        _PERF["p"] = perfis.ativo()
        _PERF["sig"] = _assin(perfis.INDICE)
    return _PERF["p"]


def ler_inf():
    """Elementais do Infinito (posições 0..20), guardados pela página no elementais.json."""
    try:
        d = _json_ok()
        return [int(n) - 1 for n in d.get("inf", []) if 1 <= int(n) <= TOTAL_INF]
    except Exception:
        return []


def ler_dominados(chave="dominated"):
    try:
        d = _json_ok()
        return [int(n) - 1 for n in d.get(chave, []) if int(n) - 1 in INFO]
    except Exception:
        return []


def ler():
    try:
        d = _json_ok()
        return [int(n) - 1 for n in d.get("found", []) if int(n) - 1 in INFO]
    except Exception:
        return []


def clique_atraves(janela, ativo=True):
    """No Windows, deixa (ativo) ou não os cliques passarem para o jogo."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        janela.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(janela.winfo_id())
        est = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
        novo = (est | 0x80000 | 0x20) if ativo else ((est | 0x80000) & ~0x20)    # LAYERED | TRANSPARENT
        ctypes.windll.user32.SetWindowLongW(hwnd, -20, novo)
    except Exception:
        pass


class Sobreposicao:
    def __init__(self, raiz, ao_mover=None):
        self.raiz = raiz
        self.vivo = True
        self.bloqueado = True
        self.ao_mover = ao_mover      # chamada com (x, y) quando largas o overlay depois de o arrastares
        self.dica = None
        self.antes = None
        self._p = (0, 0)

    def mostrar(self, sim):
        try:
            if sim:
                self.raiz.deiconify()
                self.raiz.attributes("-topmost", True)
            else:
                self.raiz.withdraw()
        except Exception:
            pass

    def bloquear(self, sim):
        """Bloqueado: os cliques passam para o jogo. Desbloqueado: arrasta o overlay com o rato."""
        self.bloqueado = sim
        r = self.raiz
        try:
            clique_atraves(r, sim)
            if sim:
                for ev in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>"):
                    r.unbind(ev)
                if self.dica is not None:
                    self.dica.pack_forget()
            else:
                if self.dica is not None:
                    self.dica.pack(anchor="w", before=self.antes)
                r.bind("<ButtonPress-1>", self._carrega)
                r.bind("<B1-Motion>", self._arrasta)
                r.bind("<ButtonRelease-1>", self._larga)
        except Exception:
            pass

    def _carrega(self, e):
        self._p = (e.x_root - self.raiz.winfo_x(), e.y_root - self.raiz.winfo_y())

    def _arrasta(self, e):
        self.raiz.geometry("+%d+%d" % (e.x_root - self._p[0], e.y_root - self._p[1]))

    def _larga(self, e):
        if self.ao_mover:
            self.ao_mover(self.raiz.winfo_x(), self.raiz.winfo_y())

    def fechar(self):
        self.vivo = False
        try:
            self.raiz.destroy()
        except Exception:
            pass


def criar(pai=None, x=20, y=140, tamanho=1.0, opacidade=None, idioma="pt", sem_grelha=False,
          bloqueado=True, ao_mover=None, temporada="infinito"):
    """Cria a janela por cima do jogo. Com `pai` (painel) é uma janela extra; sem ele é independente."""
    z = tamanho
    modos = [True, False] if temporada == "todas" else [temporada == "infinito"]   # True = Infinito (atual), False = anteriores
    inf = modos[0]
    en = idioma == "en"
    vn = VN_EN if en else VN_PT

    def nome_l(n):
        return _nome_l(n, en)

    def f(n):
        return max(1, int(n * z))

    raiz = tk.Toplevel(pai) if pai is not None else tk.Tk()
    obj = Sobreposicao(raiz, ao_mover)
    raiz.title("Elementais")
    raiz.overrideredirect(True)
    raiz.attributes("-topmost", True)
    raiz.configure(bg=FUNDO)
    op = min(1.0, max(0.1, opacidade if opacidade is not None else ler_opacidade()))
    estado_op = {"v": op}
    try:
        raiz.attributes("-transparentcolor", FUNDO)
    except tk.TclError:
        pass
    try:
        raiz.attributes("-alpha", op)
    except tk.TclError:
        pass
    raiz.geometry("+%d+%d" % (x, y))

    # cartão do elemental novo (escondido até haver um)
    cartao = tk.Frame(raiz, bg=PAINEL, highlightthickness=2, highlightbackground="#4d9bff")
    foto = tk.Label(cartao, bg=PAINEL)
    foto.pack(side="left", padx=f(8), pady=f(8))
    caixa = tk.Frame(cartao, bg=PAINEL)
    caixa.pack(side="left", padx=(0, f(14)))
    tk.Label(caixa, text="NEW — ADDED TO COLLECTION" if en else "NOVO — FOI PARA A COLEÇÃO", bg=PAINEL, fg="#7fd0ff",
             font=("Segoe UI", f(9), "bold")).pack(anchor="w")
    nome = tk.Label(caixa, bg=PAINEL, fg=TXT, font=("Segoe UI", f(15), "bold italic"))
    nome.pack(anchor="w")
    raro = tk.Label(caixa, bg=PAINEL, fg=TXT, font=("Segoe UI", f(9), "bold"))
    raro.pack(anchor="w")

    # contador
    barra = tk.Frame(raiz, bg=PAINEL, padx=f(12), pady=f(8))
    barra.pack(anchor="w", pady=(f(8), 0))
    tk.Label(barra, text=("ELEMENTS" if en else "ELEMENTAIS") if len(modos) == 2 else (("INFINITE" if en else "INFINITO") if inf else ("SPRITES" if en else "ELEMENTAIS")), bg=PAINEL, fg=TXT, font=("Segoe UI", f(11), "bold")).pack(side="left")
    secs = {}
    for m in modos:
        secs[m] = {"ordem": list(range(TOTAL_INF)) if m else ORDEM, "total": TOTAL_INF if m else TOTAL,
                   "imgs": {}, "casas": {}, "pintura": {}, "n": None, "nd": None}
    total = sum(x["total"] for x in secs.values())
    cont = tk.Label(barra, text="0/%d" % total, bg=PAINEL, fg="#25e2f5", font=("Segoe UI", f(15), "bold italic"))
    cont.pack(side="left", padx=(f(14), 0))
    perfil_lb = tk.Label(barra, text="", bg=PAINEL, fg="#d9ccf3", font=("Segoe UI", f(10), "bold"))
    perfil_lb.pack(side="left", padx=(f(14), 0))

    estado = {"n": None, "nd": None, "fim": 0.0, "img": None}
    obj.antes = barra
    obj.dica = tk.Label(raiz, text="MOVING: drag with the mouse  (Ctrl+Shift+L to lock)" if en
                        else "A MOVER: arrasta com o rato  (Ctrl+Shift+L para bloquear)",
                        bg="#ffc83d", fg="#000000", font=("Segoe UI", f(9), "bold"), padx=f(6), pady=f(2))

    # grelha com toda a coleção: silhueta preta = ainda não tens, imagem = já tens
    grelha = tk.Frame(raiz, bg=PAINEL, padx=f(6), pady=f(6))
    if not sem_grelha:
        grelha.pack(anchor="w", pady=(f(8), 0))
    passo = max(1, round(2 / z))                 # as miniaturas têm 96 px: 96/passo
    imgs, casas = {}, {}

    def mini(nome_f):
        try:
            im = tk.PhotoImage(master=raiz, file=os.path.join(REFS, "mini", nome_f))
            return im.subsample(passo, passo)
        except Exception:
            return None

    for m in modos:
        sc = secs[m]
        if m:                       # temporada atual: primeiro os exclusivos, depois os que voltaram de temporadas anteriores
            excl = [i for i in sc["ordem"] if INF_ORDEM[i][0] in EXCLUSIVOS]
            volta = [i for i in sc["ordem"] if INF_ORDEM[i][0] not in EXCLUSIVOS]
            grupos = [(("CURRENT SEASON" if en else "TEMPORADA ATUAL"), excl, "#d9ccf3"),
                      (("BACK THIS SEASON" if en else "DE VOLTA NESTA TEMPORADA"), volta, "#ff9bd2")]
        else:
            grupos = [(None, sc["ordem"], "#d9ccf3")]
        for titulo, idx, cor_t in grupos:
            bloco = tk.Frame(grelha, bg=PAINEL)
            bloco.pack(anchor="w", pady=(0, f(6)))
            if False and titulo:      # títulos das secções removidos a pedido
                tk.Label(bloco, text=titulo, bg=PAINEL, fg=cor_t,
                         font=("Segoe UI", f(9), "bold")).pack(anchor="w", pady=(0, f(3)))
            quadro = tk.Frame(bloco, bg=PAINEL)
            quadro.pack(anchor="w")
            colunas = 7 if m else 9
            for n, i in enumerate(idx):
                if m:
                    sc["imgs"][i] = (mini("inf_sil_%02d.png" % (i + 1)), mini("inf_%02d.png" % (i + 1)), None)
                else:
                    sc["imgs"][i] = (mini("sil_%02d.png" % (i + 1)), mini("%02d.png" % (i + 1)), mini("cor_%02d.png" % (i + 1)))
                sc["casas"][i] = tk.Label(quadro, bg=PAINEL, image=sc["imgs"][i][0], bd=0)
                sc["casas"][i].grid(row=n // colunas, column=n % colunas, padx=1, pady=1)

    def atualiza_grelha(m, achados, dom=()):
        # silhueta = ainda não tens; imagem = tens; imagem com coroa = X1 dominado
        sc = secs[m]
        imgs, casas, pintura = sc["imgs"], sc["casas"], sc["pintura"]
        for i in sc["ordem"]:
            est = (2 if (i in dom and imgs[i][2] is not None) else 1) if i in achados else 0
            if est != pintura.get(i, -1) and imgs[i][est] is not None:
                casas[i].configure(image=imgs[i][est])
                pintura[i] = est

    def mostra(i, inf=True):
        if inf:
            n, k = INF_ORDEM[i]
            r, cor = (VN_INF_EN if en else VN_INF_PT)[k], COR_INF[k]
        else:
            n, k, r = INFO[i]
            cor = CORES[r]
        try:
            img = tk.PhotoImage(master=raiz, file=os.path.join(REFS, ("inf/%02d.png" if inf else "%02d.png") % (i + 1)))
            fator = max(1, round(img.width() / f(76)))
            estado["img"] = img.subsample(fator, fator)
            foto.configure(image=estado["img"])
        except Exception:
            foto.configure(image="", text="")
        if inf:
            nome.configure(text="%s%s" % ("#%d " % NUM_INF[n] if n in NUM_INF else "", n if en else INF_PT.get(n, n)))
            raro.configure(text=r.upper(), fg=cor)
        else:
            nome.configure(text="%s%s (%s)" % ("#%d " % NUM[i] if i in NUM else "", nome_l(n), vn[k]))
            raro.configure(text=(RN_EN[r] if en else r).upper(), fg=cor)
        cartao.configure(highlightbackground=cor)
        cartao.pack(anchor="w", before=barra)
        estado["fim"] = time.time() + 8

    def ciclo():
        if not obj.vivo:
            return
        ciclo_agora()
        if opacidade is None:
            novo = min(1.0, max(0.1, ler_opacidade()))
            if abs(novo - estado_op["v"]) > 0.005:
                estado_op["v"] = novo
                try:
                    raiz.attributes("-alpha", novo)
                except tk.TclError:
                    pass
        if estado["fim"] and time.time() > estado["fim"]:
            cartao.pack_forget()
            estado["fim"] = 0.0
        estado["t"] = estado.get("t", 0) + 1
        if estado["t"] % 3 == 1:        # reafirmar "por cima do jogo" de 3 em 3 segundos chega
            raiz.attributes("-topmost", True)
        raiz.after(1000, ciclo)

    def ciclo_agora():
        pf_ativo = _perfil_ativo()
        pid = pf_ativo["id"]
        if estado.get("perfil") != pid:          # trocaste de conta: não é um elemental novo
            estado["perfil"] = pid
            estado["sig"] = None
            for sc in secs.values():
                sc["n"] = sc["nd"] = None
            estado["calma"] = time.time() + 3      # a troca de ficheiro pode demorar: sem cartões nem saltos
        try:
            tx = "\U0001F464 " + pf_ativo["nome"]
            if estado.get("lbl") != tx:
                estado["lbl"] = tx
                perfil_lb.configure(text=tx)
        except Exception:
            pass
        sig = _assin(SAIDA)
        if sig is not None and sig == estado.get("sig") and time.time() >= estado.get("calma", 0):
            return                      # nada mudou desde o último segundo: não refaz nada
        dados_sec = {}
        for m in modos:
            dados_sec[m] = (ler_inf() if m else ler(), ler_dominados("infdom" if m else "dominated"))
        tot_a = sum(len(x[0]) for x in dados_sec.values())
        tot_d = sum(len(x[1]) for x in dados_sec.values())
        tx = "%d/%d" % (tot_a, total) + ("   \u265B %d" % tot_d if tot_d else "")
        if estado.get("cont") != tx:
            estado["cont"] = tx
            cont.configure(text=tx)
        for m in modos:
            achados, dom = dados_sec[m]
            sc = secs[m]
            atualiza_grelha(m, set(achados), set(dom))
            if time.time() < estado.get("calma", 0) or (sc["n"] is not None and len(achados) - sc["n"] > 2):
                sc["n"], sc["nd"] = len(achados), len(dom)     # troca de perfil: só reajusta a base
                continue
            if sc["nd"] is not None and len(dom) > sc["nd"]:
                mostra(dom[-1], m)
                raro.configure(text=("\u265B X1 DOMINATED" if en else "\u265B X1 DOMINADO"), fg="#f6c343")
            elif sc["n"] is not None and len(achados) > sc["n"]:
                mostra(achados[-1], m)
            sc["n"] = len(achados)
            sc["nd"] = len(dom)
        estado["sig"] = sig

    ciclo()
    obj.bloquear(bloqueado)
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--x", type=int, default=20)
    ap.add_argument("--y", type=int, default=140)
    ap.add_argument("--tamanho", type=float, default=1.0)
    ap.add_argument("--opacidade", type=float, default=None, help="0.1 (quase invisível) a 1 (opaco); sem isto usa o valor escolhido na página")
    ap.add_argument("--idioma", choices=["pt", "en"], default="pt", help="pt ou en")
    ap.add_argument("--sem-grelha", action="store_true", help="só contador e cartão, sem a grelha")
    ap.add_argument("--temporada", choices=["infinito", "tesouro", "todas"], default=None, help="infinito (21) ou tesouro (59); sem isto usa o config.json")
    a = ap.parse_args()
    o = criar(None, a.x, a.y, a.tamanho, a.opacidade, a.idioma, a.sem_grelha, True, None, a.temporada or config.ler()["temporada"])
    print("Sobreposição ativa. Põe o Fortnite em 'Ecrã inteiro em janela'. (Ctrl+C para fechar)")
    try:
        o.raiz.mainloop()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
