"""Janela com a textura e o relevo repetidos em mosaico, para ver se ela emenda com ela mesma.
Acompanha a pintura: o editor chama atualizar() a cada mudança."""

import tkinter as tk

from PIL import Image, ImageTk

from nucleo.minecraft import TAMANHO
from ui.constantes import ESCALA, RELEVO_MAX
from ui.ferramentas import montar_mosaico

LADO_DA_TELA = TAMANHO * ESCALA  # o mosaico ocupa o mesmo espaço da tela de pintura
REPETICOES = (2, 3, 4)


class JanelaMosaico:
    def __init__(self, pai, obter):
        """obter() devolve (imagem, relevo, esconder_a_textura) da textura em edição."""
        self.obter = obter
        self.janela = tk.Toplevel(pai)
        self.janela.title("Mosaico")
        self.repeticoes = tk.IntVar(value=3)
        self.so_relevo = tk.BooleanVar(value=False)
        controles = tk.Frame(self.janela)
        controles.pack(fill="x", padx=8, pady=(8, 0))
        tk.Label(controles, text="Repetições:").pack(side="left")
        tk.OptionMenu(
            controles, self.repeticoes, *REPETICOES, command=lambda _: self.atualizar()
        ).pack(side="left", padx=2)
        tk.Checkbutton(
            controles, text="Só o relevo", variable=self.so_relevo, command=self.atualizar
        ).pack(side="left", padx=8)
        tk.Label(
            self.janela,
            text="Se a borda de um lado não combina com a do outro, use \"Deslocar\" na janela principal\n"
            "para trazer a emenda para o meio e corrigir.",
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=8, pady=4)
        self.tela = tk.Label(self.janela)
        self.tela.pack(padx=8, pady=(0, 8))
        self.atualizar()

    def existe(self):
        return bool(self.janela.winfo_exists())

    def trazer_para_frente(self):
        self.janela.deiconify()
        self.janela.lift()

    def atualizar(self):
        if not self.existe():
            return
        imagem, relevo, esconder = self.obter()
        n = self.repeticoes.get()
        mosaico = montar_mosaico(imagem, relevo, n, self.so_relevo.get() or esconder, RELEVO_MAX)
        lado = LADO_DA_TELA // (TAMANHO * n) * TAMANHO * n  # múltiplo exato do mosaico
        self.foto = ImageTk.PhotoImage(mosaico.resize((lado, lado), Image.NEAREST))
        self.tela.config(image=self.foto)
