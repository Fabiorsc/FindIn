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
        self.tabela.tag_configure("erro", foreground="#cc0000")
        self.tabela.tag_configure("aviso_binario", foreground="#d99a00")
        self.tabela.tag_configure("aviso_validacao", foreground="#d99a00")

        self.progresso_lidos = 0
        self.progresso_processados = 0
        self.erros_busca = []

        self._progresso_lock = threading.Lock()
        self._progresso_pendente = {}
        self._atualizacao_after_id = self.after(20, self._monitorar_atualizacoes)
        self._resultados_pendentes = []
        # self.num_ocorrencias = 0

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
        # self.lbl_processados_rodape.config(text=f"Processados: {self.progresso_processados}")
        self.lbl_tempo.config(text=f"Tempo: {self._formatar_tempo(tempo_decorrido)}")
        self.timer_id = self.after(1000, self._atualizar_cronometro)

    def _finalizar_cronometro(self):
        if self.timer_id is not None:
            self.after_cancel(self.timer_id)
            self.timer_id = None

        if self.inicio_busca is not None:
            tempo_decorrido = time.perf_counter() - self.inicio_busca
#            self.lbl_processados_rodape.config(text=f"Processados: {self.progresso_processados}")
            self.lbl_tempo.config(text=f"Tempo: {self._formatar_tempo(tempo_decorrido)}")
            self.inicio_busca = None

    def _solicitar_cancelamento(self, event=None):
        self.cancel_event.set()
        self.lbl_cancelar.pack_forget()
        self.lbl_status.config(text="Cancelando...", foreground="#cc0000")

    def _iniciar_busca(self):
        local = self.combo_pasta.get().strip()
        termo = self.combo_termo.get().strip()

        if not local or not termo:
            messagebox.showwarning("Aviso", "Preencha o local e o texto de busca.")
            return

        history_manager.salvar_busca(local, termo)

        for row in self.tabela.get_children():
            self.tabela.delete(row)

        self._definir_estado_interface(bloqueado=True)
        cancel_event = threading.Event()
        self.cancel_event = cancel_event

        with self._progresso_lock:
            self._progresso_pendente.clear()
            self._resultados_pendentes = []

        self.progresso_lidos = 0
        self.progresso_processados = 0

        self.progress_bar.set_text("Buscando...")
        self.progress_bar.start(10)

        self.lbl_status.config(text="Buscando...", foreground="#000000")
        self.lbl_cancelar.pack(side="right", anchor="e")

        self.inicio_busca = time.perf_counter()
        # self.lbl_processados_rodape.config(text="Processados: 0")
        self.lbl_tempo.config(text="Tempo: 00:00:00")
        self._atualizar_cronometro()

        threading.Thread(target=self._executar_busca, args=(local, termo, cancel_event), daemon=True).start()

    # def _atualizar_progresso_gui(self, tipo, valor, cancel_event):
    def _atualizar_progresso_gui(self, tipo, valor, cancel_event):
        if cancel_event.is_set():
            return

        if tipo == "lidos":
            self.progresso_lidos = valor
        elif tipo == "processados":
            self.progresso_processados = valor
        self.progress_bar.set_text(f"Processados: {self.progresso_processados} | Lidos: {self.progresso_lidos}")


    def _executar_busca(self, local, termo, cancel_event):
        def callback(tipo, valor):
            with self._progresso_lock:
                if tipo == "resultados":
                    self._resultados_pendentes.extend(valor)
                else:
                    self._progresso_pendente[tipo] = valor

        erro_gerenciamento = None
        try:
            resultados, erros, foi_cancelado = gerenciar_busca(local, termo, callback_progresso=callback, cancel_event=cancel_event)
        except Exception as erro:
            resultados = []
            erros = [{"arquivo": local, "erro": f"{type(erro).__name__}: {erro}"}]
            foi_cancelado = cancel_event.is_set()
            erro_gerenciamento = f"{type(erro).__name__}: {erro}"

        with self._progresso_lock:
            self._progresso_pendente["finalizacao"] = (resultados, erros, foi_cancelado, cancel_event, erro_gerenciamento)


    def _inserir_resultado(self, item):
        nome_arquivo = os.path.basename(item["arquivo"])
        caminho_completo = item["arquivo"]
        pasta = os.path.dirname(caminho_completo)
        tag = "erro" if item.get("erro") else "aviso_validacao" if item.get("aviso_validacao") else "aviso_binario" if item.get("aviso_binario") else ()
        self.tabela.insert("", "end", values=(f"📄 {nome_arquivo}", pasta, item["linha"], item["conteudo"], caminho_completo), tags=(tag,) if tag else ())

    def _exibir_resultados(self, resultados, foi_cancelado, cancel_event):
        self.progress_bar.stop()
        # self.progress_bar.configure(mode="determinate", value=0)
        self._finalizar_cronometro()

        if foi_cancelado or cancel_event.is_set():
            messagebox.showinfo("FindIn", "Busca cancelada pelo usuário!")

            self.lbl_cancelar.pack_forget()
            self._definir_estado_interface(bloqueado=False)

            total_ocorrencias = sum(1 for item in resultados if not item.get("erro") and not item.get("aviso_validacao"))
            if total_ocorrencias > 0:
                self.lbl_status.config(text=f"{total_ocorrencias} ocorrência(s) encontrada(s) até a interrupção. Double-click para abrir.", foreground="#000000")
            else:
                self.lbl_status.config(text="0 ocorrência(s) encontrada(s).", foreground="#000000")
            return

        self.lbl_cancelar.pack_forget()
        self._definir_estado_interface(bloqueado=False)

        total_ocorrencias = sum(1 for item in resultados if not item.get("erro") and not item.get("aviso_validacao"))

        if total_ocorrencias == 0:
            self.lbl_status.config(text="Nenhuma ocorrência encontrada. Busca concluída! ", foreground="#cc0000")
        else:
            self.lbl_status.config(text=f"{total_ocorrencias} ocorrência(s) encontrada(s). Busca concluída!  Double-click para abrir.", foreground="#000000")
            # self.lbl_status.config(text=f"{total_ocorrencias} ocorrência(s) encontrada(s). Busca concluída!  Double-click para abrir.", foreground="#008800")


    def _abrir_arquivo_selecionado(self, event=None):
        item_selecionado = self.tabela.selection()
        if not item_selecionado:
            return

        valores = self.tabela.item(item_selecionado[0], "values")
        if len(valores) >= 5:
            caminho_arquivo = valores[4]

            if os.path.exists(caminho_arquivo):
                try:
                    if sys.platform == "win32":
                        os.startfile(caminho_arquivo)
                    elif sys.platform == "darwin":
                        subprocess.call(["open", caminho_arquivo])
                    else:
                        subprocess.call(["xdg-open", caminho_arquivo])
                except Exception as e:
                    messagebox.showerror("Erro", f"Não foi possível abrir o arquivo:\n{e}")

    def _exibir_menu_contexto(self, event):
        item = self.tabela.identify_row(event.y)
        if not item:
            return

        self.tabela.selection_set(item)
        self.tabela.focus(item)

        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Abrir", command=self._abrir_arquivo_selecionado)
        menu.add_command(label="Localizar", command=self._localizar_arquivo_selecionado)
        menu.tk_popup(event.x_root, event.y_root)
        menu.grab_release()

    def _localizar_arquivo_selecionado(self):
        item_selecionado = self.tabela.selection()
        if not item_selecionado:
            return

        valores = self.tabela.item(item_selecionado[0], "values")
        if len(valores) >= 4:
            caminho_arquivo = os.path.normpath(valores[3])

            if os.path.isfile(caminho_arquivo):
                try:
                    if sys.platform == "win32":
                        subprocess.Popen(f'explorer.exe /select,"{caminho_arquivo}"')
                    else:
                        messagebox.showerror("Erro", "A opção Localizar está disponível somente no Windows.")
                except Exception as e:
                    messagebox.showerror("Erro", f"Não foi possível localizar o arquivo no Explorer:\n{e}")
            else:
                messagebox.showerror("Erro", "O arquivo não foi encontrado.")

    def _monitorar_atualizacoes(self):
        self._atualizacao_after_id = self.after(20, self._monitorar_atualizacoes)

        with self._progresso_lock:
            atualizacoes = self._progresso_pendente.copy()
            self._progresso_pendente.clear()
            resultados_pendentes = self._resultados_pendentes
            self._resultados_pendentes = []

        finalizacao = atualizacoes.pop("finalizacao", None)


        if finalizacao is not None:
            resultados, erros, foi_cancelado, cancel_event, erro_gerenciamento = finalizacao
            print(f"ocorrencias: {len(resultados)}")


        for tipo, valor in atualizacoes.items():
            if tipo == "ocorrencias":
                self.lbl_status.config(text=f"{valor} ocorrência(s) encontrada(s).", foreground="#000000")
            else:
                self._atualizar_progresso_gui(tipo, valor, self.cancel_event)

        for item in resultados_pendentes:
            self._inserir_resultado(item)

        if finalizacao is not None:
            resultados, erros, foi_cancelado, cancel_event, erro_gerenciamento = finalizacao
            self.erros_busca = erros
            self._exibir_resultados(resultados, foi_cancelado, cancel_event)
            if erro_gerenciamento:
                self.lbl_status.config(text=f"Falha ao executar a busca: {erro_gerenciamento}", foreground="#cc0000")
