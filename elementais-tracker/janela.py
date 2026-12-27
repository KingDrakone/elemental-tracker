# -*- coding: utf-8 -*-
"""Janela do programa (sem navegador): mostra o painel numa janela própria, com o ícone do elemental.
Usa o pywebview (Edge WebView2 no Windows). Uso: janela.py <endereço> [--fechar-tudo]"""
import json
import os
import sys
import threading
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
TITULO = "Elementais do Fortnite"


def tracker_pid(base):
    """None se o tracker não responde; senão o número do processo (muda quando o programa reinicia)."""
    try:
        with urllib.request.urlopen(base + "/painel/estado", timeout=6) as r:
            try:
                return json.loads(r.read().decode("utf8")).get("pid") or 0
            except Exception:
                return 0
    except Exception:
        return None


def tracker_vivo(base):
    return tracker_pid(base) is not None


def pedir_fecho(base, pid=None):
    try:
        rq = urllib.request.Request(base + "/fechar", data=b"", method="POST", headers={"X-Vigia": "1", "X-Pid": str(pid or "")})
        urllib.request.urlopen(rq, timeout=3).close()
    except Exception:
        pass


def decorar_janela():
    """Windows: ícone do elemental na janela/barra de tarefas e barra de título da cor da página."""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import byref, c_int, c_uint, c_void_p
        u = ctypes.windll.user32
        u.FindWindowW.restype = c_void_p
        u.LoadImageW.restype = c_void_p
        u.LoadImageW.argtypes = [c_void_p, ctypes.c_wchar_p, c_uint, c_int, c_int, c_uint]
        u.SendMessageW.argtypes = [c_void_p, c_uint, c_void_p, c_void_p]
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute.argtypes = [c_void_p, c_uint, c_void_p, c_uint]
        ico = os.path.join(AQUI, "icone.ico")
        grande, pequeno = None, None

        def atributo(hwnd, nr, valor):
            v = c_int(valor)
            dwm.DwmSetWindowAttribute(hwnd, nr, byref(v), 4)

        # várias tentativas: o Windows/pywebview podem repor o ícone e a cor depois de a janela abrir
        for i in range(40):
            hwnd = u.FindWindowW(None, TITULO)
            if hwnd:
                if grande is None:
                    grande = u.LoadImageW(None, ico, 1, 48, 48, 0x10)
                    pequeno = u.LoadImageW(None, ico, 1, 16, 16, 0x10)
                if grande:
                    u.SendMessageW(hwnd, 0x80, 1, grande)        # WM_SETICON, ICON_BIG
                if pequeno:
                    u.SendMessageW(hwnd, 0x80, 0, pequeno)       # ICON_SMALL
                for nr, val in ((20, 1), (19, 1),                # modo escuro da barra
                                (35, 0x241B0F),                  # cor da barra = fundo da página (#0f1b24)
                                (36, 0xC4E2EF),                  # cor do título (#efe2c4)
                                (34, 0x241B0F)):                 # cor da borda
                    atributo(hwnd, nr, val)
            time.sleep(0.5 if i < 20 else 2.0)
    except Exception:
        pass


def pasta_dados():
    """Pasta do perfil da janela (cookies e sessão Google). Fica no utilizador, não na pasta do programa."""
    raiz = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(raiz, "ElementaisFortnite", "janela")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        d = os.path.join(AQUI, "janela-dados")
        os.makedirs(d, exist_ok=True)
    return d


def pagina_erro():
    """Ecrã mostrado quando o programa não arranca: últimas linhas do elementais.log."""
    import html
    cauda = "(sem ficheiro elementais.log)"
    try:
        with open(os.path.join(AQUI, "elementais.log"), "r", encoding="utf-8", errors="replace") as f:
            cauda = "".join(f.readlines()[-25:]) or "(o ficheiro está vazio)"
    except Exception:
        pass
    return ("<body style='background:#0f1b24;color:#efe2c4;font-family:Segoe UI,sans-serif;padding:28px'>"
            "<h2>O programa ainda não arrancou</h2>"
            "<p>A janela está a espera do programa (pode demorar num portátil lento). Se isto não passar em 1 minuto, "
            "envia a imagem deste ecrã, ou o ficheiro <b>elementais.log</b> da pasta do programa.</p>"
            "<pre style='background:#0008;padding:12px;border-radius:10px;white-space:pre-wrap;font-size:12px'>"
            + html.escape(cauda) + "</pre></body>")


def main():
    url = next((a for a in sys.argv[1:] if a.startswith("http")), "http://localhost:8765/painel")
    base = url.split("/painel")[0]
    fechar_tudo = "--fechar-tudo" in sys.argv
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KingDrakone.ElementaisDoFortnite")
        except Exception:
            pass
    import webview
    janela = webview.create_window(TITULO, url, width=1180, height=880, min_size=(900, 600),
                                   background_color="#0f1b24")

    estado = {"trocou": False}

    def vigiar():                       # se o tracker fechar, esta janela fecha-se também
        falhas = 0
        pid0 = None
        t0 = time.time()
        while True:
            time.sleep(1.5)
            pid = tracker_pid(base)
            if pid0 is None and pid is None:
                if time.time() - t0 > 20 and not estado.get("msg"):
                    estado["msg"] = True          # em vez de um ecrã em branco, mostra o que correu mal
                    try:
                        janela.load_html(pagina_erro())
                    except Exception:
                        pass
                continue                  # o programa ainda está a arrancar (portáteis lentos): espera, não fecha
            if pid and estado.get("msg"):
                estado["msg"] = False         # arrancou finalmente: carrega o painel
                try:
                    janela.load_url(url)
                except Exception:
                    pass
            trocou = False
            if pid:
                if pid0 is None:
                    pid0 = pid
                    estado["pid"] = pid
                trocou = pid != pid0          # outro programa tomou o lugar (reinício): esta janela velha fecha
            falhas = 0 if pid is not None else falhas + 1
            estado["trocou"] = trocou
            if falhas >= 8 or trocou:           # só fecha depois de ~12 s sem resposta (um PC lento ou ocupado não conta)
                try:
                    janela.destroy()
                except Exception:
                    os._exit(0)
                return

    def arrancou():
        threading.Thread(target=decorar_janela, daemon=True).start()
        threading.Thread(target=vigiar, daemon=True).start()

    ico = os.path.join(AQUI, "icone.ico")
    gui = "edgechromium" if os.name == "nt" else None
    dados = pasta_dados()               # perfil guardado fora da pasta do programa: sobrevive às atualizações
    for extra in ({"icon": ico, "storage_path": dados, "private_mode": False},
                  {"icon": ico}, {}):   # versões antigas do pywebview não aceitam todos os parâmetros
        try:
            webview.start(arrancou, gui=gui, **extra)
            break
        except TypeError:
            continue
    if fechar_tudo and not estado["trocou"]:   # modo programa (num reinício não se fecha o programa novo): fechar a janela fecha o tracker
        pedir_fecho(base, estado.get("pid"))


if __name__ == "__main__":
    main()
