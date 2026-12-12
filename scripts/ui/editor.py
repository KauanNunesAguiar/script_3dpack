"""Interface: a classe Editor cuida da janela, dos cliques e do JSON."""

import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import Image, ImageTk

from formas.registro import FORMAS
from nucleo.grade import nova_grade, tem_relevo
from nucleo.imagens import png_de_base64, png_em_base64
from nucleo.minecraft import FACES, LADOS, NOMES_FACE, TAMANHO
from nucleo.modelo import gerar_modelo
from nucleo.texturas import nomes_dos_slots, texturas_usadas
from nucleo.volume import patches_do_volume
from pack.blocos import (
    copiar_extra,
    copiar_variacao,
    extra_de_json,
    extra_para_json,
    variacao_de_json,
    variacao_para_json,
)
from pack.caminhos import RAIZ, nome_de_recurso, pasta_projetos
from pack.escritor import apagar_antigos, escrever_bloco
from pack.geracao import gerar_templates
from pack.nomes import NomesDoBloco, prefixo_automatico
from ui.constantes import DESFAZER_MAX, ESCALA, PADRAO, PASSO_RELEVO, RELEVO_MAX
from ui.ferramentas import (
    alvos_do_balde,
    espelhar,
    espelhar_imagem,
    girar,
    girar_imagem,
    inverter,
    preencher,
    preencher_retangulo,
)
from ui.janelas import escolher_faces, janela_blocos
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
        self.nome = tk.StringVar(value="bloco")
        self.prefixo = tk.StringVar(value="")  # vazio = automático (oak_planks -> oak)
        self.molde = tk.StringVar(value="")  # vazio = igual ao nome
        # blocos que reaproveitam os templates deste, trocando só a textura:
        # [{"nome", "prefixo", "texturas": {chave da textura: {"nome", "imagem"}}}]
        self.extras = []
        # variações 2, 3... do bloco principal (a 1 é a textura que se pinta) e o peso da 1
        self.variacoes_principal = []
        self.peso_principal = 1
        # o que se pinta: None = a base (o relevo do molde); ("p", i) = variação i+2 do principal
        # com relevo próprio; ("e", bloco, i) = variação i+2 de um bloco extra com relevo próprio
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

    def _montar_nomes(self):
        linha = tk.Frame(self.raiz)
        linha.pack(fill="x", padx=8, pady=(0, 2))
        tk.Label(linha, text="Nome:").pack(side="left")
        tk.Entry(linha, textvariable=self.nome, width=16).pack(side="left")
        tk.Label(linha, text="Prefixo (slab, escada):").pack(side="left", padx=(10, 2))
        tk.Entry(linha, textvariable=self.prefixo, width=10).pack(side="left")
        tk.Label(linha, text="Molde:").pack(side="left", padx=(10, 2))
        tk.Entry(linha, textvariable=self.molde, width=10).pack(side="left")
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

    def _atualizar_dica_dos_nomes(self):
        nomes = self._nomes_do_bloco()
        ids = ", ".join(nomes.id_do_bloco(f) for f in self._formas_marcadas()) or "(nenhuma forma)"
        extras = f"  + {len(self.extras)} bloco(s) extra(s)" if self.extras else ""
        n_var = len(self.variacoes_principal) + sum(len(e.get("variacoes", [])) for e in self.extras)
        variacoes = f"  | {n_var} variação(ões)" if n_var else ""
        n_proprio = sum(1 for v in self._variacoes() if v.get("relevo"))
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

    def _montar_forma(self):
        linha = tk.Frame(self.raiz)
        linha.pack(fill="x", padx=8, pady=(4, 0))
        tk.Label(linha, text="Gerar:").pack(side="left")
        for id_forma, forma in FORMAS.items():
            tk.Checkbutton(
                linha,
                text=forma.nome,
                variable=self.formas_marcadas[id_forma],
                command=self._trocar_formas,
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

    def _trocar_formas(self):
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

    def _skins(self):
        """As texturas que acompanham o relevo da base: espelhar, girar e trocar a textura
        principal valem para elas. Variações com relevo próprio têm arte independente e ficam de fora."""
        for variacao in self.variacoes_principal:
            if not variacao.get("relevo"):
                yield variacao["texturas"]
        for extra in self.extras:
            yield extra["texturas"]
            for variacao in extra.get("variacoes", []):
                if not variacao.get("relevo"):
                    yield variacao["texturas"]

    def _alvos_de_edicao(self):
        """[(rótulo, alvo)]: a base e cada variação que tem relevo próprio."""
        alvos = [(ROTULO_BASE, None)]
        nome = self._nomes_do_bloco().nome
        for i, v in enumerate(self.variacoes_principal):
            if v.get("relevo"):
                alvos.append((f"{nome} v{i + 2}", ("p", i)))
        for b, extra in enumerate(self.extras):
            for i, v in enumerate(extra.get("variacoes", [])):
                if v.get("relevo"):
                    alvos.append((f"{extra['nome']} v{i + 2}", ("e", b, i)))
        return alvos

    def _variacao_em_edicao(self):
        """A variação que está sendo pintada, ou None (a base, ou um alvo que não existe mais)."""
        alvo = self.alvo_edicao
        if alvo is None:
            return None
        try:
            if alvo[0] == "p":
                variacao = self.variacoes_principal[alvo[1]]
            else:
                variacao = self.extras[alvo[1]]["variacoes"][alvo[2]]
        except (IndexError, KeyError):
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
                k: {
                    "nome": t["nome"],
                    "imagem": t["imagem"].copy(),
                    "relevo": [linha[:] for linha in t["relevo"]],
                }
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

        if self.esconder.get():
            base = Image.new("RGBA", (TAMANHO, TAMANHO), (200, 200, 200, 255))
        else:
            base = textura["imagem"]
        sombra = self._sombra_do_que_nao_e_usado()
        if sombra is not None:
            base = Image.alpha_composite(base, sombra)

        camada = Image.new("RGBA", (TAMANHO, TAMANHO), (0, 0, 0, 0))
        relevo = textura["relevo"]
        for z in range(TAMANHO):
            for x in range(TAMANHO):
                h = relevo[z][x]
                if h != 0:
                    t = min(abs(h) / RELEVO_MAX, 1)
                    cor = (
                        (255, 0, 0) if h > 0 else (0, 160, 255)
                    )  # vermelho sai, azul entra
                    camada.putpixel((x, z), (*cor, int(80 + 175 * t)))
        imagem = Image.alpha_composite(base, camada)
        imagem = imagem.resize((TAMANHO * ESCALA, TAMANHO * ESCALA), Image.NEAREST)
        self.foto = ImageTk.PhotoImage(imagem)
        self.canvas.itemconfig(self.imagem_id, image=self.foto)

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
            alvos = [(x, z)]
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
            cor = self._textura_atual()["imagem"].getpixel((x, z))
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
        if self._variacao_em_edicao() is None:  # a variação com relevo próprio não segue a base
            for skin in self._skins():  # as outras texturas acompanham o relevo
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
        if self._variacao_em_edicao() is None:
            for skin in self._skins():
                x = skin.get(self.faces[self.face_atual.get()])
                if x:
                    x["imagem"] = girar_imagem(x["imagem"])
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
        imagens = {slots[c]: texturas[c]["imagem"] for c in usados}
        return modelo, imagens

    def _visualizar_3d(self):
        self._janela_3d = JanelaVisualizacao(self.raiz, self._obter_modelo_3d)

    # ----- texturas e faces -----

    def abrir(self):
        caminho = filedialog.askopenfilename(
            filetypes=[("PNG", "*.png"), ("Todos os arquivos", "*.*")]
        )
        if not caminho:
            return
        try:
            imagem = Image.open(caminho).convert("RGBA")
        except OSError as erro:
            messagebox.showerror("Erro", f"Não consegui abrir a imagem:\n{erro}")
            return
        if imagem.size != (TAMANHO, TAMANHO):
            messagebox.showerror(
                "Tamanho inválido",
                f"A textura precisa ser {TAMANHO}x{TAMANHO} px. "
                f"A sua tem {imagem.width}x{imagem.height}.",
            )
            return
        escolhidas = escolher_faces(
            self.raiz, "Aplicar a textura em quais faces?", [self.face_atual.get()]
        )
        if not escolhidas:
            return
        self._salvar_estado()
        # se o mesmo arquivo já foi carregado antes, reaproveita o relevo dele
        if caminho not in self.texturas:
            self.texturas[caminho] = {
                "nome": os.path.splitext(os.path.basename(caminho))[0],
                "imagem": imagem,
                "relevo": nova_grade(),
            }
        antigas = {self.faces[f] for f in escolhidas}
        for f in escolhidas:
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
        self._atualizar()

    def gerenciar_blocos(self):
        usados = texturas_usadas(self.faces)
        if len(usados) != 1:
            messagebox.showinfo(
                "Blocos e variações",
                "Por enquanto os blocos extras e as variações só funcionam quando todas as faces "
                f"usam a mesma textura (este bloco usa {len(usados)}).",
            )
            return
        novo = janela_blocos(
            self.raiz,
            self._nomes_do_bloco().nome,
            self.peso_principal,
            self.variacoes_principal,
            self.extras,
            usados[0],
            self.texturas[usados[0]]["relevo"],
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
        indices = {chave: str(i) for i, chave in enumerate(self.texturas)}
        return {
            "versao": 5,
            "nome": self.nome.get().strip() or "bloco",
            "prefixo": self.prefixo.get().strip(),
            "molde": self.molde.get().strip(),
            "formas": [f.id for f in self._formas_marcadas()],
            "peso": self.peso_principal,
            "variacoes": [variacao_para_json(v, indices) for v in self.variacoes_principal],
            "extras": [extra_para_json(e, indices) for e in self.extras],
            "faces": {f: indices[self.faces[f]] for f in FACES},
            "texturas": {
                indices[chave]: {
                    "nome": t["nome"],
                    "relevo": t["relevo"],
                    "png": png_em_base64(t["imagem"]),
                }
                for chave, t in self.texturas.items()
            },
        }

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

        g = None
        if isinstance(dados, dict):  # projeto de scripts/models, ou JSON antigo com gerador_dados
            g = dados if "texturas" in dados else dados.get("gerador_dados")
        if not g:
            messagebox.showerror(
                "Sem dados do gerador",
                "Este JSON não tem os dados do gerador. Importe um arquivo da pasta "
                "scripts/models (ou um JSON antigo gerado por este script). "
                "Models editados no Blockbench não servem para importar.",
            )
            return

        try:
            novas, mapa = {}, {}
            for i, (antiga, t) in enumerate(g["texturas"].items()):
                chave = f"__importada_{i}"
                novas[chave] = {
                    "nome": t["nome"],
                    "imagem": png_de_base64(t["png"]),
                    "relevo": [[float(v) for v in linha] for linha in t["relevo"]],
                }
                mapa[antiga] = chave
            faces = {f: mapa[g["faces"][f]] for f in FACES}
            nome = g.get("nome", "bloco")
            # projetos antigos tinham uma forma só ("forma"); os mais antigos eram cubos
            formas = g.get("formas") or ([g["forma"]] if "forma" in g else ["cubo"])
            formas = [f for f in formas if f in FORMAS] or ["cubo"]
            prefixo, molde = g.get("prefixo", ""), g.get("molde", "")
            extras = [extra_de_json(e, mapa) for e in g.get("extras", [])]
            peso = int(g.get("peso", 1))
            variacoes = [variacao_de_json(v, mapa) for v in g.get("variacoes", [])]
        except (KeyError, ValueError, TypeError, OSError) as erro:
            messagebox.showerror(
                "Erro", f"Os dados do gerador estão incompletos:\n{erro}"
            )
            return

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
