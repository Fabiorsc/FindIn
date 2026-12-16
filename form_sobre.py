
import ctypes
import os
import sys
import tkinter as tk
import webbrowser
from ctypes import wintypes
from tkinter import ttk


def _obter_versao_executavel():
    if not getattr(sys, "frozen", False):
        return "Modo Debug"

    class VS_FIXEDFILEINFO(ctypes.Structure):
        _fields_ = [
            ("dwSignature", wintypes.DWORD),
            ("dwStrucVersion", wintypes.DWORD),
            ("dwFileVersionMS", wintypes.DWORD),
            ("dwFileVersionLS", wintypes.DWORD),
            ("dwProductVersionMS", wintypes.DWORD),
            ("dwProductVersionLS", wintypes.DWORD),
            ("dwFileFlagsMask", wintypes.DWORD),
            ("dwFileFlags", wintypes.DWORD),
            ("dwFileOS", wintypes.DWORD),
            ("dwFileType", wintypes.DWORD),
            ("dwFileSubtype", wintypes.DWORD),
            ("dwFileDateMS", wintypes.DWORD),
            ("dwFileDateLS", wintypes.DWORD),
        ]

    try:
        caminho_exe = sys.executable
        dll = ctypes.WinDLL("version", use_last_error=True)

        tamanho = dll.GetFileVersionInfoSizeW(caminho_exe, None)
        if not tamanho:
            return "Versão não disponível"

        buffer = ctypes.create_string_buffer(tamanho)

        if not dll.GetFileVersionInfoW(caminho_exe, 0, tamanho, buffer):
            return "Versão não disponível"

        ponteiro = ctypes.c_void_p()
        comprimento = wintypes.UINT()

        if not dll.VerQueryValueW(buffer, "\\", ctypes.byref(ponteiro), ctypes.byref(comprimento)):
            return "Versão não disponível"

        info = ctypes.cast(ponteiro, ctypes.POINTER(VS_FIXEDFILEINFO)).contents

        versao_ms = info.dwProductVersionMS
        versao_ls = info.dwProductVersionLS

        if not versao_ms and not versao_ls:
            versao_ms = info.dwFileVersionMS
            versao_ls = info.dwFileVersionLS

        return f"{versao_ms >> 16}.{versao_ms & 0xFFFF}.{versao_ls >> 16}.{versao_ls & 0xFFFF}"

    except Exception:
        return "Versão não disponível"


def abrir_sobre(parent, nome_app, titulo_app, caminho_icone=None):
    janela = tk.Toplevel(parent)
    janela.title("Sobre")
    if caminho_icone: janela.iconbitmap(caminho_icone)
    janela.resizable(False, False)
    janela.transient(parent)

    largura = 440
    altura = 300
    x = parent.winfo_rootx() + (parent.winfo_width() - largura) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - altura) // 2
    janela.geometry(f"{largura}x{altura}+{x}+{y}")

    estilo_link = ttk.Style(janela)
    estilo_link.configure("Sobre.Link.TLabel", foreground="#0066cc", font=("Segoe UI", 9, "underline"))

    janela.grid_columnconfigure(0, weight=1)
    janela.grid_rowconfigure(0, weight=0)
    janela.grid_rowconfigure(1, weight=0)
    janela.grid_rowconfigure(2, weight=1)
    janela.grid_rowconfigure(3, weight=0)
    janela.grid_rowconfigure(4, weight=0)

    # CABEÇALHO
    frame_cabecalho = ttk.Frame(janela, padding=(20, 10, 20, 8))
    frame_cabecalho.grid(row=0, column=0, sticky="ew")

    ttk.Label(frame_cabecalho, text=nome_app, font=("Segoe UI", 16, "bold")).pack()
    ttk.Label(frame_cabecalho, text=titulo_app, font=("Segoe UI", 9)).pack(pady=(3, 0))

    ttk.Separator(janela).grid(row=1, column=0, sticky="ew")

    # CORPO
    frame_corpo = ttk.Frame(janela, padding=(24, 12, 24, 12))
    frame_corpo.grid(row=2, column=0, sticky="nsew")

    ttk.Label(frame_corpo, text="Licença: MIT License").pack(anchor=tk.W, pady=(0, 7))
    ttk.Label(frame_corpo, text=f"Versão: {_obter_versao_executavel()}").pack(anchor=tk.W, pady=(0, 12))
    ttk.Label(frame_corpo, text="Contato / Sugestões / Propostas:").pack(anchor=tk.W)

    lbl_email = ttk.Label(frame_corpo, text="devbrax.software@gmail.com", style="Sobre.Link.TLabel", cursor="hand2")
    lbl_email.pack(anchor=tk.W, pady=(3, 0))
    lbl_email.bind("<Button-1>", lambda e: webbrowser.open("mailto:devbrax.software@gmail.com"))

    ttk.Separator(janela).grid(row=3, column=0, sticky="ew")

    # RODAPÉ
    frame_rodape = ttk.Frame(janela, padding=(20, 8, 20, 8))
    frame_rodape.grid(row=4, column=0, sticky="ew")
    frame_rodape.columnconfigure(0, weight=1)
    frame_rodape.columnconfigure(1, weight=1)

    ttk.Label(frame_rodape, text="Devbrax Software ©", font=("Segoe UI", 8)).grid(row=0, column=0, sticky=tk.W)

    lbl_site = ttk.Label(frame_rodape, text="devbrax-software.github.io", style="Sobre.Link.TLabel", cursor="hand2")
    lbl_site.grid(row=0, column=1, sticky=tk.E)
    lbl_site.bind("<Button-1>", lambda e: webbrowser.open("https://devbrax-software.github.io/"))

    # ttk.Label(frame_rodape, text="© Devbrax Software", font=("Segoe UI", 8)).grid(row=1, column=0, columnspan=2, pady=(5, 0))

    janela.grab_set()
    janela.focus_force()



    # janela = tk.Toplevel(parent)
    # janela.title("Sobre")
    # if caminho_icone: janela.iconbitmap(caminho_icone)
    # janela.resizable(False, False)
    # janela.transient(parent)

    # largura = 440
    # altura = 300
    # x = parent.winfo_rootx() + (parent.winfo_width() - largura) // 2
    # y = parent.winfo_rooty() + (parent.winfo_height() - altura) // 2
    # janela.geometry(f"{largura}x{altura}+{x}+{y}")

    # estilo_link = ttk.Style(janela)
    # estilo_link.configure("Sobre.Link.TLabel", foreground="#0066cc", font=("Segoe UI", 9, "underline"))

    # # CABEÇALHO
    # frame_cabecalho = ttk.Frame(janela, padding=(20, 18, 20, 14))
    # frame_cabecalho.pack(fill=tk.X)

    # ttk.Label(frame_cabecalho, text=nome_app, font=("Segoe UI", 16, "bold")).pack()
    # ttk.Label(frame_cabecalho, text=titulo_app, font=("Segoe UI", 9)).pack(pady=(3, 0))

    # ttk.Separator(janela).pack(fill=tk.X)

    # # CORPO
    # # frame_corpo = ttk.Frame(janela, padding=(24, 16, 24, 16))
    # frame_corpo = ttk.Frame(janela, padding=(24, 20, 24, 20))
    # frame_corpo.pack(fill=tk.X)

    # ttk.Label(frame_corpo, text="Licença: MIT License").pack(anchor=tk.W, pady=(0, 7))
    # ttk.Label(frame_corpo, text=f"Versão: {_obter_versao_executavel()}").pack(anchor=tk.W, pady=(0, 12))

    # ttk.Label(frame_corpo, text="Contato / Sugestões / Propostas:").pack(anchor=tk.W)

    # lbl_email = ttk.Label(frame_corpo, text="devbrax.software@gmail.com", style="Sobre.Link.TLabel", cursor="hand2")
    # lbl_email.pack(anchor=tk.W, pady=(3, 0))
    # lbl_email.bind("<Button-1>", lambda e: webbrowser.open("mailto:devbrax.software@gmail.com"))

    # ttk.Separator(janela).pack(fill=tk.X)

    # # RODAPÉ
    # frame_rodape = ttk.Frame(janela, padding=(20, 3, 20, 3))
    # frame_rodape.pack(fill=tk.X)
    # frame_rodape.columnconfigure(0, weight=1)
    # frame_rodape.columnconfigure(1, weight=1)

    # ttk.Label(frame_rodape, text="Devbrax Software", font=("Segoe UI", 8)).grid(row=0, column=0, sticky=tk.W)

    # lbl_site = ttk.Label(frame_rodape, text="devbrax-software.github.io", style="Sobre.Link.TLabel", cursor="hand2")
    # lbl_site.grid(row=0, column=1, sticky=tk.E)
    # lbl_site.bind("<Button-1>", lambda e: webbrowser.open("https://devbrax-software.github.io/"))

    # ttk.Label(frame_rodape, text="© Devbrax Software", font=("Segoe UI", 8)).grid(row=1, column=0, columnspan=2, pady=(2, 0))

    # janela.grab_set()
    # janela.focus_force()
