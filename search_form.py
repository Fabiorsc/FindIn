
import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import time

import history_manager
import search_form_ui
from search_management import gerenciar_busca

class SearchForm(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=10)
        self.parent = parent
        self.historico = history_manager.carregar_historico()
        self.cancel_event = threading.Event()
        self.inicio_busca = None
        self.timer_id = None

        self.pack(fill="both", expand=True)
        search_form_ui.build_ui(self)

        self.progresso_lidos = 0
        self.progresso_processados = 0
        self.erros_busca = []

        self._progresso_lock = threading.Lock()
        self._progresso_pendente = {}
        self._atualizacao_after_id = self.after(20, self._monitorar_atualizacoes)

    def _selecionar_local(self):
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Procurar em arquivo", command=self._selecionar_arquivo)
        menu.add_command(label="Procurar em pasta", command=self._selecionar_pasta)
        x = self.btn_procurar.winfo_rootx()
        y = self.btn_procurar.winfo_rooty() + self.btn_procurar.winfo_height()
        menu.post(x, y)

    def _selecionar_arquivo(self):
        caminho = filedialog.askopenfilename(
            title="Selecione um arquivo",
            filetypes=[
                ("Todos os documentos suportados", "*.txt *.docx *.xlsx *.pdf *.log *.py *.json *.csv"),
                ("Documentos PDF", "*.pdf"),
                ("Documentos Word", "*.docx"),
                ("Planilhas Excel", "*.xlsx"),
                ("Arquivos de Texto", "*.txt *.log *.py *.json *.csv"),
                ("Todos os arquivos", "*.*")
            ]
        )
        if caminho:
            self.combo_pasta.set(caminho)

    def _selecionar_pasta(self):
        caminho = filedialog.askdirectory(title="Selecione uma pasta")
        if caminho:
            self.combo_pasta.set(caminho)

    def _definir_estado_interface(self, bloqueado: bool):
        estado = "disabled" if bloqueado else "normal"
        self.btn_buscar.config(state=estado)
        self.btn_procurar.config(state=estado)
        self.combo_pasta.config(state=estado)
        self.combo_termo.config(state=estado)

    def _formatar_tempo(self, segundos):
        segundos = int(segundos)
        horas, resto = divmod(segundos, 3600)
        minutos, segundos = divmod(resto, 60)
        return f"{horas:02d}:{minutos:02d}:{segundos:02d}"

    def _atualizar_cronometro(self):
        if self.inicio_busca is None:
            return

        tempo_decorrido = time.perf_counter() - self.inicio_busca
        self.lbl_processados_rodape.config(text=f"Processados: {self.progresso_processados}")
        self.lbl_tempo.config(text=f"Tempo: {self._formatar_tempo(tempo_decorrido)}")
        self.timer_id = self.after(1000, self._atualizar_cronometro)

    def _finalizar_cronometro(self):
        if self.timer_id is not None:
            self.after_cancel(self.timer_id)
            self.timer_id = None

        if self.inicio_busca is not None:
            tempo_decorrido = time.perf_counter() - self.inicio_busca
            self.lbl_processados_rodape.config(text=f"Processados: {self.progresso_processados}")
            self.lbl_tempo.config(text=f"Tempo: {self._formatar_tempo(tempo_decorrido)}")
            self.inicio_busca = None

    def _solicitar_cancelamento(self, event=None):
        self.cancel_event.set()