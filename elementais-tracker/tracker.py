#!/usr/bin/env python3
"""
Rastreador de Elementais (Fortnite)

Vigia o ecrã enquanto jogas. Quando aparece a mensagem "NOVO - FOI PARA A COLEÇÃO"
com a imagem do elemental, reconhece qual é e guarda-o em elementais.json.
Depois importas esse ficheiro na página (botão "Importar do rastreador").

Uso:   python tracker.py                 (monitor principal)
       python tracker.py --monitor 2
       python tracker.py --imagem captura.png   (testa numa captura e sai)
Para parar: Ctrl+C
"""
import argparse, json, os, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys
import cv2
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(AQUI, "refs")
SAIDA = os.path.join(AQUI, "elementais.json")
TOTAL = 59
IGNORAR = set()          # (o Kelper já tem a variante Amaldiçoado, #23)
LIMIAR = 0.70            # confiança mínima (0 a 1)
MARGEM = 0.10            # o 1.º lugar tem de ganhar ao 2.º por pelo menos isto
ESCALA_BASE = 0.40       # tamanho do ícone numa captura com 2560 px de largura


def carregar_refs():
    refs = []
    for i in range(1, TOTAL + 1):
        if i in IGNORAR:
            continue
        img = cv2.imread(os.path.join(REFS, "%02d.png" % i), cv2.IMREAD_COLOR)
        msk = cv2.imread(os.path.join(REFS, "mask_%02d.png" % i), cv2.IMREAD_GRAYSCALE)
        if img is None or msk is None:
            sys.exit("Faltam ficheiros em refs/ (%02d)" % i)
        refs.append((i, img, msk))
    for i in range(1, 62):                       # temporada Infinito: ids 101..161
        img = cv2.imread(os.path.join(REFS, "inf_%02d.png" % i), cv2.IMREAD_COLOR)
        msk = cv2.imread(os.path.join(REFS, "mask_inf_%02d.png" % i), cv2.IMREAD_GRAYSCALE)
        if img is not None and msk is not None:
            refs.append((100 + i, img, msk))
    for pre, base, n in (("ov", 1000, 162), ("run", 2000, 117)):      # Override: ids 1000+; Runners: ids 2000+
        for i in range(1, n + 1):
            img = cv2.imread(os.path.join(REFS, "%s_%03d.png" % (pre, i)), cv2.IMREAD_COLOR)
            msk = cv2.imread(os.path.join(REFS, "mask_%s_%03d.png" % (pre, i)), cv2.IMREAD_GRAYSCALE)
            if img is not None and msk is not None:
                refs.append((base + i - 1, img, msk))
    return _sem_duplicados(refs)


RUN_DUP = [0, 4, 6, 7, 15, 16, 21, 27, 28, 30, 33, 34, 44, 46, 48, 50, 51, 52, 56, 57, 65, 66, 67, 70, 71, 74, 77, 85, 86, 87, 90, 91, 96, 97, 105, 106, 109, 110, 115, 116]


def _sem_duplicados(refs):
    """Água, Fantasma, Peeky Peely, Ar, Seven, Aura e Ponto Zero existem nos Runners e no Infinito com a mesma arte: ficam só as do Infinito
    (a temporada atual), senão as duas empatam e nunca se decide."""
    return [r for r in refs if not (2000 <= r[0] < 3000 and r[0] - 2000 in RUN_DUP)]


def aviso_visivel(frame):
    """True se a faixa escura com 'FOI PARA A COLEÇÃO' (texto branco) está no ecrã."""
    h, w = frame.shape[:2]
    for dy in (0, -.006, .006):                       # tolera pequenas diferenças de HUD/animação
        r = frame[int((.157 + dy) * h):int((.175 + dy) * h), int(.45 * w):int(.55 * w)]
        g = cv2.cvtColor(r, cv2.COLOR_BGR2GRAY)
        branco, escuro = (g > 200).mean(), (g < 80).mean()
        if 0.05 < branco < 0.6 and escuro > 0.22:
            return True
    return False


_AV = {}
ULT = {"texto": True}
VERIFICAR_TEXTO = False


def texto_aviso(frame):
    """True se o texto branco 'FOI PARA A COLEÇÃO' (em português) está mesmo no ecrã: procura a forma exata das letras.
    Evita contar elementais quando algo parecido com o aviso aparece noutro sítio (menus, legendas, vídeos)."""
    h, w = frame.shape[:2]
    if "t" not in _AV:
        _AV["t"] = cv2.imread(os.path.join(REFS, "aviso_texto.png"), cv2.IMREAD_GRAYSCALE)
    t0 = _AV["t"]
    if t0 is None:
        return True                                   # sem o ficheiro, não bloqueia
    y0, y1, x0, x1 = int(.12 * h), int(.22 * h), int(.38 * w), int(.62 * w)
    r = frame[y0:y1, x0:x1]
    m = ((r[:, :, 0] > 205) & (r[:, :, 1] > 205) & (r[:, :, 2] > 205)).astype(np.float32)
    if m.sum() < 30:
        return False
    for f in (1.0, 0.94, 1.06, 0.88, 1.12):
        k = w / 2560.0 * f
        tt = cv2.resize(t0, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        t = (tt > 127).astype(np.float32)
        n = float(t.sum())
        if n < 40 or t.shape[0] >= m.shape[0] or t.shape[1] >= m.shape[1]:
            continue
        inter = cv2.matchTemplate(m, t, cv2.TM_CCORR)
        tot = cv2.boxFilter(m, -1, (t.shape[1], t.shape[0]), normalize=False)
        tot = tot[t.shape[0] // 2:t.shape[0] // 2 + inter.shape[0], t.shape[1] // 2:t.shape[1] // 2 + inter.shape[1]]
        if float((((inter / n) > 0.55) & ((inter / np.maximum(tot, 1.0)) > 0.5)).any()):
            return True
    return False


def _mascara_x1(r):
    b, g, rr = [r[:, :, i].astype(int) for i in range(3)]
    return ((rr > 235) & (g > 225) & (b > 110) & (b < 235)).astype(np.uint8)


_X1 = {}


def x1_dominado(frame):
    """True se aparece 'EXTRAIU COM SUCESSO / X1 DOMINADO' (texto dourado, em cima ao meio).
    Procura em toda a zona de cima e tolera pequenas diferenças de tamanho do HUD."""
    h, w = frame.shape[:2]
    if "t" not in _X1:
        _X1["t"] = cv2.imread(os.path.join(REFS, "x1_texto.png"), cv2.IMREAD_GRAYSCALE)
    t0 = _X1["t"]
    if t0 is None:
        return False
    y0, y1, x0, x1 = int(.10 * h), int(.30 * h), int(.30 * w), int(.70 * w)
    m = _mascara_x1(frame[y0:y1, x0:x1]).astype(np.float32)
    if m.sum() < 30:
        return False
    for f in (1.0, 0.92, 1.08, 0.85, 1.15):
        k = w / 2560.0 * f
        tt = cv2.resize(t0, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if abs(k - 1) > 0.01 else t0
        t = (tt > 127).astype(np.float32)
        n = float(t.sum())
        if n < 50 or t.shape[0] >= m.shape[0] or t.shape[1] >= m.shape[1]:
            continue
        inter = cv2.matchTemplate(m, t, cv2.TM_CCORR)                       # pixéis dourados dentro do molde
        tot = cv2.boxFilter(m, -1, (t.shape[1], t.shape[0]), normalize=False)
        tot = tot[t.shape[0] // 2:t.shape[0] // 2 + inter.shape[0], t.shape[1] // 2:t.shape[1] // 2 + inter.shape[1]]
        rec = inter / n
        pre = inter / np.maximum(tot, 1.0)
        if float(((rec > 0.48) & (pre > 0.48)).any()):
            return True
    return False


_CACHE = {}      # modelos já redimensionados/rodados (a resolução não muda durante o jogo)


def _modelo(i, img, msk, s, a):
    k = (i, round(s, 4), a)
    if k not in _CACHE:
        if len(_CACHE) > 20000:
            _CACHE.clear()
        t0 = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        m0 = cv2.resize(msk, (t0.shape[1], t0.shape[0]), interpolation=cv2.INTER_NEAREST)
        M = cv2.getRotationMatrix2D((t0.shape[1] / 2, t0.shape[0] / 2), a, 1)
        t = cv2.warpAffine(t0, M, (t0.shape[1], t0.shape[0]))
        m = cv2.warpAffine(m0, M, (t0.shape[1], t0.shape[0]))
        _CACHE[k] = (t, cv2.merge([m, m, m]))
    return _CACHE[k]


def pontuar(zona, refs, escalas, angulos):
    pts = {}
    for i, img, msk in refs:
        melhor = 0.0
        for s in escalas:
            if int(img.shape[0] * s) < 8 or int(img.shape[0] * s) >= zona.shape[0] or int(img.shape[1] * s) >= zona.shape[1]:
                continue
            for a in angulos:
                t, m = _modelo(i, img, msk, s, a)
                r = cv2.matchTemplate(zona, t, cv2.TM_CCOEFF_NORMED, mask=m)
                # o ícone está sempre ao centro da zona: ignora ajustes noutros sítios (falsos positivos em capturas pequenas)
                th, tw = t.shape[:2]
                zh, zw = zona.shape[:2]
                x0, x1 = max(0, int(.32 * zw - tw / 2)), int(.68 * zw - tw / 2) + 1
                y0, y1 = max(0, int(.28 * zh - th / 2)), int(.72 * zh - th / 2) + 1
                if x1 > x0 and y1 > y0:
                    r = r[y0:y1, x0:x1]
                if r.size == 0:
                    continue
                v = r.max()
                if v > melhor:
                    melhor = float(v)
        pts[i] = melhor
    return pts


def pontuacoes(frame, refs, forcar=False):
    """{id: pontuação} dos elementais para o aviso no ecrã (None se não há aviso)."""
    if not forcar:
        if not aviso_visivel(frame):
            return None
        # opcional (Definições): só vota com vários frames se o texto "FOI PARA A COLEÇÃO" for visto; por defeito está desligado
        ULT["texto"] = texto_aviso(frame) if VERIFICAR_TEXTO else True
    h, w = frame.shape[:2]
    zona = frame[int(.085 * h):int(.185 * h), int(.465 * w):int(.535 * w)]
    s0 = ESCALA_BASE * w / 2560
    meia = cv2.resize(zona, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)       # 1.ª passagem a meia resolução (3x mais rápida)
    base = [r for r in refs if r[0] < 1000]
    extra = [r for r in refs if r[0] >= 1000]                 # Override/Runners: 279 referências, por isso mais leve

    def cadeia_base():
        p = pontuar(meia, base, [s0 * .5 * k for k in (0.8, 0.95, 1.1)], (-20, -10, 0, 10, 20))
        top = sorted(p, key=lambda k: -p[k])[:8]
        p.update(pontuar(zona, [r for r in refs if r[0] in top], [s0 * k for k in np.arange(0.72, 1.3, 0.08)], range(-20, 21, 5)))
        return p

    def cadeia_extra():
        pe = pontuar(meia, extra, [s0 * .5], (-18, 0, 18))
        t4 = sorted(pe, key=lambda k: -pe[k])[:4]
        pl = pontuar(zona, [r for r in extra if r[0] in t4], [s0 * k for k in (0.8, 0.9, 1.0, 1.1, 1.2)], (-20, -10, 0, 10, 20))
        t2 = sorted(pl, key=lambda k: -pl[k])[:2]
        pl.update(pontuar(zona, [r for r in extra if r[0] in t2], [s0 * k for k in np.arange(0.72, 1.3, 0.08)], range(-20, 21, 5)))
        return pl

    if not extra:
        return cadeia_base()
    with ThreadPoolExecutor(2) as ex:               # as duas cadeias correm em paralelo (o OpenCV liberta o GIL)
        fb, fe = ex.submit(cadeia_base), ex.submit(cadeia_extra)
        pts = fb.result()
        pts.update({k: v * 0.94 for k, v in fe.result().items()})     # leve penalização: não deixa as 279 referências novas roubar margem às antigas
    return pts


def decidir(pts):
    """(id, conf) se a pontuação de um só frame chega; senão None."""
    ordem = sorted(pts, key=lambda k: -pts[k])
    a, b = ordem[0], ordem[1]
    if pts[a] >= LIMIAR and pts[a] - pts[b] >= MARGEM:
        return a, pts[a]
    return None


def reconhecer(frame, refs):
    """Devolve (id, confianca) do elemental no aviso, ou None."""
    pts = pontuacoes(frame, refs)
    return decidir(pts) if pts else None


def guardar_falha(frame, pts):
    """Guarda a captura de um aviso que não foi reconhecido (pasta falhas/), para se poder afinar."""
    try:
        pasta = os.path.join(AQUI, "falhas")
        os.makedirs(pasta, exist_ok=True)
        top = sorted(pts, key=lambda k: -pts[k])[:2]
        nome = "%s_%02d-%.2f_%02d-%.2f.png" % (time.strftime("%Y%m%d-%H%M%S"), top[0], pts[top[0]], top[1], pts[top[1]])
        cv2.imwrite(os.path.join(pasta, nome), frame)
        antigos = sorted(os.listdir(pasta))[:-8]
        for f in antigos:
            os.remove(os.path.join(pasta, f))
        return nome
    except Exception:
        return None


def _json_saida():
    """Lê o elementais.json com algumas tentativas (pode estar a ser escrito); None se não existir/for ilegível."""
    for _ in range(4):
        try:
            with open(SAIDA, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None
        except Exception:
            time.sleep(0.05)
    return None


def ler_estado():
    d = _json_saida() or {}
    try:
        return [int(x) for x in d.get("found", [])]
    except Exception:
        return []


def ler_dominados():
    d = _json_saida() or {}
    try:
        return [int(x) for x in d.get("dominated", [])]
    except Exception:
        return []


def ler_inf():
    """Elementais da temporada Infinito (1..61), marcados na página."""
    d = _json_saida() or {}
    try:
        return [int(x) for x in d.get("inf", [])]
    except Exception:
        return []


def ler_infdom():
    """Elementais do Infinito dominados em X1 (coroa), 1..61."""
    d = _json_saida() or {}
    try:
        return [int(x) for x in d.get("infdom", [])]
    except Exception:
        return []


def ler_extra():
    """Marcações das outras coleções (Override, Runners, Elementário) guardadas pela página, para o celular."""
    try:
        e = (_json_saida() or {}).get("extra")
        return e if isinstance(e, dict) else None
    except Exception:
        return None


def _extra_valido(e):
    """Só listas de inteiros (ov, run) e um objeto simples (sb); o resto é ignorado."""
    if not isinstance(e, dict):
        return None
    r = {}
    for k, mx in (("ov", 500), ("run", 500), ("ovd", 500), ("rund", 500)):
        if isinstance(e.get(k), list):
            r[k] = sorted({int(x) for x in e[k] if 0 <= int(x) < mx})
    if isinstance(e.get("v"), int):
        r["v"] = min(e["v"], 99)        # versão do formato: sem ela, a página sabe que o ficheiro é antigo
    if isinstance(e.get("sb"), dict):
        r["sb"] = {str(k)[:16]: int(v) for k, v in list(e["sb"].items())[:20] if isinstance(v, (int, float))}
    return r


def guardar(ordem, dominados=None, inf=None, infdom=None, extra=None):
    """Guarda a coleção. Os 'dominados' (X1 DOMINADO, com coroa) e os do Infinito mantêm-se se não forem dados."""
    if dominados is None:
        dominados = ler_dominados()
    if inf is None:
        inf = ler_inf()
    if infdom is None:
        infdom = ler_infdom()
    if extra is None:
        extra = ler_extra()
    d = {"found": ordem, "last": ordem[-1] if ordem else None, "dominated": dominados, "inf": inf, "infdom": infdom,
         "updated": time.strftime("%Y-%m-%d %H:%M:%S")}
    if extra is not None:
        d["extra"] = extra
    perfis.escrever_atomico(SAIDA, d, indent=None)


import config
import dados
import perfis
CONFIG = config.CAMINHO
ThreadingHTTPServer.request_queue_size = 128      # o padrão (5) faz o Windows atrasar pedidos quando há muitos seguidos
ThreadingHTTPServER_daemon = True
PORTA = 8765
CAPT_DIR = os.path.join(AQUI, "capturas")
PLACA_MODO = 0          # 0 automático (4K60 → 1080p30) | 1 4K60 | 2 1080p60 | 3 1080p30 (vem das definições)
CAPTURA = {"jpg": b"", "t": 0.0, "fonte": ""}        # última imagem lida (ecrã ou placa de captura), em JPEG pequeno
CAPT_MAX = 60


def _jpg(frame, largura, q):
    h, w = frame.shape[:2]
    if w > largura:
        frame = cv2.resize(frame, (largura, int(h * largura / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, q])
    return buf.tobytes() if ok else b""


def guardar_captura(frame, texto, coroa=False):
    """Guarda a imagem do momento em que um elemental foi extraído (para ver no separador Captura do painel)."""
    try:
        os.makedirs(CAPT_DIR, exist_ok=True)
        nome = time.strftime("%Y%m%d-%H%M%S") + ("_x1" if coroa else "") + ".jpg"
        if not str(CAPTURA.get("fonte", "")).startswith("placa"):      # modo ecrã: guarda só a faixa do aviso (sem outras janelas)
            h, w = frame.shape[:2]
            frame = frame[int(.03 * h):int(.30 * h), int(.25 * w):int(.75 * w)]
        with open(os.path.join(CAPT_DIR, nome), "wb") as f:
            f.write(_jpg(frame, 1280, 80))
        lst = lista_capturas()
        lst.append({"f": nome, "t": time.time(), "n": texto, "x1": bool(coroa)})
        for velho in lst[:-CAPT_MAX]:
            try:
                os.remove(os.path.join(CAPT_DIR, velho["f"]))
            except OSError:
                pass
        perfis.escrever_atomico(os.path.join(CAPT_DIR, "lista.json"), lst[-CAPT_MAX:], indent=None)
    except Exception:
        pass


def lista_capturas():
    try:
        with open(os.path.join(CAPT_DIR, "lista.json"), encoding="utf-8") as f:
            r = json.load(f)
        return r if isinstance(r, list) else []
    except Exception:
        return []


DISP = {"lista": None, "ocupado": False}


def _nomes_dispositivos():
    """Nomes das câmaras/placas de captura, pela mesma ordem do DirectShow (a ordem em que o OpenCV as abre)."""
    nomes = None
    if sys.platform == "win32":
        try:
            try:
                from pygrabber.dshow_graph import FilterGraph
            except ImportError:
                subprocess.run([sys.executable, "-m", "pip", "install", "pygrabber"], capture_output=True, timeout=240,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                import importlib
                importlib.invalidate_caches()
                from pygrabber.dshow_graph import FilterGraph
            try:
                import comtypes
                comtypes.CoInitialize()
            except Exception:
                pass
            nomes = list(FilterGraph().get_input_devices())
        except Exception:
            nomes = None
        if nomes is None:
            try:
                r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                    "Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPClass -in 'Camera','Image' -and $_.Present } | ForEach-Object { $_.Name }"],
                                   capture_output=True, text=True, timeout=25, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                nomes = [l.strip() for l in r.stdout.splitlines() if l.strip()]
            except Exception:
                nomes = None
    if not nomes:
        nomes = []
        for i in range(6):                              # sem nomes: só diz quais abrem
            try:
                c = cv2.VideoCapture(i)
                if c.isOpened():
                    nomes.append("Dispositivo %d" % (i + 1))
                c.release()
            except Exception:
                pass
    return nomes


def _procurar_disp():
    DISP["ocupado"] = True
    try:
        DISP["lista"] = _nomes_dispositivos()
    finally:
        DISP["ocupado"] = False


PASTA_FOTOS = os.path.join(CAPT_DIR, "fotos")
PASTA_VIDEOS = os.path.join(CAPT_DIR, "videos")
GRAV = {"on": False, "t0": 0.0, "arq": "", "parar": threading.Event(), "th": None}


def _escrever_ficheiro(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        f.write(dados)


def tirar_foto():
    """Guarda a imagem atual da placa (PNG, tamanho original) em capturas/fotos. Devolve o nome do ficheiro ou None."""
    fn = CAPTURA.get("ler")
    fr = fn() if fn else None
    if fr is None or not str(CAPTURA.get("fonte", "")).startswith("placa"):
        return None
    ok, buf = cv2.imencode(".png", fr)
    if not ok:
        return None
    nome = "foto_" + time.strftime("%Y%m%d-%H%M%S") + ".png"
    _escrever_ficheiro(os.path.join(PASTA_FOTOS, nome), buf.tobytes())
    return nome


def _gravar_loop(altura):
    """Grava a imagem da placa em MP4 (sem áudio), em tempo real: repete o último frame se a placa atrasar."""
    fn = CAPTURA.get("ler")
    writer, escritos, t0 = None, 0, time.time()
    caminho = os.path.join(PASTA_VIDEOS, GRAV["arq"])
    try:
        os.makedirs(PASTA_VIDEOS, exist_ok=True)
        while not GRAV["parar"].is_set():
            CAPTURA["ver"] = time.time()                 # pede à placa a velocidade máxima enquanto grava
            fr = fn() if fn else None
            if fr is not None:
                h, w = fr.shape[:2]
                nh = min(altura, h)
                nw = int(w * nh / h) // 2 * 2
                if (nw, nh) != (w, h):
                    fr = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_AREA)
                if writer is None:
                    writer = cv2.VideoWriter(caminho, cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (nw, nh))
                    if not writer.isOpened():
                        GRAV["on"] = False
                        return
                alvo = int((time.time() - t0) * 30)
                while escritos < max(alvo, 1):
                    writer.write(fr)
                    escritos += 1
            GRAV["parar"].wait(0.012)
    finally:
        if writer is not None:
            writer.release()
        GRAV["on"] = False


def gravar(ligar, altura=1080):
    if ligar and not GRAV["on"]:
        if not str(CAPTURA.get("fonte", "")).startswith("placa"):
            return False
        GRAV.update(on=True, t0=time.time(), arq="video_" + time.strftime("%Y%m%d-%H%M%S") + ".mp4")
        GRAV["parar"] = threading.Event()
        GRAV["th"] = threading.Thread(target=_gravar_loop, args=(int(altura),), daemon=True)
        GRAV["th"].start()
        return True
    if not ligar and GRAV["on"]:
        GRAV["parar"].set()
        if GRAV["th"] is not None:
            GRAV["th"].join(timeout=5)
        GRAV["on"] = False
    return True


STREAMS = {}
JPG_CACHE = {}
VCAM = {"on": False, "th": None, "parar": threading.Event(), "erro": "", "nome": "", "a_instalar": False}


def _importar_vcam():
    try:
        import pyvirtualcam
        return pyvirtualcam
    except ImportError:
        pass
    VCAM["a_instalar"] = True
    try:                                              # instala sozinho (precisa de internet, só da primeira vez)
        subprocess.run([sys.executable, "-m", "pip", "install", "pyvirtualcam"], capture_output=True, timeout=240,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        import importlib
        importlib.invalidate_caches()
        import pyvirtualcam
        return pyvirtualcam
    except Exception:
        return None
    finally:
        VCAM["a_instalar"] = False


def _vcam_loop(parar):
    """Câmara virtual: reenvia a imagem da placa (1920x1080, 30 fps) para outros programas (OBS, Discord, Zoom...)."""
    pvc = _importar_vcam()
    if pvc is None:
        VCAM.update(on=False, erro="Não consegui instalar o pyvirtualcam. Abre a Linha de Comandos e corre: pip install pyvirtualcam")
        return
    W, H, F = 1920, 1080, 30
    try:
        with pvc.Camera(width=W, height=H, fps=F, fmt=pvc.PixelFormat.BGR) as cam:
            VCAM.update(nome=str(cam.device), erro="")
            ultimo = np.zeros((H, W, 3), np.uint8)
            while not parar.is_set():
                CAPTURA["ver"] = time.time()                # pede à placa a velocidade máxima
                fn = CAPTURA.get("ler")
                fr = fn() if fn else None
                if fr is not None:
                    if fr.shape[1] != W or fr.shape[0] != H:
                        fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA)
                    ultimo = fr
                cam.send(ultimo)
                cam.sleep_until_next_frame()
    except Exception as e:
        VCAM["erro"] = ("Não consegui abrir a câmara virtual: %s. Instala o OBS Studio (traz a câmara virtual) e fecha a 'Câmara Virtual' do próprio OBS." % e)[:300]
    finally:
        VCAM.update(on=False, nome="")


def vcam(ligar):
    if ligar and not VCAM["on"]:
        VCAM.update(on=True, erro="")
        VCAM["parar"] = threading.Event()
        VCAM["th"] = threading.Thread(target=_vcam_loop, args=(VCAM["parar"],), daemon=True)
        VCAM["th"].start()
    elif not ligar and VCAM["on"]:
        VCAM["parar"].set()
        if VCAM["th"] is not None:
            VCAM["th"].join(timeout=4)
        VCAM.update(on=False, nome="")
    return VCAM["on"]


def abrir_pasta_capt(qual):
    pasta = PASTA_VIDEOS if qual == "videos" else PASTA_FOTOS
    os.makedirs(pasta, exist_ok=True)
    try:
        if os.name == "nt":
            os.startfile(pasta)
        else:
            subprocess.Popen(["xdg-open", pasta])
    except Exception:
        pass


def acao_captura(d):
    """Pedidos do separador Captura do painel: foto, gravar, abrir pasta."""
    c = d.get("cap")
    if c == "foto":
        n = tirar_foto()
        return {"ok": bool(n), "ficheiro": n}
    if c == "gravar":
        ok = gravar(bool(d.get("on")), 720 if int(d.get("alt", 1080)) == 720 else 1080)
        return {"ok": ok, "gravando": GRAV["on"]}
    if c == "procurar":
        DISP["lista"] = None
        return {"ok": True}
    if c == "vcam":
        vcam(bool(d.get("on")))
        return {"ok": True, "vcam": VCAM["on"]}
    if c == "pasta":
        abrir_pasta_capt(d.get("qual"))
        return {"ok": True}
    return {"ok": False}


def estado_captura():
    try:
        livre = shutil.disk_usage(os.path.dirname(CAPT_DIR)).free / 1e9
    except Exception:
        livre = 0
    if DISP["lista"] is None and not DISP["ocupado"]:
        threading.Thread(target=_procurar_disp, daemon=True).start()
    return {"dispositivos": DISP["lista"], "msg": CAPTURA.get("msg", ""), "res": CAPTURA.get("res"), "fps": CAPTURA.get("fps", 0), "grav": GRAV["on"],
            "grav_s": int(time.time() - GRAV["t0"]) if GRAV["on"] else 0, "arq": GRAV["arq"] if GRAV["on"] else "",
            "vcam": VCAM["on"], "vcam_nome": VCAM["nome"], "vcam_erro": VCAM["erro"], "vcam_inst": VCAM["a_instalar"], "livre": round(livre, 1), "pasta_fotos": PASTA_FOTOS, "pasta_videos": PASTA_VIDEOS}


PAINEL = None            # o painel (iniciar.py) regista-se aqui: estado_web() e acao_web()
ESTADO = {"obs": True, "pagina_visto": 0.0, "fechar": False}      # a sobreposição OBS pode ser desligada (o resto do servidor continua)


def ler_config():
    return config.ler()


TIPOS = {".html": "text/html; charset=utf-8", ".png": "image/png", ".json": "application/json"}


def notificar(titulo, texto):
    """Notificação do Windows (balão na área de notificações). Só no Windows e se estiver ligada nas Definições."""
    if os.name != "nt":
        return
    try:
        if not ler_config().get("notificar", True):
            return
        import subprocess
        env = dict(os.environ, NT_T=str(titulo)[:60], NT_X=str(texto)[:200], NT_I=os.path.join(AQUI, "icone.ico"))
        ps = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
              "$n=New-Object System.Windows.Forms.NotifyIcon;"
              "try{$n.Icon=New-Object System.Drawing.Icon($env:NT_I)}catch{$n.Icon=[System.Drawing.SystemIcons]::Information};"
              "$n.Visible=$true;$n.ShowBalloonTip(6000,$env:NT_T,$env:NT_X,[System.Windows.Forms.ToolTipIcon]::Info);"
              "Start-Sleep -Seconds 7;$n.Dispose()")
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], env=env,
                         creationflags=0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


COPIAS = os.path.join(AQUI, "copias")


def copia_seguranca():
    """Guarda um .zip datado com a coleção e os perfis (só se algo mudou desde a última cópia). Mantém as últimas 20."""
    import zipfile, hashlib, glob
    ficheiros = [SAIDA, os.path.join(AQUI, "perfis.json")] + glob.glob(os.path.join(AQUI, "perfis", "*.json"))
    ficheiros = [f for f in ficheiros if os.path.isfile(f)]
    if not ficheiros:
        return None
    h = hashlib.sha1()
    for f in sorted(ficheiros):
        with open(f, "rb") as fp:
            h.update(os.path.basename(f).encode() + fp.read())
    marca = h.hexdigest()
    os.makedirs(COPIAS, exist_ok=True)
    ult = os.path.join(COPIAS, ".ultima")
    try:
        if open(ult).read().strip() == marca:
            return None
    except Exception:
        pass
    nome = "elementais_%s.zip" % time.strftime("%Y-%m-%d_%H%M")
    with zipfile.ZipFile(os.path.join(COPIAS, nome), "w", zipfile.ZIP_DEFLATED) as z:
        for f in ficheiros:
            z.write(f, os.path.relpath(f, AQUI))
    with open(ult, "w") as fp:
        fp.write(marca)
    for velho in sorted(glob.glob(os.path.join(COPIAS, "elementais_*.zip")))[:-20]:
        try:
            os.remove(velho)
        except OSError:
            pass
    return nome


def vigiar_copias(log=None):
    while True:
        try:
            n = copia_seguranca()
            if n and log:
                log("Cópia de segurança guardada: copias/" + n)
        except Exception:
            pass
        time.sleep(6 * 3600)


class Servidor(BaseHTTPRequestHandler):
    """Serve a sobreposição (OBS) e o estado, só neste PC (localhost)."""

    def _cors(self):
        # permite que a página dos Elementais (noutro endereço) fale com este PC
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def _so_local(self):
        """Painel: só aceita pedidos feitos pela própria janela do painel (nunca por um site)."""
        host = (self.headers.get("Host") or "").lower()
        if host not in ("localhost:%d" % PORTA, "127.0.0.1:%d" % PORTA):
            return False
        org = self.headers.get("Origin")
        return not org or org.lower() in ("http://localhost:%d" % PORTA, "http://127.0.0.1:%d" % PORTA)

    def _json(self, obj, codigo=200):
        dados = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", TIPOS[".json"])
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _remoto(self):
        """True se o pedido vem de outro aparelho (celular no Wi-Fi) e não deste PC."""
        return self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def do_POST(self):
        rota = self.path.split("?")[0]
        if self._remoto() and rota in ("/fechar", "/config", "/painel/acao"):
            self.send_error(403)         # o celular só troca as marcações; não mexe nas definições do PC
            return
        if rota == "/painel/video/parte":
            import re as _re
            try:
                nome = (self.path.split("f=")[1].split("&")[0]) if "f=" in self.path else ""
                if not self._so_local() or not _re.match(r"^video_[0-9-]{15}\.(mp4|webm)$", nome):
                    self._json({"erro": "recusado"}, 403)
                    return
                n = int(self.headers.get("Content-Length", 0))
                if n <= 0 or n > 64 * 1024 * 1024:
                    self._json({"erro": "tamanho"}, 400)
                    return
                os.makedirs(PASTA_VIDEOS, exist_ok=True)
                resto = n
                with open(os.path.join(PASTA_VIDEOS, nome), "ab") as f:
                    while resto > 0:
                        b = self.rfile.read(min(1 << 20, resto))
                        if not b:
                            break
                        f.write(b)
                        resto -= len(b)
                self._json({"ok": True})
            except Exception:
                self._json({"erro": "falhou"}, 500)
            return
        if rota == "/painel/acao":
            if not self._so_local() or PAINEL is None:
                self._json({"erro": "recusado"}, 403)
                return
            try:
                n = int(self.headers.get("Content-Length", 0))
                d = json.loads(self.rfile.read(min(n, 20000)).decode("utf-8"))
                self._json(PAINEL.acao_web(d) or {"ok": True})
            except Exception:
                self._json({"erro": "pedido inválido"}, 400)
            return
        if rota == "/nuvem/criar":            # cria o código da nuvem (o navegador não consegue ler o cabeçalho com o código)
            try:
                import urllib.request
                n = int(self.headers.get("Content-Length", 0))
                corpo = self.rfile.read(min(n, 400000))
                req = urllib.request.Request("https://jsonblob.com/api/jsonBlob", data=corpo, method="POST",
                                             headers={"Content-Type": "application/json", "Accept": "application/json",
                                                      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
                                                      "Origin": "https://jsonblob.com", "Referer": "https://jsonblob.com/"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    loc = r.headers.get("Location") or r.headers.get("X-jsonblob") or ""
                bid = loc.rstrip("/").split("/")[-1]
                self._json({"id": bid} if bid else {"erro": "sem código"}, 200 if bid else 502)
            except Exception as e:
                self._json({"erro": str(e)[:120]}, 502)
            return
        if rota == "/fechar":                 # pedido do vigia quando o Fortnite fecha
            if self.headers.get("X-Vigia") == "1" and not self.headers.get("Origin"):   # um site (que envia Origin) não consegue fechar o painel
                ESTADO["fechar"] = True
                self.send_response(200)
            else:
                self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if rota not in ("/estado", "/config", "/perfis"):
            self.send_error(404)
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            d = json.loads(self.rfile.read(min(n, 100000)).decode("utf-8"))
            if rota == "/perfis":                 # a página muda / cria / renomeia contas
                acao = d.get("acao")
                if acao == "trocar":
                    perfis.trocar(str(d.get("id")))
                elif acao == "novo":
                    pf = perfis.novo(str(d.get("nome") or "")[:24] or None)
                    perfis.trocar(pf["id"])
                elif acao == "renomear" and str(d.get("nome") or "").strip():
                    perfis.definir(str(d.get("id")), nome=str(d["nome"]).strip()[:24])
                self.send_response(200)
                self._cors()
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if rota == "/config":
                config.guardar(opacidade=float(d.get("opacidade", 0.6)))
                self.send_response(200)
                self._cors()
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            lista = []
            for x in d.get("found", []):
                x = int(x)
                if 1 <= x <= TOTAL and x not in IGNORAR and x not in lista:
                    lista.append(x)
            dom = None
            if "dominated" in d:
                dom = []
                for x in d.get("dominated", []):
                    x = int(x)
                    if 1 <= x <= TOTAL and x not in IGNORAR and x not in dom:
                        dom.append(x)
            inf = None
            if "inf" in d:
                inf = []
                for x in d.get("inf", []):
                    x = int(x)
                    if 1 <= x <= 61 and x not in inf:
                        inf.append(x)
            infdom = None
            if "infdom" in d:
                infdom = []
                for x in d.get("infdom", []):
                    x = int(x)
                    if 1 <= x <= 61 and x not in infdom:
                        infdom.append(x)
            extra = _extra_valido(d.get("extra")) if "extra" in d else None
            guardar(lista, dom, inf, infdom, extra)
            self.send_response(200)
        except Exception:
            self.send_response(400)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _stream_captura(self, hd=False):
        """Imagem em direto da placa como vídeo MJPEG (~30 fps) para o separador Captura."""
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        kind = "ext"
        if "k=" in self.path:
            kind = self.path.split("k=")[1].split("&")[0][:8] or "ext"
        chave = (self.client_address[0], kind)
        STREAMS[chave] = STREAMS.get(chave, 0) + 1          # um stream novo do mesmo tipo fecha o antigo (evita encher as ligações do navegador)
        meu = STREAMS[chave]
        try:
            while STREAMS.get(chave) == meu:
                CAPTURA["ver"] = time.time()
                fn = CAPTURA.get("ler")
                fr = fn() if fn else None
                if fr is None or not str(CAPTURA.get("fonte", "")).startswith("placa"):
                    time.sleep(0.3)
                    if time.time() - CAPTURA["t"] > 10:
                        return
                    continue
                jpg = _jpg(fr, 1920 if hd else 1280, 85 if hd else 72)
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")
                time.sleep(0.03)
        except Exception:
            return

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/painel/captura.mjpg":
            if not self._so_local():
                self.send_error(403)
                return
            self._stream_captura(hd="hd=1" in self.path)
            return
        if p in ("/painel/captura.jpg", "/painel/capturas") or p.startswith("/painel/capturas/"):
            if not self._so_local():
                self.send_error(403)
                return
            if p == "/painel/captura.jpg":
                CAPTURA["ver"] = time.time()                 # alguém está a ver: a placa lê à velocidade máxima
                fn = CAPTURA.get("ler")
                fr = fn() if (fn and str(CAPTURA.get("fonte", "")).startswith("placa")) else None
                hd = "hd=1" in self.path
                ch = JPG_CACHE.setdefault(hd, [0.0, b""])
                if fr is not None and time.time() - ch[0] > 0.012:      # até ~60 imagens por segundo; se vários pedidos coincidirem, reaproveita a mesma
                    ch[1], ch[0] = _jpg(fr, 1920 if hd else 1280, 85 if hd else 72), time.time()
                dados, tipo = (ch[1] if fr is not None else b""), "image/jpeg"
            elif p == "/painel/capturas":
                dados, tipo = json.dumps({"lista": lista_capturas()[::-1], "fonte": CAPTURA["fonte"],
                                          "viva": time.time() - CAPTURA["t"] < 5, **estado_captura()}).encode(), TIPOS[".json"]
            else:
                nome = os.path.basename(p)
                try:
                    with open(os.path.join(CAPT_DIR, nome), "rb") as fh:
                        dados, tipo = fh.read(), "image/jpeg"
                except OSError:
                    self.send_error(404)
                    return
            if not dados:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)
            return
        if p in ("/painel", "/painel/estado"):
            if not self._so_local() or PAINEL is None:
                self.send_error(403)
                return
            if p == "/painel/estado":
                try:
                    self._json(PAINEL.estado_web())
                except Exception as e:
                    self._json({"erro": str(e)}, 500)
                return
            try:
                with open(os.path.join(AQUI, "painel.html"), "rb") as fh:
                    dados = fh.read()
            except OSError:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", TIPOS[".html"])
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)
            return
        if p == "/pagina":
            f = os.path.join(AQUI, "pagina.html")
        elif p in ("/", "/overlay"):
            if not ESTADO["obs"]:
                self.send_error(404, "Sobreposicao OBS desativada")
                return
            f = os.path.join(AQUI, "overlay.html")
        elif p == "/estado":
            if self.headers.get("Origin") or self.headers.get("X-Pagina"):        # a página é que envia Origin / X-Pagina
                ESTADO["pagina_visto"] = time.time()
            d = None
            for _ in range(4):                      # o ficheiro pode estar a ser trocado/escrito: tenta de novo
                try:
                    with open(SAIDA, encoding="utf-8") as fh:
                        d = json.load(fh)
                    break
                except FileNotFoundError:
                    break
                except Exception:
                    time.sleep(0.05)
            if d is None:
                d = {"found": [], "last": None}
            pf = perfis.ativo()
            d["perfil"], d["perfil_nome"] = pf["id"], pf["nome"]
            dados = json.dumps(d, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", TIPOS[".json"])
            self.send_header("Cache-Control", "no-store")
            self._cors()
            self.end_headers()
            self.wfile.write(dados)
            return
        elif p == "/perfis":
            dados = json.dumps({"ativo": perfis.ativo()["id"],
                                "lista": [{"id": x["id"], "nome": x["nome"]} for x in perfis.lista()]},
                               ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", TIPOS[".json"])
            self.send_header("Cache-Control", "no-store")
            self._cors()
            self.end_headers()
            self.wfile.write(dados)
            return
        elif p == "/config":
            dados = json.dumps(ler_config()).encode()
            self.send_response(200)
            self.send_header("Content-Type", TIPOS[".json"])
            self.send_header("Cache-Control", "no-store")
            self._cors()
            self.end_headers()
            self.wfile.write(dados)
            return
        elif p.startswith("/refs/") and ".." not in p:
            f = os.path.join(AQUI, p.lstrip("/"))
        else:
            f = None
        if not f or not os.path.isfile(f):
            if p == "/estado":
                dados = b'{"found":[],"last":null}'
                self.send_response(200)
                self.send_header("Content-Type", TIPOS[".json"])
                self.send_header("Cache-Control", "no-store")
                self._cors()
                self.end_headers()
                self.wfile.write(dados)
                return
            self.send_error(404)
            return
        with open(f, "rb") as fh:
            dados = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", TIPOS.get(os.path.splitext(f)[1], "application/octet-stream"))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.wfile.write(dados)

    def log_message(self, *args):
        pass


SERVIDOR = None


def ip_lan():
    """Endereço deste PC na rede de casa (para abrir a página no celular)."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "IP-DO-PC"


def endereco_celular():
    return "http://%s:%d/pagina" % (ip_lan(), PORTA)


def iniciar_servidor():
    global SERVIDOR
    lan = bool(ler_config().get("celular"))
    try:
        s = ThreadingHTTPServer(("0.0.0.0" if lan else "127.0.0.1", PORTA), Servidor)
    except OSError:
        print("Aviso: a porta %d está ocupada; a sobreposição OBS não ficou disponível." % PORTA)
        return
    SERVIDOR = s
    threading.Thread(target=s.serve_forever, daemon=True).start()
    print("Sobreposição para o OBS: http://localhost:%d/overlay" % PORTA)
    if lan:
        print("Página no celular (mesmo Wi-Fi): " + endereco_celular())


def reiniciar_servidor():
    """Volta a abrir o servidor (ex.: depois de ligar/desligar o acesso do celular)."""
    global SERVIDOR
    s, SERVIDOR = SERVIDOR, None
    if s is not None:
        try:
            s.shutdown()
            s.server_close()
        except Exception:
            pass
    iniciar_servidor()


class FonteImagem:
    """De onde vêm as imagens: o ecrã do PC (mss) ou uma placa de captura (aparece como câmara, via OpenCV).
    Na placa, uma thread própria vai lendo e guarda sempre a imagem mais recente: o resto do programa nunca fica
    à espera da placa (antes, uma leitura lenta ou parada fazia o painel e o rastreador pararem)."""

    def __init__(self, monitor=1, camara=0, aviso=print):
        self.monitor, self.camara, self.aviso = monitor, camara, aviso
        self.sct = self.cap = self.mon = None
        self._ult, self._ult_t, self._lock = None, 0.0, threading.Lock()
        self._fim = threading.Event()
        self._th = None
        self._reaberto = 0.0
        self._bom = None
        self._n, self._n_t = 0, time.time()

    def _av(self, txt):
        CAPTURA["msg"] = txt                    # o separador Captura mostra o último motivo
        self.aviso(txt)

    def __enter__(self):
        if self.camara:
            self._th = threading.Thread(target=self._leitor, daemon=True)
            self._th.start()
        else:
            import mss
            self.sct = mss.mss()
            self.mon = self.sct.monitors[self.monitor]
        return self

    def __exit__(self, *a):
        self._fim.set()
        if self._th is not None:
            self._th.join(timeout=3)
        if self.cap is not None:
            self.cap.release()
        if self.sct is not None:
            self.sct.close()

    def _abrir_camara(self):
        """Abre a placa de captura de qualquer marca: tenta vários drivers do Windows, formatos (MJPG, YUY2, NV12 ou o que a
        placa escolher) e resoluções, e fica com o melhor que entregar imagem a sério. Lembra o que funcionou para reabrir depressa."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        i = self.camara - 1
        drivers = [cv2.CAP_DSHOW, getattr(cv2, "CAP_MSMF", 1400), cv2.CAP_ANY] if sys.platform == "win32" else [cv2.CAP_ANY]
        res = {1: (3840, 2160, 60), 2: (1920, 1080, 60), 3: (1920, 1080, 30)}
        modos = [(3840, 2160, 60), (3840, 2160, 30), (1920, 1080, 60), (1920, 1080, 30), (1280, 720, 60), (1280, 720, 30)]
        if PLACA_MODO in res:
            modos = [m for m in modos if m[0] <= res[PLACA_MODO][0]]
            if res[PLACA_MODO] in modos:
                modos.remove(res[PLACA_MODO])
            modos.insert(0, res[PLACA_MODO])
        combos = [(w, h, f, fm) for (w, h, f) in modos for fm in ("MJPG", "YUY2", "NV12", None)]
        abriu = [False]

        def imagem_ok(cap, largura):
            for _ in range(10):
                r, fr = cap.read()
                if r and fr is not None and fr.size and fr.shape[1] >= largura * 0.9 and float(fr[::16, ::16].mean()) > 0.5:
                    return True
            return False

        def tentar(drv, lista):
            """Abre a placa uma só vez com este driver e experimenta os modos da lista (None = modo automático da placa)."""
            try:
                cap = cv2.VideoCapture(i, drv)
            except Exception:
                return None
            if not cap.isOpened():
                cap.release()
                return None
            abriu[0] = True
            for c in lista:
                if self._fim.is_set():
                    break
                try:
                    if c:
                        w, h, fps, fm = c
                        if fm:
                            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fm))
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
                        cap.set(cv2.CAP_PROP_FPS, fps)
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                except Exception:
                    pass
                if imagem_ok(cap, c[0] if c else 320):
                    self.cap = cap
                    self._bom = (drv, c, PLACA_MODO)
                    if c:
                        self._av("Placa de captura %d: %dx%d a %d fps (%s)." % (self.camara, c[0], c[1], c[2], c[3] or "formato automático"))
                    else:
                        self._av("Placa de captura %d: modo automático da placa (%dx%d)." % (self.camara, int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))))
                    return True
            cap.release()
            return False

        if self._bom and self._bom[2] == PLACA_MODO and tentar(self._bom[0], [self._bom[1]]):       # reabrir depressa com o que já funcionou
            return True
        for drv in drivers:
            r = tentar(drv, combos + [None])           # nada do que pedi funcionou? aceita o que a placa entregar sozinha
            if r:
                return True
            if self._fim.is_set():
                return False
        if abriu[0]:
            self._av("A placa de captura %d abre mas não envia imagem (consola desligada ou sem sinal, ou outro programa, como o OBS ou o 4K Capture Utility, está a usá-la)." % self.camara)
        else:
            self._av("Não consegui abrir a placa de captura %d (está ligada? Outro programa, como o OBS, pode estar a usá-la). Experimenta a placa 2, 3 ou 4 nas Definições." % self.camara)
        return False

    def _leitor(self):
        falhas = 0
        while not self._fim.is_set():
            if self.cap is None or not self.cap.isOpened():
                if not self._abrir_camara():
                    self._fim.wait(3.0)
                    continue
            lim = 0.0 if time.time() - CAPTURA.get("ver", 0) < 3 else 0.08       # com a imagem em direto aberta lê todas as imagens da placa (sem atraso)
            # grab() é barato (só tira a imagem da placa); só descodifica (retrieve) ~12 vezes por segundo, mesmo em 4K60
            ok = self.cap.grab()
            if ok:
                self._n += 1
                if time.time() - self._n_t >= 1.0:
                    CAPTURA["fps"] = round(self._n / (time.time() - self._n_t))
                    self._n, self._n_t = 0, time.time()
            if ok and time.time() - self._ult_t < lim:
                falhas = 0
                continue
            fr = self.cap.retrieve()[1] if ok else None
            if ok and fr is not None:
                falhas = 0
                CAPTURA["res"] = [int(fr.shape[1]), int(fr.shape[0])]
                if fr.shape[1] > 2560:              # 4K: o reconhecimento trabalha a 2560 de largura (igual, mas mais leve)
                    fr = cv2.resize(fr, (2560, int(fr.shape[0] * 2560 / fr.shape[1])), interpolation=cv2.INTER_AREA)
                with self._lock:
                    self._ult, self._ult_t = fr, time.time()
            else:
                falhas += 1
                self._fim.wait(0.05)
                if falhas >= 60:                    # ~3 s sem imagem: volta a abrir a placa
                    falhas = 0
                    if self.cap is not None:
                        self.cap.release()
                        self.cap = None

    def ler(self):
        if not self.camara:
            return np.array(self.sct.grab(self.mon))[:, :, :3].copy()
        with self._lock:
            fr, t = self._ult, self._ult_t
        if fr is None or time.time() - t > 3.0:
            return None
        return fr[:, :, :3].copy()


class Rastreio:
    """Lê o ecrã numa thread e guarda os elementais novos. Pode ser ligado e desligado à vontade."""

    def __init__(self, monitor=1, intervalo=0.4, aviso=print, camara=0):
        self.monitor, self.intervalo, self.aviso = monitor, intervalo, aviso
        self.camara = camara             # 0 = ler o ecrã; N = placa de captura n.º N (consola)
        self._parar = threading.Event()
        self._thread = None
        self._refs = None
        self._frame = None

    @property
    def ativo(self):
        return self._thread is not None and self._thread.is_alive()

    def iniciar(self):
        if self.ativo:
            return
        self._parar.clear()
        self._thread = threading.Thread(target=self._correr, daemon=True)
        self._thread.start()

    def parar(self):
        self._parar.set()
        if self._thread:
            self._thread.join(timeout=5)
        self._thread = None

    def _correr(self):
        try:
            if self._refs is None:
                self._refs = carregar_refs()
            visto = 0.0
            votos, melhor_frame, sem_aviso = [], None, 0
            vx1, x1_visto, x1_sem, x1_aviso, x1_frame = [], 0.0, 0, 0.0, None
            if self.camara:
                self.aviso("Rastreador ligado (placa de captura %d). Quando aparecer 'NOVO - FOI PARA A COLEÇÃO' "
                           "o elemental é guardado." % self.camara)
            else:
                self.aviso("Rastreador ligado (monitor %d). Quando aparecer 'NOVO - FOI PARA A COLEÇÃO' "
                           "o elemental é guardado." % self.monitor)

            def marcar_extra(i, c, coroa):
                k, idx = ("ov", i - 1000) if i < 2000 else ("run", i - 2000)
                nome = "Override" if k == "ov" else "Runners"
                ex = dict(ler_extra() or {})
                ex.setdefault("ov", []); ex.setdefault("run", []); ex.setdefault("ovd", []); ex.setdefault("rund", [])
                ex["v"] = 3
                lista, dl = ex[k], ex[k + "d"]
                novo = idx not in lista
                if novo:
                    lista.append(idx); lista.sort()
                if coroa and idx not in dl:
                    dl.append(idx); dl.sort()
                    ex[k + "d"] = dl
                    novo = True
                if not novo:
                    self.aviso("%s n.º %d já estava guardado." % (nome, idx + 1))
                    return
                guardar(ler_estado(), None, None, None, _extra_valido(ex))
                self.aviso("%s %s: n.º %d (confiança %.2f)" % (nome, "X1 DOMINADO" if coroa else "novo", idx + 1, c))
                if self._frame is not None:
                    guardar_captura(self._frame, "%s n.º %d" % (nome, idx + 1), coroa)
                notificar("X1 dominado!" if coroa else "Elemental novo!", "%s n.º %d" % (nome, idx + 1))

            def aceitar(i, c):
                if i >= 1000:
                    return marcar_extra(i, c, False)
                if i > 100:              # elemental da temporada Infinito
                    inf = ler_inf()
                    if i - 100 not in inf:
                        inf.append(i - 100)
                        guardar(ler_estado(), None, inf)
                        self.aviso("Novo elemental Infinito: n.º %02d (confiança %.2f)  total %d/%d" % (i - 100, c, len(inf), dados.TOTAL_INF))
                        if self._frame is not None:
                            guardar_captura(self._frame, dados.descricao_inf(i - 101))
                        notificar("Elemental novo!", "%s  (%d/%d)" % (dados.descricao_inf(i - 101), len(inf), dados.TOTAL_INF))
                    else:
                        self.aviso("Elemental Infinito n.º %02d já estava guardado." % (i - 100))
                    return
                ordem = ler_estado()     # inclui o que foi marcado à mão na página
                if i not in ordem:
                    ordem.append(i)
                    guardar(ordem)
                    self.aviso("Novo elemental: n.º %02d (confiança %.2f)  total %d/%d"
                               % (i, c, len(ordem), TOTAL - len(IGNORAR)))
                    if self._frame is not None:
                        guardar_captura(self._frame, dados.descricao(i - 1))
                    try:
                        notificar("Elemental novo!", "%s  (%d/%d)" % (dados.descricao(i - 1), len(ordem), TOTAL - len(IGNORAR)))
                    except Exception:
                        pass
                else:
                    self.aviso("Elemental n.º %02d já estava guardado." % i)

            def dominar(i, c):
                if i >= 1000:
                    return marcar_extra(i, c, True)
                if i > 100:
                    inf, idm = ler_inf(), ler_infdom()
                    if i - 100 in idm:
                        self.aviso("Elemental Infinito n.º %02d já tinha a coroa." % (i - 100))
                        return
                    idm.append(i - 100)
                    if i - 100 not in inf:
                        inf.append(i - 100)
                    guardar(ler_estado(), None, inf, idm)
                    self.aviso("X1 DOMINADO (Infinito): n.º %02d recebeu a coroa (confiança %.2f)" % (i - 100, c))
                    if self._frame is not None:
                        guardar_captura(self._frame, dados.descricao_inf(i - 101), True)
                    notificar("X1 dominado!", dados.descricao_inf(i - 101))
                    return
                ordem = ler_estado()
                dom = ler_dominados()
                if i in dom:
                    self.aviso("Elemental n.º %02d já tinha a coroa (X1 dominado)." % i)
                    return
                dom.append(i)
                if i not in ordem:
                    ordem.append(i)
                guardar(ordem, dom)
                self.aviso("X1 DOMINADO: elemental n.º %02d recebeu a coroa (confiança %.2f)  coroas %d" % (i, c, len(dom)))
                if self._frame is not None:
                    guardar_captura(self._frame, dados.descricao(i - 1), True)
                try:
                    notificar("X1 dominado!", dados.descricao(i - 1))
                except Exception:
                    pass

            falhas_seguidas, ult_erro = 0, 0.0
            while not self._parar.is_set():
                try:
                    with FonteImagem(self.monitor, self.camara, self.aviso) as sct:
                        while not self._parar.is_set():
                            frame = sct.ler()
                            if frame is None:
                                self._parar.wait(1.0)
                                continue
                            self._frame = frame
                            CAPTURA["ler"] = sct.ler
                            if time.time() - CAPTURA["t"] > 0.6:
                                CAPTURA["t"] = time.time()
                                if self.camara:           # pré-visualização só da placa de captura; o ecrã inteiro mostraria outras janelas
                                    CAPTURA["jpg"] = _jpg(frame, 640, 65)
                                    CAPTURA["fonte"] = "placa %d" % self.camara
                                else:
                                    CAPTURA["fonte"] = "monitor %d (sem pré-visualização)" % self.monitor
                            espera = self.intervalo
                            x1_agora = x1_dominado(frame)
                            if x1_agora and time.time() - x1_visto <= 6:
                                self._parar.wait(espera)        # banner X1 já tratado: não o confundir com um elemental novo
                                continue
                            if x1_agora:
                                # banner "EXTRAIU COM SUCESSO / X1 DOMINADO": lê o ícone por cima do texto
                                espera = min(espera, 0.15)
                                x1_sem = 0
                                x1_frame = frame
                                if time.time() - x1_aviso > 8:
                                    x1_aviso = time.time()
                                    self.aviso("Vi o banner 'X1 DOMINADO': a ler o elemental...")
                                pz = pontuacoes(frame, self._refs, forcar=True)
                                r = decidir(pz) if pz else None
                                if r:
                                    x1_visto = time.time()
                                    dominar(*r)
                                    vx1 = []
                                elif pz:
                                    o = sorted(pz, key=lambda k: -pz[k])
                                    vx1.append((o[0], pz[o[0]], pz[o[0]] - pz[o[1]]))
                                    ids = [v[0] for v in vx1]
                                    lider = max(set(ids), key=ids.count)
                                    sc = [v[1] for v in vx1 if v[0] == lider]
                                    mg = [v[2] for v in vx1 if v[0] == lider]
                                    if len(sc) >= 3 and ids.count(lider) >= 0.7 * len(ids) and sum(sc) / len(sc) >= 0.55 and sum(mg) / len(mg) >= 0.03:
                                        x1_visto = time.time()
                                        dominar(lider, max(sc))
                                        vx1 = []
                                self._parar.wait(espera)
                                continue
                            if vx1:
                                x1_sem += 1
                                if x1_sem >= 4:
                                    self.aviso("Vi 'X1 DOMINADO' mas não reconheci o elemental. Põe a coroa à mão na página (botão direito) e envia a captura da pasta 'falhas'.")
                                    try:
                                        os.makedirs(os.path.join(AQUI, "falhas"), exist_ok=True)
                                        cv2.imwrite(os.path.join(AQUI, "falhas", "x1_%s.png" % time.strftime("%H%M%S")), x1_frame)
                                    except Exception:
                                        pass
                                    vx1 = []
                            pts = pontuacoes(frame, self._refs) if time.time() - visto > 6 else None
                            if pts:
                                sem_aviso = 0
                                espera = min(espera, 0.15)          # o aviso dura pouco: lê mais depressa
                                r = decidir(pts)
                                if r:
                                    visto = time.time()      # o aviso dura uns segundos: conta uma só vez
                                    aceitar(*r)
                                    votos, melhor_frame = [], None
                                elif not ULT["texto"]:
                                    pass                    # texto do aviso não confirmado (outro idioma?): sem votos, só um frame muito certo
                                else:
                                    ordem = sorted(pts, key=lambda k: -pts[k])
                                    votos.append((ordem[0], pts[ordem[0]], pts[ordem[0]] - pts[ordem[1]]))
                                    if melhor_frame is None or pts[ordem[0]] > melhor_frame[1][ordem[0]]:
                                        melhor_frame = (frame, pts)
                                    # vários frames a apontar para o mesmo elemental, mesmo com pouca margem, chegam
                                    ids = [v[0] for v in votos]
                                    lider = max(set(ids), key=ids.count)
                                    sc = [v[1] for v in votos if v[0] == lider]
                                    mg = [v[2] for v in votos if v[0] == lider]
                                    if (len(sc) >= 3 and ids.count(lider) >= 0.7 * len(ids)
                                            and sum(sc) / len(sc) >= 0.60 and sum(mg) / len(mg) >= 0.04):
                                        visto = time.time()
                                        aceitar(lider, max(sc))
                                        votos, melhor_frame = [], None
                            elif votos:
                                sem_aviso += 1
                                if sem_aviso >= 4:                  # o aviso desapareceu sem ser reconhecido
                                    nome = guardar_falha(*melhor_frame) if melhor_frame else None
                                    self.aviso("Vi o aviso de novo elemental mas não o reconheci. Marca-o à mão em Coleção%s."
                                               % (" (captura em falhas/%s)" % nome if nome else ""))
                                    votos, melhor_frame = [], None
                            self._parar.wait(espera)
                    break                                  # só chega aqui quando o utilizador desliga
                except Exception as e:                      # um erro isolado não pode desligar o rastreador
                    if time.time() - ult_erro > 60:
                        falhas_seguidas = 0
                    ult_erro = time.time()
                    falhas_seguidas += 1
                    self.aviso("Erro no rastreador (a continuar): %s" % e)
                    if falhas_seguidas >= 30:
                        raise
                    self._parar.wait(min(5.0, 0.5 * falhas_seguidas))
        except Exception as e:
            self.aviso("Erro no rastreador: %s" % e)
        finally:
            self.aviso("Rastreador desligado.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--monitor", type=int, default=1)
    ap.add_argument("--camara", type=int, default=0, help="n.º da placa de captura (1, 2...) em vez do ecrã")
    ap.add_argument("--intervalo", type=float, default=0.4)
    ap.add_argument("--imagem")
    a = ap.parse_args()
    if a.imagem:
        refs = carregar_refs()
        frame = cv2.imread(a.imagem, cv2.IMREAD_COLOR)
        print("Aviso visível:", aviso_visivel(frame))
        print("Resultado:", reconhecer(frame, refs))
        return
    iniciar_servidor()
    r = Rastreio(a.monitor, a.intervalo, camara=a.camara)
    r.iniciar()
    print("(Ctrl+C para parar)")
    while r.ativo:
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nParado.")
