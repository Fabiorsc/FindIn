
import tkinter as tk
from tkinter import ttk
from tk_progressbar import ProgressBarIndeterminada

import search_management
from treeview_widget import Treeview


def build_ui(form):
    # --- Painel Superior: Inputs ---
    frame_inputs = ttk.Frame(form)
    frame_inputs.pack(fill="x", pady=(0, 5))

    ttk.Label(frame_inputs, text="Local:").grid(row=0, column=0, sticky="w", pady=3)
    form.combo_pasta = ttk.Combobox(frame_inputs, values=form.historico.get("pastas", []), width=55)
    form.combo_pasta.grid(row=0, column=1, padx=5, pady=3, sticky="we")

    form.btn_procurar = ttk.Button(frame_inputs, text="Procurar...", command=form._selecionar_local)
    form.btn_procurar.grid(row=0, column=2, padx=2)

    ttk.Label(frame_inputs, text="Texto:").grid(row=1, column=0, sticky="w", pady=3)
    form.combo_termo = ttk.Combobox(frame_inputs, values=form.historico.get("termos", []), width=55)
    form.combo_termo.grid(row=1, column=1, padx=5, pady=3, sticky="we")

    form.btn_buscar = ttk.Button(frame_inputs, text="Buscar", command=form._iniciar_busca)
    form.btn_buscar.grid(row=1, column=2, padx=2)

    frame_inputs.columnconfigure(1, weight=1)

    # --- Painel do Meio: Status + Contadores + Cancelar ---
    frame_progresso = ttk.Frame(form)
    frame_progresso.pack(fill="x", pady=(2, 5))

    # form.progress_bar = ttk.Progressbar(frame_progresso, orient="horizontal", mode="indeterminate", maximum=100, value=100)
    # form.progress_bar = ProgressBarIndeterminada(frame_progresso)
    form.progress_bar = ProgressBarIndeterminada(frame_progresso, text_alignment="center", background_color="#e5e5e5", block_color="#10ac1d")
    form.progress_bar.pack(fill="x", pady=(0, 5))

    frame_status_linha = ttk.Frame(frame_progresso)
    frame_status_linha.pack(fill="x", side="top")

    # form.lbl_status = ttk.Label(frame_status_linha, text="Pronto | Passe o mouse sobre a linha para ver o caminho completo", foreground="#555555")
    form.lbl_status = ttk.Label(frame_status_linha, text="", foreground="#555555")
    form.lbl_status.pack(side="left", anchor="w")

    frame_contadores = ttk.Frame(frame_progresso)
    frame_contadores.pack(fill="x", side="top")

    # form.lbl_processados = ttk.Label(frame_contadores, text="Processados: 0", foreground="#000000")
    # form.lbl_processados.pack(side="left", anchor="w", padx=(0, 15))

    # form.lbl_lidos = ttk.Label(frame_contadores, text="Lidos: 0", foreground="#000000")
    # form.lbl_lidos.pack(side="left", anchor="w")

    form.lbl_cancelar = ttk.Label(frame_status_linha, text="Cancelar", foreground="#cc0000", cursor="hand2", font=("TkDefaultFont", 9, "underline"))
    form.lbl_cancelar.bind("<Button-1>", form._solicitar_cancelamento)
    form.lbl_cancelar.pack_forget()

    # --- Rodapé: Informações do sistema ---
    frame_rodape = ttk.Frame(form, padding=(6, 2))
    frame_rodape.pack(side="bottom", fill="x", pady=(5, 0))
    frame_rodape.columnconfigure(0, weight=1)
    frame_rodape.columnconfigure(1, weight=1)
    frame_rodape.columnconfigure(2, weight=1)

    form.lbl_processados_rodape = ttk.Label(frame_rodape, text="Processados: 0", foreground="#777777")
    form.lbl_processados_rodape.grid(row=0, column=0, sticky="w")

    form.lbl_tempo = ttk.Label(frame_rodape, text="Tempo: 00:00:00", foreground="#777777")
    form.lbl_tempo.grid(row=0, column=1)

    form.lbl_search_core = ttk.Label(frame_rodape, text=f"search core: {search_management.NUM_MAX_TAREFAS}", foreground="#777777")
    form.lbl_search_core.grid(row=0, column=2, sticky="e")

    # --- Painel Inferior: Tabela de Resultados ---
    frame_tabela = ttk.Frame(form)
    frame_tabela.pack(fill="both", expand=True)

    colunas = ("arquivo", "linha", "conteudo", "caminho_full")
    form.tabela = Treeview(frame_tabela, columns=colunas, show="headings", selectmode="browse")

    form.tabela.heading("arquivo", text="Arquivo")
    form.tabela.heading("linha", text="Linha")
    form.tabela.heading("conteudo", text="Trecho Encontrado")
    form.tabela.heading("caminho_full", text="")

    form.tabela.column("arquivo", width=180, minwidth=120, anchor="w")
    form.tabela.column("linha", width=70, minwidth=50, anchor="center")
    form.tabela.column("conteudo", width=550, minwidth=200, anchor="w")
    form.tabela.column("caminho_full", width=0, stretch=False)

    scrollbar_y = ttk.Scrollbar(frame_tabela, orient="vertical", command=form.tabela.yview)
    scrollbar_x = ttk.Scrollbar(frame_tabela, orient="horizontal", command=form.tabela.xview)
    form.tabela.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)

    form.tabela.grid(row=0, column=0, sticky="nsew")
    scrollbar_y.grid(row=0, column=1, sticky="ns")
    scrollbar_x.grid(row=1, column=0, sticky="ew")

    frame_tabela.rowconfigure(0, weight=1)
    frame_tabela.columnconfigure(0, weight=1)

    form.tabela.bind("<Double-1>", form._abrir_arquivo_selecionado)
