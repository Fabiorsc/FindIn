import tkinter as tk


class ProgressBarIndeterminada(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, height=16, background="#e5e5e5", highlightthickness=0, bd=0)
        self._after_id = None
        self._intervalo = 10
        self._largura_bloco = 80
        self._velocidade = 3
        self._posicao = -self._largura_bloco
        # self._bloco = self.create_rectangle(0, 0, 0, 0, fill="#1677d2", outline="")
        self._bloco = self.create_rectangle(0, 0, 0, 0, fill="#10ac1d", outline="")

    def start(self, intervalo=10):
        self.stop()
        self._intervalo = intervalo
        self._posicao = -self._largura_bloco
        self._animar()

    def stop(self):
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None
            # self._largura_bloco = self.winfo_width()
        # self._posicao = -self._largura_bloco
        
            self.coords(self._bloco, 0, 0, self._posicao + self.winfo_width(), self.winfo_height())
            
    def _animar(self):
        largura = self.winfo_width()
        altura = self.winfo_height()
        # Verifica a largura do progressbar.
        if largura > 1:
            self._posicao += self._velocidade
            if self._posicao > largura:
                # volta o bloco para o início.(fora da tela)
                self._posicao = -self._largura_bloco
            self.coords(self._bloco, self._posicao, 0, self._posicao + self._largura_bloco, altura)

        self._after_id = self.after(self._intervalo, self._animar)