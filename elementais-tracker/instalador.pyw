# -*- coding: utf-8 -*-
"""Assistente de instalação do Elementais do Fortnite (Windows).
Páginas: Bem-vindo, Licença, Pasta, Opções, Instalação, Concluído."""
import os
import filecmp
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

AQUI = os.path.dirname(os.path.abspath(__file__))
NOME = "Elementais do Fortnite"
DEST_PADRAO = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Elementais")
SEM_JANELA = 0x08000000 if os.name == "nt" else 0
IGNORAR_PASTAS = {"pwa", "__pycache__", "perfis", "falhas", "copias", "capturas"}
IGNORAR_FICHEIROS = {"config.json", "elementais.json", "perfis.json", "vigia.log", "elementais.log"}
ROXO = "#2d0070"


def versao():
    try:
        with open(os.path.join(AQUI, "versao.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""


def licenca():
    try:
        with open(os.path.join(AQUI, "LICENCA.txt"), encoding="utf-8") as f:
            return f.read()
    except Exception:
        return "Elementais Tracker\nCopyright (c) 2026 King Drakone. Todos os direitos reservados."


def copiar(origem, destino, progresso=None):
    """Copia o programa (sem dados pessoais nem ficheiros gerados). Devolve o nº de ficheiros copiados."""
    if os.path.normcase(os.path.abspath(origem)) == os.path.normcase(os.path.abspath(destino)):
        return 0
    ficheiros = []
    for raiz, pastas, nomes in os.walk(origem):
        pastas[:] = [p for p in pastas if p not in IGNORAR_PASTAS]
        for n in nomes:
            if n in IGNORAR_FICHEIROS:
                continue
            ficheiros.append(os.path.join(raiz, n))
    for i, f in enumerate(ficheiros):
        rel = os.path.relpath(f, origem)
        alvo = os.path.join(destino, rel)
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
        try:
            shutil.copy2(f, alvo)
        except PermissionError:
            # o próprio instalador (Instalar.bat / instalador.pyw) está a correr e fica bloqueado: se for igual ou for ele, não faz mal
            try:
                igual = filecmp.cmp(f, alvo, shallow=False)
            except Exception:
                igual = False
            if not igual and os.path.basename(f).lower() not in ("instalar.bat", "instalador.pyw"):
                raise
        if progresso:
            progresso(i + 1, len(ficheiros))
    return len(ficheiros)


def atalho(pasta_especial, destino):
    ps = ("$w=New-Object -ComObject WScript.Shell; $p=[Environment]::GetFolderPath('%s'); "
          "$s=$w.CreateShortcut($p+'\\%s.lnk'); $s.TargetPath='%s'; $s.WindowStyle=7; "
          "$s.WorkingDirectory='%s'; $s.IconLocation='%s'; $s.Save()") % (
        pasta_especial, NOME, os.path.join(destino, "Elementais.bat"), destino, os.path.join(destino, "icone.ico"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       capture_output=True, creationflags=SEM_JANELA)
    return r.returncode == 0


def pip(*args):
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check"] + list(args),
                       capture_output=True, text=True, creationflags=SEM_JANELA)
    return r.returncode == 0


class Assistente(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Programa de Instalação")
        self.geometry("560x400")
        self.resizable(False, False)
        try:
            ico = os.path.join(AQUI, "icone.ico")
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.aceito = tk.BooleanVar(value=False)
        self.pasta = tk.StringVar(value=DEST_PADRAO)
        self.op_desk = tk.BooleanVar(value=True)
        self.op_menu = tk.BooleanVar(value=True)
        self.op_fn = tk.BooleanVar(value=False)
        self.op_abrir = tk.BooleanVar(value=True)
        self.pag = 0
        self.a_instalar = False
        self.feito = False
        self.erros = []
        # barra de botões (em baixo)
        ttk.Separator(self).pack(side="bottom", fill="x")
        barra = tk.Frame(self, height=44)
        barra.pack(side="bottom", fill="x")
        self.b_cancel = ttk.Button(barra, text="Cancelar", width=11, command=self.cancelar)
        self.b_cancel.pack(side="right", padx=(6, 12), pady=8)
        self.b_next = ttk.Button(barra, text="Avançar >", width=11, command=self.avancar)
        self.b_next.pack(side="right", pady=8)
        self.b_back = ttk.Button(barra, text="< Voltar", width=11, command=self.voltar)
        self.b_back.pack(side="right", pady=8)
        # faixa lateral + corpo
        lado = tk.Frame(self, width=150, bg=ROXO)
        lado.pack(side="left", fill="y")
        lado.pack_propagate(False)
        tk.Label(lado, text="Elementais\ndo Fortnite", bg=ROXO, fg="white", font=("Segoe UI", 15, "bold italic"),
                 justify="left").pack(anchor="w", padx=14, pady=(26, 6))
        tk.Label(lado, text="v" + versao(), bg=ROXO, fg="#cdbcf2", font=("Segoe UI", 9)).pack(anchor="w", padx=14)
        self.corpo = tk.Frame(self, bg="white")
        self.corpo.pack(side="left", fill="both", expand=True)
        self.mostra()

    # ---------- construção das páginas ----------
    def limpa(self):
        for w in self.corpo.winfo_children():
            w.destroy()

    def titulo(self, texto):
        tk.Label(self.corpo, text=texto, bg="white", font=("Segoe UI", 12, "bold"), justify="left",
                 wraplength=360, anchor="w").pack(anchor="w", padx=18, pady=(20, 10))

    def texto(self, texto, **kw):
        tk.Label(self.corpo, text=texto, bg="white", font=("Segoe UI", 9), justify="left", wraplength=370,
                 anchor="w", **kw).pack(anchor="w", padx=18, pady=3)

    def mostra(self):
        self.limpa()
        p = self.pag
        self.b_back.config(state="normal" if p in (1, 2, 3) else "disabled")
        self.b_next.config(text="Avançar >", state="normal")
        self.b_cancel.config(state="normal")
        if p == 0:
            self.titulo("Bem-vindo ao Programa de Instalação do %s" % NOME)
            self.texto("Este programa irá instalar o %s no seu computador." % NOME)
            self.texto("É recomendado que feche todas as aplicações abertas antes de continuar. "
                       "Isto evitará conflitos durante a instalação.")
            self.texto("Clique Avançar para continuar, Cancelar para sair do Programa de Instalação.")
        elif p == 1:
            self.titulo("Contrato de licença")
            self.texto("Leia os termos abaixo. Para continuar tem de os aceitar.")
            caixa = tk.Frame(self.corpo)
            caixa.pack(fill="both", expand=True, padx=18, pady=4)
            t = tk.Text(caixa, height=8, wrap="word", font=("Segoe UI", 9))
            sb = ttk.Scrollbar(caixa, command=t.yview)
            t.config(yscrollcommand=sb.set)
            t.insert("1.0", licenca())
            t.config(state="disabled")
            sb.pack(side="right", fill="y")
            t.pack(side="left", fill="both", expand=True)
            ttk.Checkbutton(self.corpo, text="Aceito os termos do contrato de licença", variable=self.aceito,
                            command=self.valida).pack(anchor="w", padx=18, pady=(4, 8))
            self.valida()
        elif p == 2:
            self.titulo("Escolha a pasta de destino")
            self.texto("O programa será instalado na pasta abaixo. Para escolher outra pasta, clique em Procurar.")
            linha = tk.Frame(self.corpo, bg="white")
            linha.pack(fill="x", padx=18, pady=10)
            ttk.Entry(linha, textvariable=self.pasta).pack(side="left", fill="x", expand=True)
            ttk.Button(linha, text="Procurar...", command=self.procura).pack(side="left", padx=(6, 0))
            self.texto("Espaço necessário: cerca de 60 MB. Se o programa já estiver instalado nesta pasta, "
                       "será atualizado e as suas definições e contas mantêm-se.")
        elif p == 3:
            self.titulo("Opções de instalação")
            self.texto("Escolha o que pretende:")
            for var, txt in ((self.op_desk, "Criar atalho no ambiente de trabalho"),
                             (self.op_menu, "Criar atalho no menu Iniciar"),
                             (self.op_fn, "Abrir e fechar o programa automaticamente com o Fortnite")):
                ttk.Checkbutton(self.corpo, text=txt, variable=var).pack(anchor="w", padx=26, pady=4)
            self.texto("Clique Instalar para começar.")
            self.b_next.config(text="Instalar")
        elif p == 4:
            self.titulo("A instalar...")
            self.estado = tk.Label(self.corpo, text="A preparar...", bg="white", font=("Segoe UI", 9), anchor="w",
                                   justify="left", wraplength=370)
            self.estado.pack(anchor="w", padx=18, pady=6)
            self.barra = ttk.Progressbar(self.corpo, length=360, mode="determinate", maximum=100)
            self.barra.pack(anchor="w", padx=18, pady=6)
            self.texto("Na primeira vez pode demorar alguns minutos (a instalar componentes).")
            self.b_back.config(state="disabled")
            self.b_next.config(state="disabled")
            self.b_cancel.config(state="disabled")
        else:
            self.titulo("Instalação concluída" if not self.erros else "Instalação concluída com avisos")
            self.texto("O %s foi instalado no seu computador." % NOME)
            if self.erros:
                self.texto("Avisos: " + "; ".join(self.erros))
            self.texto("Pode abri-lo pelo atalho \"%s\"." % NOME)
            ttk.Checkbutton(self.corpo, text="Abrir o programa agora", variable=self.op_abrir).pack(
                anchor="w", padx=26, pady=10)
            self.b_next.config(text="Concluir")
            self.b_back.config(state="disabled")
            self.b_cancel.config(state="disabled")

    def valida(self):
        self.b_next.config(state="normal" if self.aceito.get() else "disabled")

    def procura(self):
        d = filedialog.askdirectory(initialdir=self.pasta.get() or DEST_PADRAO, title="Escolha a pasta de destino")
        if d:
            self.pasta.set(os.path.normpath(d))

    # ---------- navegação ----------
    def avancar(self):
        if self.pag == 2:
            d = self.pasta.get().strip()
            if not d or not os.path.isabs(d):
                messagebox.showwarning("Pasta inválida", "Indique uma pasta completa, por exemplo C:\\Elementais.")
                return
        if self.pag == 3:
            self.pag = 4
            self.mostra()
            self.a_instalar = True
            threading.Thread(target=self.instala, daemon=True).start()
            self.after(120, self.consulta)
            return
        if self.pag == 5:
            if self.op_abrir.get():
                pasta = self.pasta.get()
                try:        # abre o programa directamente com pythonw: sem janela preta de consola
                    base = os.path.dirname(sys.executable)
                    exe = os.path.join(base, "pythonw.exe")
                    if not os.path.exists(exe):
                        exe = sys.executable
                    subprocess.Popen([exe, os.path.join(pasta, "iniciar.py"), "--sem-consola"],
                                     cwd=pasta, creationflags=SEM_JANELA | 0x00000008)
                except Exception:
                    try:
                        subprocess.Popen(["cmd", "/c", "start", "/min", "", os.path.join(pasta, "Elementais.bat")],
                                         cwd=pasta, creationflags=SEM_JANELA)
                    except Exception:
                        pass
            self.destroy()
            return
        self.pag += 1
        self.mostra()

    def voltar(self):
        if self.pag > 0:
            self.pag -= 1
            self.mostra()

    def cancelar(self):
        if self.a_instalar and not self.feito:
            return
        if self.pag == 5 or messagebox.askyesno("Sair do Programa de Instalação",
                                                 "A instalação ainda não terminou. Deseja realmente sair?"):
            self.destroy()

    # ---------- instalação (corre noutro thread) ----------
    def passo(self, pct, msg):
        self._st = (pct, msg)                      # o thread só guarda; quem desenha é a janela (consulta abaixo)

    def consulta(self):
        if self.pag == 4:
            st = getattr(self, "_st", None)
            if st:
                self.barra.config(value=st[0])
                self.estado.config(text=st[1])
            if self.feito:
                self.pag = 5
                self.mostra()
                return
            self.after(120, self.consulta)

    def instala(self):
        dest = self.pasta.get().strip()
        try:
            self.passo(2, "A copiar ficheiros...")
            os.makedirs(dest, exist_ok=True)
            copiar(AQUI, dest, lambda a, b: self.passo(2 + int(38 * a / max(1, b)), "A copiar ficheiros... (%d/%d)" % (a, b)))
            self.passo(42, "A instalar componentes (isto só demora na primeira vez)...")
            req = os.path.join(dest, "requirements.txt")
            if not pip("-r", req):
                self.erros.append("não consegui instalar todos os componentes (liga-te à internet e corre Instalar.bat outra vez)")
            self.passo(75, "A instalar a janela do programa...")
            pip("pywebview")
            pip("pyvirtualcam")        # câmara virtual (opcional; se falhar, o programa tenta outra vez quando a ligares)
            self.passo(85, "A criar atalhos...")
            if os.name == "nt":
                if self.op_desk.get() and not atalho("Desktop", dest):
                    self.erros.append("atalho do ambiente de trabalho")
                if self.op_menu.get() and not atalho("Programs", dest):
                    self.erros.append("atalho do menu Iniciar")
            if self.op_fn.get():
                self.passo(94, "A ativar a abertura com o Fortnite...")
                r = subprocess.run([sys.executable, "-c", "import arranque,sys;e=arranque.ativar();sys.exit(1 if e else 0)"],
                                   cwd=dest, capture_output=True, creationflags=SEM_JANELA)
                if r.returncode != 0:
                    self.erros.append("abrir com o Fortnite")
            self.passo(100, "Concluído.")
        except Exception as e:
            self.erros.append(str(e))
        self.a_instalar = False
        self.feito = True


if __name__ == "__main__":
    Assistente().mainloop()
