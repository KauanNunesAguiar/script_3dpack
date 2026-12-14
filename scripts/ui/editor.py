"""Interface: a classe Editor cuida da janela, dos cliques e do JSON."""

import json
import os
import random
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

from PIL import Image, ImageTk

from formas.registro import FORMAS
from nucleo.grade import nova_grade, tem_relevo
from nucleo.imagens import irma_da_textura, ler_mcmeta, n_quadros, quadro, tamanho_valido
from nucleo.minecraft import FACES, LADOS, NOMES_FACE, TAMANHO
from nucleo.modelo import gerar_modelo
from nucleo.texturas import nomes_dos_slots, texturas_usadas
from nucleo.volume import patches_do_volume
from pack.blocos import (
    copiar_extra,
    copiar_textura,
    copiar_variacao,
)
from pack.caminhos import RAIZ, nome_de_recurso, pasta_projetos
from pack.escritor import apagar_antigos, escrever_bloco
from pack.geracao import gerar_templates
from pack.nomes import NomesDoBloco, molde_sugerido, nome_do_bloco_do_png, prefixo_automatico
from projeto.arquivo import antigos_do_lote, listar_projetos, regerar_projetos
from projeto.arquivo import de_json, para_json
from projeto.dados import Projeto
from ui.constantes import DESFAZER_MAX, ESCALA, PADRAO, PASSO_RELEVO, RELEVO_MAX
from ui.ferramentas import (
    alvos_do_balde,
    biselar,
    camada_do_relevo,
    deslocar,
    deslocar_imagem,
    espelhar,
    espelhar_imagem,
    girar,
    girar_imagem,
    inverter,
    mapa_para_relevo,
    pixels_do_pincel,
    preencher,
    preencher_retangulo,
    relevo_para_mapa,
    ruido,
)
from ui.janelas import escolher_faces, janela_blocos, janela_regerar
from ui.mosaico import JanelaMosaico
from ui.visualizador import JanelaVisualizacao

ROTULO_BASE = "Base (relevo do molde)"


class VistaDaVariacao:
    """Faz uma variação com relevo próprio parecer uma textura do editor: textura["relevo"],
    ["imagem"] e ["nome"] leem e gravam direto na variação. Assim a pintura, o espelhar e o girar
    funcionam sem saber se estão mexendo na base ou numa variação."""

    def __init__(self, variacao, chave):
        self.variacao = variacao
        self.chave = chave

    def __getitem__(self, campo):
        if campo == "relevo":
            return self.variacao["relevo"][self.chave]
        return self.variacao["texturas"][self.chave][campo]

    def __setitem__(self, campo, valor):
        if campo == "relevo":
            self.variacao["relevo"][self.chave] = valor
        else:
            self.variacao["texturas"][self.chave][campo] = valor


class Editor:
    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title("Gerador de model JSON - Minecraft")

        # cada textura guarda a imagem e o relevo; faces com a mesma textura compartilham o relevo
        self.texturas = {
            PADRAO: {
                "nome": "padrao",
                "imagem": Image.new("RGBA", (TAMANHO, TAMANHO), (120, 120, 120, 255)),
                "relevo": nova_grade(),
            }
        }
        self.faces = {f: PADRAO for f in FACES}  # face -> chave da textura
        self.historico = []  # ações anteriores, para desfazer
        self._pendente = None  # estado guardado no início de um traço de pincel/balde
        self._inicio = None  # início do retângulo, enquanto o botão está pressionado
        self._valor_traco = 0.0  # valor usado no traço atual (esquerdo ou direito)
        self._janela_3d = None
        self.face_atual = tk.StringVar(value="north")
        self.ferramenta = tk.StringVar(value="pincel")
        self.nivel = tk.DoubleVar(value=0.5)
        self.quadro = tk.IntVar(value=1)  # quadro mostrado de uma textura animada (começa em 1)
        self.tamanho_pincel = tk.IntVar(value=1)  # lado do pincel, em pixels
        # ao trocar a textura de uma face, a nova começa com o relevo da que estava lá
        self.manter_relevo = tk.BooleanVar(value=True)
        self._janela_mosaico = None
        self.nome = tk.StringVar(value="bloco")
        self.prefixo = tk.StringVar(value="")  # vazio = automático (oak_planks -> oak)
        self.molde = tk.StringVar(value="")  # vazio = igual ao nome
        # blocos que reaproveitam os templates deste, trocando só a textura:
        # [{"nome", "prefixo", "texturas": {chave da textura: {"nome", "imagem"}}}]
        self.extras = []
        # variações 2, 3... do bloco principal (a 1 é a textura que se pinta) e o peso da 1
        self.variacoes_principal = []
        self.peso_principal = 1
        # o que se pinta: None = a base (v1 do molde); ("p", i) = a variação i+2 do bloco principal,
        # quando ela tem model próprio (v2, v3...). Esse model é do molde: os extras o usam também
        self.alvo_edicao = None
        self.alvo_rotulo = tk.StringVar(value=ROTULO_BASE)
        self._rotulos_alvo = None  # para só remontar o menu quando a lista muda
        self.raiz_pack = RAIZ  # onde ficam assets/ e scripts/ (uma pasta acima de scripts/)
        self.esconder = tk.BooleanVar(value=False)
        # quais formas gerar (formas/registro.py); a mesma textura e relevo valem para todas
        self.formas_marcadas = {
            id_forma: tk.BooleanVar(value=id_forma == "cubo") for id_forma in FORMAS
        }
        self.parte_previa = tk.StringVar(value="cubo")  # nome da parte mostrada no 3D

        self._montar_barra()
        self._montar_nomes()
        self._montar_seletor()
        self._montar_forma()
        self._montar_tela()
        self._montar_ferramentas()
        self._montar_acoes()
        self._montar_valores()
        self._montar_atalhos()

        tk.Scale(
            raiz,
            from_=-RELEVO_MAX,
            to=RELEVO_MAX,
            resolution=PASSO_RELEVO,
            orient="horizontal",
            variable=self.nivel,
            label="Relevo em px: positivo sai da peça (vermelho), negativo entra (azul)",
        ).pack(fill="x", padx=8)
        self.info = tk.Label(
            raiz, text="Abra uma textura 16x16 ou comece a pintar", anchor="w"
        )
        self.info.pack(fill="x", padx=8, pady=(4, 8))

        self._atualizar()

    # ----- montagem da interface -----

    def _montar_barra(self):
        barra = tk.Frame(self.raiz)
        barra.pack(fill="x", padx=8, pady=(8, 4))
        tk.Button(barra, text="Textura desta face...", command=self.abrir).pack(
            side="left"
        )
        tk.Button(
            barra, text="Copiar textura para faces...", command=self.copiar_para_faces
        ).pack(side="left", padx=4)
        tk.Button(barra, text="Importar projeto...", command=self.importar_json).pack(
            side="left"
        )
        tk.Button(barra, text="Gerar no pack", command=self.gerar).pack(
            side="left", padx=4
        )
        tk.Button(barra, text="Blocos e variações...", command=self.gerenciar_blocos).pack(
            side="left", padx=(4, 0)
        )
        tk.Button(barra, text="Regerar projetos...", command=self.regerar_todos).pack(
            side="left", padx=(4, 0)
        )
        rapida = tk.Frame(self.raiz)
        rapida.pack(fill="x", padx=8, pady=(0, 4))
        tk.Label(rapida, text="Texturas de uma vez:").pack(side="left")
        tk.Button(rapida, text="Lado + ponta (pilar)...", command=self.abrir_lado_ponta).pack(
            side="left", padx=4
        )
        tk.Button(rapida, text="Topo, lado e baixo...", command=self.abrir_topo_lado_baixo).pack(
            side="left"
        )
        tk.Checkbutton(
            rapida, text="Manter o relevo ao trocar a textura", variable=self.manter_relevo
        ).pack(side="left", padx=10)

    def _montar_nomes(self):
        linha = tk.Frame(self.raiz)
        linha.pack(fill="x", padx=8, pady=(0, 2))
        tk.Label(linha, text="Nome:").pack(side="left")
        tk.Entry(linha, textvariable=self.nome, width=16).pack(side="left")
        tk.Label(linha, text="Prefixo (slab, escada):").pack(side="left", padx=(10, 2))
        tk.Entry(linha, textvariable=self.prefixo, width=10).pack(side="left")
        tk.Label(linha, text="Molde:").pack(side="left", padx=(10, 2))
        tk.Entry(linha, textvariable=self.molde, width=10).pack(side="left")
        self.btn_molde = tk.Button(linha, command=self._usar_molde_sugerido)  # só aparece com sugestão
        self.lbl_nomes = tk.Label(self.raiz, anchor="w")
        self.lbl_nomes.pack(fill="x", padx=8)
        for var in (self.nome, self.prefixo, self.molde):
            var.trace_add("write", lambda *_: self._atualizar_dica_dos_nomes())

    def _nomes_do_bloco(self):
        """Os nomes que seriam usados agora (já limpos; vazio = automático)."""
        nome = nome_de_recurso(self.nome.get())
        prefixo = nome_de_recurso(self.prefixo.get(), padrao="") if self.prefixo.get().strip() else ""
        molde = nome_de_recurso(self.molde.get(), padrao="") if self.molde.get().strip() else ""
        return NomesDoBloco(nome, prefixo or prefixo_automatico(nome), molde or nome)

    def _usar_molde_sugerido(self):
        self.molde.set(molde_sugerido(self._nomes_do_bloco().nome))

    def _atualizar_dica_dos_nomes(self):
        nomes = self._nomes_do_bloco()
        sugerido = molde_sugerido(nomes.nome)
        if sugerido and sugerido != nomes.molde:  # oak_planks com molde oak_planks: sugere planks
            self.btn_molde.config(text=f"Usar molde '{sugerido}'")
            self.btn_molde.pack(side="left", padx=6)
        else:
            self.btn_molde.pack_forget()
        ids = ", ".join(nomes.id_do_bloco(f) for f in self._formas_marcadas()) or "(nenhuma forma)"
        extras = f"  + {len(self.extras)} bloco(s) extra(s)" if self.extras else ""
        n_var = len(self.variacoes_principal) + sum(len(e.get("variacoes", [])) for e in self.extras)
        variacoes = f"  | {n_var} variação(ões)" if n_var else ""
        n_proprio = sum(1 for v in self.variacoes_principal if v.get("relevo"))
        proprio = f" ({n_proprio} com relevo próprio)" if n_proprio else ""
        self.lbl_nomes.config(text=f"Gera: {ids}{extras}{variacoes}{proprio}   |   molde: {nomes.molde}")

    def _montar_seletor(self):
        seletor = tk.Frame(self.raiz)
        seletor.pack(fill="x", padx=8)
        for f in FACES:
            tk.Radiobutton(
                seletor,
                text=NOMES_FACE[f],
                value=f,
                variable=self.face_atual,
                command=self._atualizar,
                indicatoron=False,
            ).pack(side="left", padx=2)

        linha_textura = tk.Frame(self.raiz)
        linha_textura.pack(fill="x", padx=8, pady=(4, 0))
        self.lbl_textura = tk.Label(linha_textura, anchor="w")
        self.lbl_textura.pack(side="left", fill="x", expand=True)
        tk.Checkbutton(
            linha_textura,
            text="Esconder textura (ver só o relevo)",
            variable=self.esconder,
            command=self._atualizar,
        ).pack(side="right")
        # só aparece em textura animada: o relevo é um só, o quadro é só para ver e pintar com a cor certa
        self.quadro_animacao = tk.Frame(linha_textura)
        tk.Label(self.quadro_animacao, text="Quadro:").pack(side="left")
        self.seletor_quadro = tk.Spinbox(
            self.quadro_animacao, from_=1, to=1, width=3, textvariable=self.quadro, command=self._atualizar
        )
        self.seletor_quadro.pack(side="left")
        self.lbl_quadros = tk.Label(self.quadro_animacao)
        self.lbl_quadros.pack(side="left")

    def _montar_forma(self):
        linha = tk.Frame(self.raiz)
        linha.pack(fill="x", padx=8, pady=(4, 0))
        tk.Label(linha, text="Gerar:").pack(side="left")
        for id_forma, forma in FORMAS.items():
            tk.Checkbutton(
                linha,
                text=forma.nome,
                variable=self.formas_marcadas[id_forma],
                command=lambda i=id_forma: self._trocar_formas(i),
            ).pack(side="left", padx=2)
        # só aparece quando há mais de uma parte marcada (ex.: cubo + slab de baixo e de cima)
        self.quadro_partes = tk.Frame(linha)
        self.quadro_partes.pack(side="left", padx=(12, 0))
        self._remontar_partes()
        # só aparece quando alguma variação tem relevo próprio
        self.quadro_alvo = tk.Frame(linha)
        self.quadro_alvo.pack(side="left", padx=(12, 0))

    def _remontar_partes(self):
        for w in self.quadro_partes.winfo_children():
            w.destroy()
        partes = self._partes_marcadas()
        if len(partes) < 2:
            return
        tk.Label(self.quadro_partes, text="Prévia 3D:").pack(side="left")
        # menu, porque a escada sozinha tem 24 partes
        tk.OptionMenu(
            self.quadro_partes,
            self.parte_previa,
            *[parte.nome for _, parte in partes],
            command=lambda _: self._atualizar(),
        ).pack(side="left", padx=2)

    def _trocar_formas(self, clicada=None):
        if clicada and self.formas_marcadas[clicada].get():
            # formas que geram o mesmo bloco (o cubo e o pilar: oak_log) não se combinam
            quer = FORMAS[clicada]
            for outra_id, outra in FORMAS.items():
                if outra_id != clicada and (outra.bloco, outra.usa_prefixo) == (quer.bloco, quer.usa_prefixo):
                    self.formas_marcadas[outra_id].set(False)
        nomes = [parte.nome for _, parte in self._partes_marcadas()]
        if nomes and self.parte_previa.get() not in nomes:
            self.parte_previa.set(nomes[0])
        self._remontar_partes()
        self._atualizar()

    def _formas_marcadas(self):
        return [f for i, f in FORMAS.items() if self.formas_marcadas[i].get()]

    def _partes_marcadas(self):
        """Lista de (forma, parte) das formas marcadas em "Gerar"."""
        return [(f, p) for f in self._formas_marcadas() for p in f.partes]

    def _parte_da_previa(self):
        candidatas = self._partes_marcadas() or [
            (f, p) for f in FORMAS.values() for p in f.partes
        ]
        escolhida = self.parte_previa.get()
        return next(((f, p) for f, p in candidatas if p.nome == escolhida), candidatas[0])

    def _montar_tela(self):
        tamanho_tela = TAMANHO * ESCALA
        self.canvas = tk.Canvas(
            self.raiz,
            width=tamanho_tela,
            height=tamanho_tela,
            highlightthickness=0,
            bg="#222",
        )
        self.canvas.pack(padx=8, pady=4)
        self.imagem_id = self.canvas.create_image(0, 0, anchor="nw")
        for i in range(1, TAMANHO):  # grade para facilitar a pintura
            self.canvas.create_line(
                i * ESCALA, 0, i * ESCALA, tamanho_tela, fill="#555"
            )
            self.canvas.create_line(
                0, i * ESCALA, tamanho_tela, i * ESCALA, fill="#555"
            )

        self.canvas.bind(
            "<Button-1>", lambda e: self._pressionou(e, round(self.nivel.get(), 2))
        )
        self.canvas.bind(
            "<B1-Motion>", lambda e: self._arrastou(e, round(self.nivel.get(), 2))
        )
        self.canvas.bind("<ButtonRelease-1>", self._soltou)
        self.canvas.bind("<Button-3>", lambda e: self._pressionou(e, 0.0))
        self.canvas.bind("<B3-Motion>", lambda e: self._arrastou(e, 0.0))
        self.canvas.bind("<ButtonRelease-3>", self._soltou)
        self.canvas.bind("<Motion>", self._mostrar_info)
        self.raiz.bind_all("<Control-z>", lambda e: self.desfazer())
        self.raiz.bind_all("<Command-z>", lambda e: self.desfazer())

    def _montar_ferramentas(self):
        ferramentas = tk.Frame(self.raiz)
        ferramentas.pack(fill="x", padx=8)
        tk.Label(ferramentas, text="Ferramenta:").pack(side="left")
        for valor, texto in [
            ("pincel", "Pincel (P)"),
            ("retangulo", "Retângulo (R)"),
            ("balde_cor", "Balde, mesma cor (B)"),
            ("balde_area", "Balde, área conectada (A)"),
            ("pipeta", "Pipeta, pega o relevo (I)"),
        ]:
            tk.Radiobutton(
                ferramentas,
                text=texto,
                value=valor,
                variable=self.ferramenta,
                indicatoron=False,
            ).pack(side="left", padx=2)
        tk.Label(ferramentas, text="Pincel (px):").pack(side="left", padx=(10, 2))
        tk.OptionMenu(ferramentas, self.tamanho_pincel, 1, 2, 3, 4).pack(side="left")

    def _montar_acoes(self):
        linha1 = tk.Frame(self.raiz)
        linha1.pack(fill="x", padx=8, pady=(4, 0))
        tk.Button(linha1, text="Desfazer (Ctrl+Z)", command=self.desfazer).pack(
            side="left"
        )
        tk.Button(linha1, text="Preencher com o nível", command=self._preencher).pack(
            side="left", padx=4
        )
        tk.Button(linha1, text="Limpar relevo", command=self._limpar).pack(side="left")
        tk.Button(linha1, text="Inverter (+/-)", command=self._inverter).pack(
            side="left", padx=4
        )

        linha2 = tk.Frame(self.raiz)
        linha2.pack(fill="x", padx=8, pady=(0, 4))
        tk.Button(
            linha2,
            text="Espelhar H (textura e relevo)",
            command=lambda: self._espelhar(True),
        ).pack(side="left")
        tk.Button(
            linha2,
            text="Espelhar V (textura e relevo)",
            command=lambda: self._espelhar(False),
        ).pack(side="left", padx=4)
        tk.Button(linha2, text="Girar 90°", command=self._girar).pack(side="left")
        tk.Button(linha2, text="Prévia de elementos", command=self._previa).pack(
            side="left", padx=4
        )
        tk.Button(linha2, text="Visualizar 3D", command=self._visualizar_3d).pack(
            side="left"
        )

        linha3 = tk.Frame(self.raiz)
        linha3.pack(fill="x", padx=8, pady=(0, 4))
        tk.Button(linha3, text="Bisel...", command=self._biselar).pack(side="left")
        tk.Button(linha3, text="Ruído...", command=self._ruido).pack(side="left", padx=4)
        tk.Label(linha3, text="Deslocar (cíclico):").pack(side="left", padx=(8, 2))
        for texto, dx, dz in (("esq.", -1, 0), ("dir.", 1, 0), ("cima", 0, -1), ("baixo", 0, 1), ("meio", 8, 8)):
            tk.Button(
                linha3, text=texto, command=lambda dx=dx, dz=dz: self._deslocar(dx, dz),
            ).pack(side="left", padx=1)

        linha4 = tk.Frame(self.raiz)
        linha4.pack(fill="x", padx=8, pady=(0, 4))
        tk.Button(linha4, text="Mosaico", command=self._abrir_mosaico).pack(side="left")
        tk.Button(linha4, text="Exportar relevo (PNG)...", command=self.exportar_relevo).pack(
            side="left", padx=4
        )
        tk.Button(linha4, text="Importar relevo (PNG)...", command=self.importar_relevo).pack(
            side="left"
        )

    def _montar_valores(self):
        linha = tk.Frame(self.raiz)
        linha.pack(fill="x", padx=8, pady=(0, 4))
        tk.Label(linha, text="Valores rápidos (px):").pack(side="left")
        for valor in (-1.5, -1.0, -0.5, -0.25, 0.25, 0.5, 1.0, 1.5):
            tk.Button(
                linha, text=f"{valor:+g}", command=lambda v=valor: self.nivel.set(v)
            ).pack(side="left", padx=2)

    def _montar_atalhos(self):
        atalhos = {
            "p": "pincel",
            "r": "retangulo",
            "b": "balde_cor",
            "a": "balde_area",
            "i": "pipeta",
        }

        def trocar(evento, valor):
            if isinstance(evento.widget, tk.Entry):  # não atrapalha ao digitar o nome
                return
            self.ferramenta.set(valor)

        for tecla, valor in atalhos.items():
            for variante in {tecla, tecla.upper()}:  # minúscula e maiúscula (Caps Lock)
                self.raiz.bind_all(f"<Key-{variante}>", lambda e, v=valor: trocar(e, v))

    # ----- variações e o que se está editando -----

    def _variacoes(self):
        """Todas as variações 2, 3... (do bloco principal e dos extras)."""
        yield from self.variacoes_principal
        for extra in self.extras:
            yield from extra.get("variacoes", [])

    def _todas_as_skins(self):
        """Os dicionários de texturas de todos os outros blocos e variações (os que não são o
        da pintura)."""
        for variacao in self.variacoes_principal:
            yield variacao["texturas"]
        for extra in self.extras:
            yield extra["texturas"]
            for variacao in extra.get("variacoes", []):
                yield variacao["texturas"]

    def _tem_relevo_proprio(self, i):
        """A variação i+2 do bloco principal tem model próprio (v<i+2>)?"""
        return i < len(self.variacoes_principal) and bool(self.variacoes_principal[i].get("relevo"))

    def _indice_em_edicao(self):
        """Índice (na lista de variações do principal) da variação que está sendo pintada, ou None."""
        return self.alvo_edicao[1] if self._variacao_em_edicao() is not None else None

    def _skins(self, indice=None):
        """As texturas que acompanham o relevo em edição: espelhar e girar valem para elas.
        indice None = a base (v1): vale para as variações que usam o v1. indice i = o model da
        variação i+2: vale para a variação de mesmo número dos blocos extras, que usam o mesmo model.
        A variação com model próprio tem arte independente da base."""
        if indice is None:
            for variacao in self.variacoes_principal:
                if not variacao.get("relevo"):
                    yield variacao["texturas"]
            for extra in self.extras:
                yield extra["texturas"]
                for i, variacao in enumerate(extra.get("variacoes", [])):
                    if variacao.get("molde") or not self._tem_relevo_proprio(i):
                        yield variacao["texturas"]
        else:
            for extra in self.extras:
                variacoes = extra.get("variacoes", [])
                if indice < len(variacoes) and not variacoes[indice].get("molde"):
                    yield variacoes[indice]["texturas"]

    def _alvos_de_edicao(self):
        """[(rótulo, alvo)]: a base e cada variação do bloco principal que tem model próprio."""
        alvos = [(ROTULO_BASE, None)]
        nome = self._nomes_do_bloco().nome
        for i, v in enumerate(self.variacoes_principal):
            if v.get("relevo"):
                alvos.append((f"{nome} v{i + 2}", ("p", i)))
        return alvos

    def _variacao_em_edicao(self):
        """A variação que está sendo pintada, ou None (a base, ou um alvo que não existe mais)."""
        alvo = self.alvo_edicao
        if alvo is None:
            return None
        try:
            variacao = self.variacoes_principal[alvo[1]]
        except IndexError:
            return None
        return variacao if variacao.get("relevo") else None

    def _remontar_alvo(self):
        """Menu "Editando:", que só existe quando alguma variação tem relevo próprio."""
        if self._variacao_em_edicao() is None:
            self.alvo_edicao = None
        alvos = self._alvos_de_edicao()
        self.alvo_rotulo.set(next((r for r, a in alvos if a == self.alvo_edicao), ROTULO_BASE))
        rotulos = [r for r, _ in alvos]
        if rotulos == self._rotulos_alvo:
            return
        self._rotulos_alvo = rotulos
        for w in self.quadro_alvo.winfo_children():
            w.destroy()
        if len(alvos) < 2:
            return
        tk.Label(self.quadro_alvo, text="Editando:").pack(side="left")
        tk.OptionMenu(
            self.quadro_alvo, self.alvo_rotulo, *rotulos, command=self._escolher_alvo
        ).pack(side="left", padx=2)

    def _escolher_alvo(self, rotulo):
        self.alvo_edicao = dict(self._alvos_de_edicao()).get(rotulo)
        self._atualizar()

    # ----- acesso à textura atual -----

    def _textura_atual(self):
        chave = self.faces[self.face_atual.get()]
        variacao = self._variacao_em_edicao()
        if variacao is not None and chave in variacao["relevo"] and chave in variacao["texturas"]:
            return VistaDaVariacao(variacao, chave)
        return self.texturas[chave]

    def _relevo_atual(self):
        return self._textura_atual()["relevo"]

    def _texturas_da_edicao(self):
        """As texturas como a prévia deve vê-las: as da base, ou com o relevo e a imagem da
        variação que está sendo pintada no lugar das da base."""
        variacao = self._variacao_em_edicao()
        if variacao is None:
            return self.texturas
        texturas = dict(self.texturas)
        for chave, grade in variacao["relevo"].items():
            if chave in self.texturas and chave in variacao["texturas"]:
                texturas[chave] = {
                    "nome": variacao["texturas"][chave]["nome"],
                    "relevo": grade,
                    "imagem": variacao["texturas"][chave]["imagem"],
                }
        return texturas

    # ----- desfazer -----

    def _capturar(self):
        return {
            "faces": dict(self.faces),
            "extras": [copiar_extra(e) for e in self.extras],
            "variacoes_principal": [copiar_variacao(v) for v in self.variacoes_principal],
            "peso_principal": self.peso_principal,
            "texturas": {
                k: {**copiar_textura(t), "relevo": [linha[:] for linha in t["relevo"]]}
                for k, t in self.texturas.items()
            },
        }

    def _empilhar(self, estado):
        self.historico.append(estado)
        del self.historico[:-DESFAZER_MAX]

    def _salvar_estado(self):
        self._empilhar(self._capturar())

    def desfazer(self):
        if not self.historico:
            return
        estado = self.historico.pop()
        self.faces = estado["faces"]
        self.texturas = estado["texturas"]
        self.extras = estado["extras"]
        self.variacoes_principal = estado["variacoes_principal"]
        self.peso_principal = estado["peso_principal"]
        self._pendente = None
        self._atualizar()

    # ----- tela -----

    def _desenhar_cortes(self):
        """Linha amarela onde a forma divide a textura lateral (ex.: o meio, no slab)."""
        self.canvas.delete("corte")
        if self.face_atual.get() not in LADOS:
            return
        alturas = {
            y
            for _, parte in self._partes_marcadas()
            for caixa in parte.volume
            for y in (caixa[1], caixa[4])
            if 0 < y < 16
        }
        for y in alturas:
            linha = (16 - y) * ESCALA  # a linha 0 da textura é o topo (y = 16)
            self.canvas.create_line(
                0, linha, TAMANHO * ESCALA, linha, fill="#ffcc00", width=2, tags="corte"
            )

    def _sombra_do_que_nao_e_usado(self):
        """Escurece os pixels da face atual que a parte escolhida na prévia não usa
        (ex.: a metade de cima da lateral, no slab de baixo). None se todos são usados."""
        _, parte = self._parte_da_previa()
        patches = patches_do_volume(parte.volume)[self.face_atual.get()]
        sombra, algum = Image.new("RGBA", (TAMANHO, TAMANHO), (0, 0, 0, 0)), False
        for z in range(TAMANHO):
            for x in range(TAMANHO):
                if not any(p.mascara[z][x] for p in patches):
                    sombra.putpixel((x, z), (0, 0, 0, 150))
                    algum = True
        return sombra if algum else None

    def _atualizar(self):
        self._remontar_alvo()
        self._atualizar_dica_dos_nomes()
        self._desenhar_cortes()
        chave = self.faces[self.face_atual.get()]
        textura = self._textura_atual()
        usada_em = [NOMES_FACE[f] for f in FACES if self.faces[f] == chave]
        editando = (
            f"Editando: {self.alvo_rotulo.get()}   |   "
            if self._variacao_em_edicao() is not None
            else ""
        )
        self.lbl_textura.config(
            text=f"{editando}Textura: {textura['nome']}   |   usada em: {', '.join(usada_em)}"
        )

        total = n_quadros(textura["imagem"])
        if total > 1:
            self.seletor_quadro.config(to=total)
            self.lbl_quadros.config(text=f"de {total}")
            self.quadro_animacao.pack(side="right", padx=8)
        else:
            self.quadro_animacao.pack_forget()
        if self.esconder.get():
            base = Image.new("RGBA", (TAMANHO, TAMANHO), (200, 200, 200, 255))
        else:
            base = self._quadro_em_exibicao(textura["imagem"])
        sombra = self._sombra_do_que_nao_e_usado()
        if sombra is not None:
            base = Image.alpha_composite(base, sombra)

        imagem = Image.alpha_composite(base, camada_do_relevo(textura["relevo"], RELEVO_MAX))
        imagem = imagem.resize((TAMANHO * ESCALA, TAMANHO * ESCALA), Image.NEAREST)
        self.foto = ImageTk.PhotoImage(imagem)
        self.canvas.itemconfig(self.imagem_id, image=self.foto)
        if self._janela_mosaico is not None:
            if self._janela_mosaico.existe():
                self._janela_mosaico.atualizar()
            else:
                self._janela_mosaico = None

    def _quadro_em_exibicao(self, imagem):
        """O quadro 16x16 que a tela mostra (o escolhido em "Quadro", ou o último se a textura tem menos)."""
        try:
            indice = int(self.quadro.get()) - 1
        except (tk.TclError, ValueError):  # campo vazio ou texto enquanto se digita
            indice = 0
        return quadro(imagem, max(0, min(indice, n_quadros(imagem) - 1)))

    def _pressionou(self, evento, valor):
        x, z = evento.x // ESCALA, evento.y // ESCALA
        if not (0 <= x < TAMANHO and 0 <= z < TAMANHO):
            return
        ferramenta = self.ferramenta.get()
        if ferramenta == "pipeta":  # pega o relevo do pixel, sem pintar
            self.nivel.set(round(self._relevo_atual()[z][x], 2))
            return
        self._pendente = self._capturar()
        self._valor_traco = valor
        if ferramenta == "retangulo":
            self._inicio = (x, z)  # o retângulo é pintado quando o botão solta
            return
        self._pintar(evento, valor)

    def _arrastou(self, evento, valor):
        if (
            self.ferramenta.get() == "pincel"
        ):  # balde, pipeta e retângulo agem só no clique
            self._pintar(evento, valor)

    def _soltou(self, evento):
        if self._inicio is not None:
            x = min(max(evento.x // ESCALA, 0), TAMANHO - 1)
            z = min(max(evento.y // ESCALA, 0), TAMANHO - 1)
            x0, z0 = self._inicio
            mudou = preencher_retangulo(
                self._relevo_atual(), x0, z0, x, z, self._valor_traco
            )
            if mudou and self._pendente is not None:
                self._empilhar(self._pendente)
            self._inicio = None
            self._atualizar()
        self._pendente = None

    def _pintar(self, evento, valor):
        x, z = evento.x // ESCALA, evento.y // ESCALA
        if not (0 <= x < TAMANHO and 0 <= z < TAMANHO):
            return
        ferramenta = self.ferramenta.get()
        if ferramenta == "pincel":
            alvos = pixels_do_pincel(x, z, self.tamanho_pincel.get())
        else:
            alvos = alvos_do_balde(
                self._textura_atual()["imagem"],
                x,
                z,
                contiguo=ferramenta == "balde_area",
            )

        relevo = self._relevo_atual()
        alterados = [(a, b) for a, b in alvos if relevo[b][a] != valor]
        if not alterados:
            return
        if (
            self._pendente is not None
        ):  # primeira mudança do traço: guarda para desfazer
            self._empilhar(self._pendente)
            self._pendente = None
        for a, b in alterados:
            relevo[b][a] = valor
        self._atualizar()

    def _mostrar_info(self, evento):
        x, z = evento.x // ESCALA, evento.y // ESCALA
        if 0 <= x < TAMANHO and 0 <= z < TAMANHO:
            h = self._relevo_atual()[z][x]
            cor = self._quadro_em_exibicao(self._textura_atual()["imagem"]).getpixel((x, z))
            self.info.config(text=f"Pixel ({x}, {z}) — relevo: {h:.2f} px — cor: {cor}")

    # ----- ferramentas de edição -----

    def _preencher(self):
        self._salvar_estado()
        preencher(self._relevo_atual(), round(self.nivel.get(), 2))
        self._atualizar()

    def _limpar(self):
        self._salvar_estado()
        self._textura_atual()["relevo"] = nova_grade()
        self._atualizar()

    def _inverter(self):
        self._salvar_estado()
        inverter(self._relevo_atual())
        self._atualizar()

    def _espelhar(self, horizontal):
        self._salvar_estado()
        textura = self._textura_atual()
        textura["relevo"], textura["imagem"] = espelhar(
            textura["relevo"], textura["imagem"], horizontal
        )
        for skin in self._skins(self._indice_em_edicao()):  # as outras texturas acompanham o relevo
            x = skin.get(self.faces[self.face_atual.get()])
            if x:
                x["imagem"] = espelhar_imagem(x["imagem"], horizontal)
        self._atualizar()

    def _girar(self):
        self._salvar_estado()
        textura = self._textura_atual()
        textura["relevo"], textura["imagem"] = girar(
            textura["relevo"], textura["imagem"]
        )
        for skin in self._skins(self._indice_em_edicao()):
            x = skin.get(self.faces[self.face_atual.get()])
            if x:
                x["imagem"] = girar_imagem(x["imagem"])
        self._atualizar()

    def _deslocar(self, dx, dz):
        self._salvar_estado()
        textura = self._textura_atual()
        textura["relevo"], textura["imagem"] = deslocar(textura["relevo"], textura["imagem"], dx, dz)
        for skin in self._skins(self._indice_em_edicao()):  # as outras texturas acompanham o relevo
            x = skin.get(self.faces[self.face_atual.get()])
            if x:
                x["imagem"] = deslocar_imagem(x["imagem"], dx, dz)
        self._atualizar()

    def _biselar(self):
        degrau = simpledialog.askfloat(
            "Bisel",
            "Quanto a borda de cada platô desce (e a de cada poço sobe), em px:",
            initialvalue=0.25,
            minvalue=PASSO_RELEVO,
            maxvalue=RELEVO_MAX,
            parent=self.raiz,
        )
        if degrau is None:
            return
        self._salvar_estado()
        mudou = biselar(self._relevo_atual(), degrau)
        self.info.config(text=f"Bisel: {mudou} pixels mudaram")
        self._atualizar()

    def _ruido(self):
        densidade = simpledialog.askinteger(
            "Ruído",
            f"Espalhar o relevo de {self.nivel.get():+g} px em quantos % dos pixels sem relevo?",
            initialvalue=15,
            minvalue=1,
            maxvalue=100,
            parent=self.raiz,
        )
        if densidade is None:
            return
        self._salvar_estado()
        mudou = ruido(
            self._relevo_atual(), round(self.nivel.get(), 2), densidade / 100, random.randrange(10**6)
        )
        self.info.config(text=f"Ruído: {mudou} pixels mudaram (Ctrl+Z desfaz e dá para tentar de novo)")
        self._atualizar()

    def _abrir_mosaico(self):
        if self._janela_mosaico is not None and self._janela_mosaico.existe():
            self._janela_mosaico.trazer_para_frente()
            return

        def obter():
            textura = self._textura_atual()
            return self._quadro_em_exibicao(textura["imagem"]), textura["relevo"], self.esconder.get()

        self._janela_mosaico = JanelaMosaico(self.raiz, obter)

    def exportar_relevo(self):
        textura = self._textura_atual()
        caminho = filedialog.asksaveasfilename(
            defaultextension=".png",
            initialfile=f"{nome_de_recurso(textura['nome'])}_relevo.png",
            filetypes=[("PNG", "*.png")],
        )
        if not caminho:
            return
        try:
            relevo_para_mapa(textura["relevo"], RELEVO_MAX).save(caminho)
        except OSError as erro:
            messagebox.showerror("Erro", f"Não consegui gravar o PNG:\n{erro}")
            return
        messagebox.showinfo(
            "Relevo exportado",
            "PNG 16x16 em tons de cinza: o cinza médio é sem relevo, mais claro sai da peça e mais "
            f"escuro entra (branco e preto são {RELEVO_MAX:+g} e {-RELEVO_MAX:+g} px).\n\n"
            'Pinte no seu editor de imagem, sem mudar o tamanho, e volte com "Importar relevo (PNG)...".',
        )

    def importar_relevo(self):
        caminho = filedialog.askopenfilename(
            filetypes=[("PNG", "*.png"), ("Todos os arquivos", "*.*")]
        )
        if not caminho:
            return
        try:
            grade = mapa_para_relevo(Image.open(caminho), RELEVO_MAX, PASSO_RELEVO)
        except (OSError, ValueError) as erro:
            messagebox.showerror("Erro", f"Não consegui usar o mapa de alturas:\n{erro}")
            return
        self._salvar_estado()
        self._textura_atual()["relevo"] = grade
        self._atualizar()

    def _modelo_da_parte(self, forma, parte):
        return gerar_modelo(self.faces, self._texturas_da_edicao(), parte, forma.parent)

    def _andamento(self, feitas, total, nome):
        self.info.config(text=f"Gerando {feitas}/{total}: {nome}...")
        self.raiz.update_idletasks()

    def _previa(self):
        partes = self._partes_marcadas()
        if not partes:
            messagebox.showwarning("Sem formas", 'Marque pelo menos uma forma em "Gerar".')
            return
        faces, texturas = self.faces, self._texturas_da_edicao()
        modelos = gerar_templates(faces, texturas, partes, progresso=self._andamento)
        self.info.config(text="")
        blocos = []
        for _, parte in partes:
            modelo = modelos[parte.id]
            linhas = [f"  {g['name']}: {len(g['children'])}" for g in modelo["groups"]]
            blocos.append(
                f"[{parte.nome}] Total: {len(modelo['elements'])} elementos\n"
                + "\n".join(linhas)
            )
        messagebox.showinfo("Prévia de elementos", "\n\n".join(blocos))

    def _obter_modelo_3d(self):
        forma, parte = self._parte_da_previa()
        modelo = self._modelo_da_parte(forma, parte)
        texturas = self._texturas_da_edicao()
        usados = texturas_usadas(self.faces)
        slots = nomes_dos_slots(usados)
        imagens = {slots[c]: self._quadro_em_exibicao(texturas[c]["imagem"]) for c in usados}
        return modelo, imagens

    def _visualizar_3d(self):
        self._janela_3d = JanelaVisualizacao(self.raiz, self._obter_modelo_3d)

    # ----- texturas e faces -----

    def _pedir_png(self, titulo):
        return filedialog.askopenfilename(
            title=titulo, filetypes=[("PNG", "*.png"), ("Todos os arquivos", "*.*")]
        )

    def _ler_png(self, caminho):
        """A imagem 16x16 do PNG, ou None (depois de explicar o problema)."""
        try:
            imagem = Image.open(caminho).convert("RGBA")
        except OSError as erro:
            messagebox.showerror("Erro", f"Não consegui abrir a imagem:\n{erro}")
            return None
        if not tamanho_valido(imagem):
            messagebox.showerror(
                "Tamanho inválido",
                f"A textura precisa ser {TAMANHO}x{TAMANHO} px, ou uma textura animada com {TAMANHO} px de "
                f"largura e altura múltipla de {TAMANHO}. A sua tem {imagem.width}x{imagem.height}.",
            )
            return None
        return imagem

    def _aplicar_textura(self, caminho, imagem, faces):
        """Põe a textura nas faces. Se o arquivo já foi carregado antes, reaproveita o relevo dele;
        se é novo, começa com o relevo da textura que estava nas faces (quando era uma só e
        "Manter o relevo" está marcado)."""
        antigas = {self.faces[f] for f in faces}
        if caminho not in self.texturas:
            relevo = nova_grade()
            if self.manter_relevo.get() and len(antigas) == 1:
                relevo = [linha[:] for linha in self.texturas[next(iter(antigas))]["relevo"]]
            self.texturas[caminho] = {
                "nome": os.path.splitext(os.path.basename(caminho))[0],
                "imagem": imagem,
                "relevo": relevo,
            }
            mcmeta, aviso = ler_mcmeta(caminho)  # textura animada: o .mcmeta ao lado do PNG vai junto
            if mcmeta is not None:
                self.texturas[caminho]["mcmeta"] = mcmeta
            if aviso:
                messagebox.showwarning("Arquivo .mcmeta", aviso)
        for f in faces:
            self.faces[f] = caminho
        for antiga in antigas:  # textura substituída por inteiro: as outras passam para a nova
            if antiga != caminho and antiga not in self.faces.values():
                for skin in self._todas_as_skins():
                    if antiga in skin and caminho not in skin:
                        skin[caminho] = skin.pop(antiga)
                for variacao in self._variacoes():  # o relevo próprio acompanha a troca de chave
                    relevo = variacao.get("relevo")
                    if relevo and antiga in relevo and caminho not in relevo:
                        relevo[caminho] = relevo.pop(antiga)

    def _nome_a_partir_do_png(self, caminho):
        """Enquanto o nome ainda é o padrão, ele vira o do arquivo (oak_log_top.png -> oak_log)."""
        if self.nome.get().strip() in ("", "bloco"):
            arquivo = os.path.splitext(os.path.basename(caminho))[0]
            self.nome.set(nome_de_recurso(nome_do_bloco_do_png(arquivo)))

    def abrir(self):
        caminho = self._pedir_png("Textura desta face")
        if not caminho:
            return
        imagem = self._ler_png(caminho)
        if imagem is None:
            return
        escolhidas = escolher_faces(
            self.raiz, "Aplicar a textura em quais faces?", [self.face_atual.get()]
        )
        if not escolhidas:
            return
        self._salvar_estado()
        self._aplicar_textura(caminho, imagem, escolhidas)
        self._nome_a_partir_do_png(caminho)
        self._atualizar()

    def _pedir_irma(self, lado, sufixos, titulo):
        """O PNG ao lado do de lado (x_top.png...); se não existir, pede ao usuário. "" se cancelar."""
        achada = irma_da_textura(lado, sufixos)
        return achada or self._pedir_png(titulo)

    def abrir_lado_ponta(self):
        """Pilar: a textura de lado nas quatro faces laterais e a da ponta em cima e embaixo."""
        lado = self._pedir_png("Textura do LADO (ex.: oak_log.png)")
        if not lado:
            return
        arquivo = os.path.basename(lado)
        ponta = self._pedir_irma(
            lado, ("_top", "_end"), f"Não achei a ponta de {arquivo}. Escolha a textura da PONTA (ex.: oak_log_top.png)"
        )
        if not ponta:
            return
        imagens = [self._ler_png(c) for c in (lado, ponta)]
        if any(i is None for i in imagens):
            return
        self._salvar_estado()
        self._aplicar_textura(lado, imagens[0], list(LADOS))
        self._aplicar_textura(ponta, imagens[1], ["up", "down"])
        self.formas_marcadas["pilar"].set(True)  # o pilar tira o cubo (os dois geram o mesmo bloco)
        self._nome_a_partir_do_png(lado)
        self._trocar_formas("pilar")

    def abrir_topo_lado_baixo(self):
        """Textura de cima, de lado e de baixo diferentes (grama, mesa...)."""
        lado = self._pedir_png("Textura do LADO (ex.: grass_block_side.png)")
        if not lado:
            return
        arquivo = os.path.basename(lado)
        topo = self._pedir_irma(
            lado, ("_top",), f"Não achei a textura de CIMA de {arquivo} (x_top.png). Escolha o arquivo"
        )
        if not topo:
            return
        baixo = self._pedir_irma(
            lado, ("_bottom",), f"Não achei a textura de BAIXO de {arquivo} (x_bottom.png). Cancelar usa a de cima"
        )
        caminhos = [lado, topo] + ([baixo] if baixo else [])
        imagens = {c: self._ler_png(c) for c in caminhos}
        if any(i is None for i in imagens.values()):
            return
        self._salvar_estado()
        self._aplicar_textura(lado, imagens[lado], list(LADOS))
        self._aplicar_textura(topo, imagens[topo], ["up"] + ([] if baixo else ["down"]))
        if baixo:
            self._aplicar_textura(baixo, imagens[baixo], ["down"])
        self._nome_a_partir_do_png(lado)
        self._atualizar()

    def gerenciar_blocos(self):
        usados = texturas_usadas(self.faces)
        if len(usados) not in (1, 2):
            messagebox.showinfo(
                "Blocos e variações",
                "Os blocos extras e as variações funcionam com uma textura em todas as faces, ou com "
                f"duas (lado e ponta, como o pilar). Este bloco usa {len(usados)}.",
            )
            return
        # com duas texturas: a da ponta é a da face de cima e a outra é a do lado
        ponta = self.faces["up"]
        chaves = (usados[0],) if len(usados) == 1 else (next(c for c in usados if c != ponta), ponta)
        novo = janela_blocos(
            self.raiz,
            self._nomes_do_bloco().nome,
            self.peso_principal,
            self.variacoes_principal,
            self.extras,
            chaves,
            {c: self.texturas[c]["relevo"] for c in chaves},
        )
        if novo is None:
            return
        self._salvar_estado()
        self.peso_principal, self.variacoes_principal, self.extras = novo
        self._atualizar()

    def copiar_para_faces(self):
        origem = self.faces[self.face_atual.get()]
        escolhidas = escolher_faces(
            self.raiz, "Copiar esta textura para quais faces?", []
        )
        if not escolhidas:
            return
        self._salvar_estado()
        for f in escolhidas:
            self.faces[f] = origem
        self._atualizar()

    # ----- JSON -----

    def _dados_do_gerador(self):
        """Tudo que é preciso para reabrir o projeto: texturas (em PNG), relevo e faces."""
        return para_json(
            Projeto.de_argumentos(
                self.nome.get().strip() or "bloco",
                self.prefixo.get().strip(),
                self.molde.get().strip(),
                [f.id for f in self._formas_marcadas()],
                self.peso_principal,
                self.faces,
                self.texturas,
                self.extras,
                self.variacoes_principal,
            )
        )

    def importar_json(self):
        pasta = pasta_projetos(self.raiz_pack)
        opcoes = {"initialdir": str(pasta)} if pasta.exists() else {}
        caminho = filedialog.askopenfilename(
            filetypes=[("JSON", "*.json"), ("Todos os arquivos", "*.*")], **opcoes
        )
        if not caminho:
            return
        try:
            with open(caminho, encoding="utf-8") as arq:
                dados = json.load(arq)
        except (OSError, json.JSONDecodeError) as erro:
            messagebox.showerror("Erro", f"Não consegui ler o arquivo:\n{erro}")
            return

        try:
            p = de_json(dados).argumentos()
        except ValueError as erro:
            messagebox.showerror("Não consegui importar", str(erro))
            return
        novas, faces, nome, formas = p["texturas"], p["faces"], p["nome"], p["formas"]
        prefixo, molde, extras, peso, variacoes = p["prefixo"], p["molde"], p["extras"], p["peso"], p["variacoes"]

        self._salvar_estado()
        self.texturas = novas
        self.faces = faces
        self.nome.set(nome)
        self.prefixo.set(prefixo)
        self.molde.set(molde)
        self.extras = extras
        self.peso_principal = peso
        self.variacoes_principal = variacoes
        self.alvo_edicao = None  # volta a pintar a base do projeto importado
        for id_forma, var in self.formas_marcadas.items():
            var.set(id_forma in formas)
        self._trocar_formas()

    def regerar_todos(self):
        projetos = listar_projetos(self.raiz_pack)
        if not projetos:
            messagebox.showinfo(
                "Regerar projetos", f"Não há projetos em {pasta_projetos(self.raiz_pack)}. Gere um bloco antes."
            )
            return
        escolhidos = janela_regerar(self.raiz, projetos)
        if not escolhidos:
            return

        def andamento(i, total, nome, feitas, partes, parte):
            self.info.config(text=f"Projeto {i}/{total} ({nome}): {feitas}/{partes} {parte}...")
            self.raiz.update_idletasks()

        try:
            resultados = regerar_projetos(escolhidos, self.raiz_pack, andamento)
        finally:
            self.info.config(text="")
        feitos = [r for r in resultados if r.resultado is not None]
        erros = [f"{r.nome}: {r.erro}" for r in resultados if r.resultado is None]
        texto = f"{len(feitos)} de {len(resultados)} projetos regerados."
        if erros:
            texto += "\n\nNão foram regerados:\n" + "\n".join(erros)
        avisos = [f"{r.nome}: {a}" for r in feitos for a in r.resultado.avisos]
        if avisos:
            texto += "\n\nAtenção:\n" + "\n".join(avisos)
        antigos = antigos_do_lote(resultados)
        if antigos:  # só o que nenhum projeto do lote gravou de novo
            amostra = antigos[:8]
            mais = len(antigos) - len(amostra)
            pergunta = (
                f"{len(antigos)} arquivos gerados antes não fazem mais parte de nenhum dos projetos "
                "regerados:\n  " + "\n  ".join(amostra)
                + (f"\n  ... e mais {mais}" if mais else "")
                + "\n\nApagar esses arquivos? (Só faça isso se você regerou todos os projetos que usam esses moldes.)"
            )
            if messagebox.askyesno("Arquivos antigos", pergunta):
                texto += f"\n\n{apagar_antigos(self.raiz_pack, antigos)} arquivos antigos apagados."
        (messagebox.showwarning if erros else messagebox.showinfo)("Regerar projetos", texto)

    def gerar(self):
        formas = self._formas_marcadas()
        if not formas:
            messagebox.showwarning("Sem formas", 'Marque pelo menos uma forma em "Gerar".')
            return
        usados = texturas_usadas(self.faces)
        if not any(tem_relevo(self.texturas[c]["relevo"]) for c in usados):
            messagebox.showwarning(
                "Sem relevo", "Pinte algum relevo antes de gerar."
            )
            return
        # mostra os nomes que de fato vão para os arquivos (prefixo e molde vazios continuam
        # vazios: o automático depende do nome, que pode mudar para o próximo bloco)
        nomes = self._nomes_do_bloco()
        nome = nomes.nome
        prefixo = nome_de_recurso(self.prefixo.get(), padrao="") if self.prefixo.get().strip() else ""
        molde = nome_de_recurso(self.molde.get(), padrao="") if self.molde.get().strip() else ""
        self.nome.set(nome)
        self.prefixo.set(prefixo)
        self.molde.set(molde)
        try:
            resultado = escrever_bloco(
                nome,
                formas,
                self.faces,
                self.texturas,
                self._dados_do_gerador(),
                raiz=self.raiz_pack,
                progresso=self._andamento,
                prefixo=prefixo,
                molde=molde,
                extras=self.extras,
                peso=self.peso_principal,
                variacoes=self.variacoes_principal,
            )
        except ValueError as erro:
            messagebox.showerror("Não foi possível gerar", str(erro))
            return
        except OSError as erro:
            messagebox.showerror("Erro", f"Não consegui gravar os arquivos:\n{erro}")
            return
        finally:
            self.info.config(text="")

        texto = resultado.resumo()
        if resultado.antigos:  # sobras de variações removidas, prefixo trocado...
            amostra = resultado.antigos[:8]
            mais = len(resultado.antigos) - len(amostra)
            pergunta = (
                f"{len(resultado.antigos)} arquivos gerados antes por este projeto não fazem mais "
                "parte dele:\n  " + "\n  ".join(amostra)
                + (f"\n  ... e mais {mais}" if mais else "")
                + "\n\nApagar esses arquivos?"
            )
            if messagebox.askyesno("Arquivos antigos", pergunta):
                apagados = apagar_antigos(self.raiz_pack, resultado.antigos)
                texto += f"\n\n{apagados} arquivos antigos apagados."
        if resultado.avisos:
            texto += "\n\nAtenção:\n" + "\n".join(resultado.avisos)
        messagebox.showinfo("Pronto", texto)
