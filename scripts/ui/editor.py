"""Interface: a classe Editor cuida da janela, dos cliques e do JSON."""

import json
import os
import random
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageEnhance, ImageTk

from formas.registro import FORMAS
from nucleo.ajuste import aplicar as aplicar_ajuste
from nucleo.ajuste import copiar as copiar_ajustes
from nucleo.ajuste import faces_sem_relevo, normalizar as normalizar_ajuste, resumo as resumo_do_ajuste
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
    filtrar_relevo,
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


class VistaDoAjuste:
    """Faz o relevo próprio de uma forma parecer uma textura do editor: ["relevo"] lê e grava na
    grade do ajuste; o resto (imagem, nome) é o da textura do molde e não muda por aqui."""

    def __init__(self, grades, chave, base):
        self.grades = grades
        self.chave = chave
        self.base = base

    def __getitem__(self, campo):
        if campo == "relevo":
            return self.grades[self.chave]
        return self.base[campo]

    def __setitem__(self, campo, valor):
        if campo == "relevo":
            self.grades[self.chave] = valor
        # a imagem é do molde: espelhar ou girar aqui só vale para o relevo desta forma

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
        # ajustes de relevo por forma, {id da forma: ajuste} (nucleo/ajuste.py)
        self.ajustes = {}
        self.forma_ajuste = tk.StringVar(value="")  # a forma escolhida na aba Ajuste
        self.aj_escala = tk.IntVar(value=100)
        self.aj_fora = tk.DoubleVar(value=RELEVO_MAX)
        self.aj_dentro = tk.DoubleVar(value=RELEVO_MAX)
        self.aj_faces = {f: tk.BooleanVar(value=True) for f in FACES}  # True = a face recebe relevo
        self.aj_proprio = tk.BooleanVar(value=False)
        self._sincronizando = False  # True enquanto a tela copia o ajuste para os controles
        self._arrastando_ajuste = False
        self._antes_do_ajuste = None  # estado de antes de arrastar um controle do ajuste
        self._controles_ajuste = []
        # vista da tela de pintura (não muda o relevo, só o que se vê)
        self.ver_relevo = tk.BooleanVar(value=True)
        self.ver_sinal = tk.StringVar(value="tudo")  # tudo, fora ou dentro
        self.opacidade_relevo = tk.IntVar(value=100)
        self.brilho_textura = tk.IntVar(value=100)
        self.ver_grade = tk.BooleanVar(value=True)
        self.ver_sombra = tk.BooleanVar(value=True)
        self.ver_cortes = tk.BooleanVar(value=True)
        self.ver_valores = tk.BooleanVar(value=False)
        # quais formas gerar (formas/registro.py); a mesma textura e relevo valem para todas
        self.formas_marcadas = {
            id_forma: tk.BooleanVar(value=id_forma == "cubo") for id_forma in FORMAS
        }
        self.parte_previa = tk.StringVar(value="cubo")  # nome da parte mostrada no 3D

        self._montar_barra()
        corpo = tk.Frame(raiz)
        corpo.pack(fill="both", expand=True, padx=8)
        esquerda = tk.Frame(corpo)  # o que se pinta
        esquerda.pack(side="left", anchor="n")
        direita = tk.Frame(corpo)  # as opções, em abas
        direita.pack(side="left", fill="both", expand=True, padx=(8, 0), anchor="n")
        self._montar_seletor(esquerda)
        self._montar_tela(esquerda)
        self._montar_abas(direita)
        self._montar_atalhos()
        self.info = tk.Label(
            raiz, text="Abra uma textura 16x16 ou comece a pintar", anchor="w"
        )
        self.info.pack(fill="x", padx=8, pady=(4, 8))

        self._atualizar()

    # ----- montagem da interface -----

    def _montar_barra(self):
        """Só o essencial fica sempre à vista; o resto está nas abas à direita."""
        barra = tk.Frame(self.raiz)
        barra.pack(fill="x", padx=8, pady=(8, 4))
        tk.Button(barra, text="Gerar no pack", command=self.gerar).pack(side="left")
        tk.Button(barra, text="Importar projeto...", command=self.importar_json).pack(
            side="left", padx=4
        )
        tk.Button(barra, text="Regerar projetos...", command=self.regerar_todos).pack(side="left")
        tk.Button(barra, text="Desfazer (Ctrl+Z)", command=self.desfazer).pack(side="left", padx=4)

    def _secao(self, pai, titulo):
        """Um quadro com título dentro de uma aba."""
        quadro = tk.LabelFrame(pai, text=titulo, padx=6, pady=4)
        quadro.pack(fill="x", padx=4, pady=3)
        return quadro

    def _montar_abas(self, pai):
        """As opções ficam em abas, para não aparecer tudo de uma vez."""
        self.abas = ttk.Notebook(pai)
        self.abas.pack(fill="both", expand=True)
        for titulo, montar in (
            ("Pintar", self._aba_pintar),
            ("Transformar", self._aba_transformar),
            ("Formas", self._aba_formas),
            ("Ajuste", self._aba_ajuste),
            ("Bloco", self._aba_bloco),
            ("Vista", self._aba_vista),
        ):
            quadro = tk.Frame(self.abas)
            montar(quadro)
            self.abas.add(quadro, text=titulo)

    def _aba_pintar(self, aba):
        secao = self._secao(aba, "Ferramenta")
        self._montar_ferramentas(secao)
        secao = self._secao(aba, "Valores rápidos (px)")
        self._montar_valores(secao)
        secao = self._secao(aba, "Relevo da face")
        tk.Button(secao, text="Preencher com o nível", command=self._preencher).pack(fill="x", pady=1)
        tk.Button(secao, text="Limpar relevo", command=self._limpar).pack(fill="x", pady=1)
        tk.Button(secao, text="Inverter (+/-)", command=self._inverter).pack(fill="x", pady=1)

    def _aba_transformar(self, aba):
        secao = self._secao(aba, "Textura e relevo juntos")
        linha = tk.Frame(secao)
        linha.pack(fill="x")
        tk.Button(
            linha, text="Espelhar H", command=lambda: self._espelhar(True)
        ).pack(side="left")
        tk.Button(
            linha, text="Espelhar V", command=lambda: self._espelhar(False)
        ).pack(side="left", padx=4)
        tk.Button(linha, text="Girar 90°", command=self._girar).pack(side="left")
        linha = tk.Frame(secao)
        linha.pack(fill="x", pady=(4, 0))
        tk.Label(linha, text="Deslocar (cíclico):").pack(side="left")
        for texto, dx, dz in (("esq.", -1, 0), ("dir.", 1, 0), ("cima", 0, -1), ("baixo", 0, 1), ("meio", 8, 8)):
            tk.Button(
                linha, text=texto, command=lambda dx=dx, dz=dz: self._deslocar(dx, dz),
            ).pack(side="left", padx=1)
        secao = self._secao(aba, "Só o relevo")
        linha = tk.Frame(secao)
        linha.pack(fill="x")
        tk.Button(linha, text="Bisel...", command=self._biselar).pack(side="left")
        tk.Button(linha, text="Ruído...", command=self._ruido).pack(side="left", padx=4)
        linha = tk.Frame(secao)
        linha.pack(fill="x", pady=(4, 0))
        tk.Button(linha, text="Exportar relevo (PNG)...", command=self.exportar_relevo).pack(side="left")
        tk.Button(linha, text="Importar relevo (PNG)...", command=self.importar_relevo).pack(
            side="left", padx=4
        )
        secao = self._secao(aba, "Ver o resultado")
        linha = tk.Frame(secao)
        linha.pack(fill="x")
        tk.Button(linha, text="Mosaico", command=self._abrir_mosaico).pack(side="left")
        tk.Button(linha, text="Prévia de elementos", command=self._previa).pack(side="left", padx=4)
        tk.Button(linha, text="Visualizar 3D", command=self._visualizar_3d).pack(side="left")

    def _aba_formas(self, aba):
        self._montar_forma(aba)

    def _aba_ajuste(self, aba):
        self._montar_ajuste(aba)

    def _aba_bloco(self, aba):
        self._montar_nomes(aba)
        secao = self._secao(aba, "Texturas")
        tk.Button(secao, text="Textura desta face...", command=self.abrir).pack(fill="x", pady=1)
        tk.Button(
            secao, text="Copiar textura para faces...", command=self.copiar_para_faces
        ).pack(fill="x", pady=1)
        tk.Button(secao, text="Lado + ponta (pilar)...", command=self.abrir_lado_ponta).pack(fill="x", pady=1)
        tk.Button(secao, text="Topo, lado e baixo...", command=self.abrir_topo_lado_baixo).pack(fill="x", pady=1)
        tk.Checkbutton(
            secao, text="Manter o relevo ao trocar a textura", variable=self.manter_relevo
        ).pack(anchor="w")
        secao = self._secao(aba, "Blocos")
        tk.Button(secao, text="Blocos e variações...", command=self.gerenciar_blocos).pack(fill="x")

    def _aba_vista(self, aba):
        """Só muda o que aparece na tela de pintura; nada disso entra no model gerado."""
        secao = self._secao(aba, "Relevo")
        tk.Checkbutton(
            secao, text="Mostrar o relevo (H)", variable=self.ver_relevo, command=self._atualizar
        ).pack(anchor="w")
        linha = tk.Frame(secao)
        linha.pack(fill="x")
        for valor, texto in (("tudo", "Tudo"), ("fora", "Só o que sai"), ("dentro", "Só o que entra")):
            tk.Radiobutton(
                linha, text=texto, value=valor, variable=self.ver_sinal, command=self._atualizar
            ).pack(side="left")
        tk.Scale(
            secao, from_=10, to=100, resolution=5, orient="horizontal", variable=self.opacidade_relevo,
            label="Opacidade do relevo (%)", command=lambda _: self._atualizar(),
        ).pack(fill="x")
        tk.Checkbutton(
            secao, text="Mostrar o valor de cada pixel (px)", variable=self.ver_valores, command=self._atualizar
        ).pack(anchor="w")
        secao = self._secao(aba, "Textura")
        tk.Checkbutton(
            secao, text="Esconder a textura (ver só o relevo)", variable=self.esconder, command=self._atualizar
        ).pack(anchor="w")
        tk.Scale(
            secao, from_=10, to=100, resolution=5, orient="horizontal", variable=self.brilho_textura,
            label="Brilho da textura (%)", command=lambda _: self._atualizar(),
        ).pack(fill="x")
        secao = self._secao(aba, "Guias")
        tk.Checkbutton(
            secao, text="Grade dos pixels (G)", variable=self.ver_grade, command=self._atualizar
        ).pack(anchor="w")
        tk.Checkbutton(
            secao, text="Escurecer o que a parte da prévia não usa", variable=self.ver_sombra, command=self._atualizar
        ).pack(anchor="w")
        tk.Checkbutton(
            secao, text="Linhas amarelas de corte", variable=self.ver_cortes, command=self._atualizar
        ).pack(anchor="w")
        tk.Label(
            aba, anchor="w", justify="left", wraplength=340, fg="#666",
            text='A visualização 3D tem as suas próprias opções (só a base, contorno).',
        ).pack(fill="x", padx=6, pady=4)

    def _montar_nomes(self, pai):
        secao = self._secao(pai, "Nomes")
        for texto, var, largura in (
            ("Nome:", self.nome, 18),
            ("Prefixo (slab, escada):", self.prefixo, 12),
            ("Molde:", self.molde, 12),
        ):
            linha = tk.Frame(secao)
            linha.pack(fill="x", pady=1)
            tk.Label(linha, text=texto, width=22, anchor="w").pack(side="left")
            tk.Entry(linha, textvariable=var, width=largura).pack(side="left")
            if var is self.molde:
                self.btn_molde = tk.Button(linha, command=self._usar_molde_sugerido)  # só aparece com sugestão
        self.lbl_nomes = tk.Label(secao, anchor="w", justify="left", wraplength=340)
        self.lbl_nomes.pack(fill="x", pady=(4, 0))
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
        n_ajustes = sum(1 for f in self._formas_marcadas() if self.ajustes.get(f.id))
        ajustadas = f"  | {n_ajustes} forma(s) com relevo ajustado" if n_ajustes else ""
        self.lbl_nomes.config(text=f"Gera: {ids}{extras}{variacoes}{proprio}{ajustadas}   |   molde: {nomes.molde}")

    def _montar_seletor(self, pai):
        seletor = tk.Frame(pai)
        seletor.pack(fill="x")
        for f in FACES:
            tk.Radiobutton(
                seletor,
                text=NOMES_FACE[f],
                value=f,
                variable=self.face_atual,
                command=self._atualizar,
                indicatoron=False,
            ).pack(side="left", padx=2)

        linha_textura = tk.Frame(pai)
        linha_textura.pack(fill="x", pady=(4, 0))
        self.lbl_textura = tk.Label(
            linha_textura, anchor="w", justify="left", wraplength=TAMANHO * ESCALA - 120
        )
        self.lbl_textura.pack(side="left", fill="x", expand=True)
        # só aparece em textura animada: o relevo é um só, o quadro é só para ver e pintar com a cor certa
        self.quadro_animacao = tk.Frame(linha_textura)
        tk.Label(self.quadro_animacao, text="Quadro:").pack(side="left")
        self.seletor_quadro = tk.Spinbox(
            self.quadro_animacao, from_=1, to=1, width=3, textvariable=self.quadro, command=self._atualizar
        )
        self.seletor_quadro.pack(side="left")
        self.lbl_quadros = tk.Label(self.quadro_animacao)
        self.lbl_quadros.pack(side="left")
        # só aparece quando há mais de um relevo para pintar (variação com model próprio, forma com relevo próprio)
        self.quadro_alvo = tk.Frame(pai)
        self.quadro_alvo.pack(fill="x")

    def _montar_forma(self, pai):
        secao = self._secao(pai, "Gerar")
        caixas = tk.Frame(secao)
        caixas.pack(fill="x")
        for n, (id_forma, forma) in enumerate(FORMAS.items()):
            tk.Checkbutton(
                caixas,
                text=forma.nome,
                variable=self.formas_marcadas[id_forma],
                command=lambda i=id_forma: self._trocar_formas(i),
            ).grid(row=n // 2, column=n % 2, sticky="w", padx=2)
        # só aparece quando há mais de uma parte marcada (ex.: cubo + slab de baixo e de cima)
        self.quadro_partes = tk.Frame(secao)
        self.quadro_partes.pack(fill="x", pady=(4, 0))
        self._remontar_partes()

    def _remontar_partes(self):
        for w in self.quadro_partes.winfo_children():
            w.destroy()
        partes = self._partes_marcadas()
        if len(partes) < 2:
            return
        tk.Label(self.quadro_partes, text="Prévia 3D e sombra:").pack(side="left")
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
        self._remontar_menu_ajuste()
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

    def _montar_tela(self, pai):
        tamanho_tela = TAMANHO * ESCALA
        self.canvas = tk.Canvas(
            pai,
            width=tamanho_tela,
            height=tamanho_tela,
            highlightthickness=0,
            bg="#222",
        )
        self.canvas.pack(pady=4)
        self.imagem_id = self.canvas.create_image(0, 0, anchor="nw")
        for i in range(1, TAMANHO):  # grade para facilitar a pintura
            self.canvas.create_line(
                i * ESCALA, 0, i * ESCALA, tamanho_tela, fill="#555", tags="grade"
            )
            self.canvas.create_line(
                0, i * ESCALA, tamanho_tela, i * ESCALA, fill="#555", tags="grade"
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
        tk.Scale(
            pai,
            from_=-RELEVO_MAX,
            to=RELEVO_MAX,
            resolution=PASSO_RELEVO,
            orient="horizontal",
            variable=self.nivel,
            label="Relevo em px: positivo sai da peça (vermelho), negativo entra (azul)",
        ).pack(fill="x")

    def _montar_ferramentas(self, pai):
        for valor, texto in [
            ("pincel", "Pincel (P)"),
            ("retangulo", "Retângulo (R)"),
            ("balde_cor", "Balde, mesma cor (B)"),
            ("balde_area", "Balde, área conectada (A)"),
            ("pipeta", "Pipeta, pega o relevo (I)"),
        ]:
            tk.Radiobutton(
                pai,
                text=texto,
                value=valor,
                variable=self.ferramenta,
                indicatoron=False,
            ).pack(fill="x", pady=1)
        linha = tk.Frame(pai)
        linha.pack(fill="x", pady=(4, 0))
        tk.Label(linha, text="Pincel (px):").pack(side="left")
        tk.OptionMenu(linha, self.tamanho_pincel, 1, 2, 3, 4).pack(side="left", padx=4)

    def _montar_valores(self, pai):
        grade = tk.Frame(pai)
        grade.pack()
        for n, valor in enumerate((-1.5, -1.0, -0.5, -0.25, 0.25, 0.5, 1.0, 1.5)):
            tk.Button(
                grade, text=f"{valor:+g}", width=5, command=lambda v=valor: self.nivel.set(v)
            ).grid(row=n // 4, column=n % 4, padx=2, pady=2)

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

        def alternar(evento, variavel):
            if isinstance(evento.widget, tk.Entry):
                return
            variavel.set(not variavel.get())
            self._atualizar()

        for tecla, valor in atalhos.items():
            for variante in {tecla, tecla.upper()}:  # minúscula e maiúscula (Caps Lock)
                self.raiz.bind_all(f"<Key-{variante}>", lambda e, v=valor: trocar(e, v))
        for tecla, variavel in (("h", self.ver_relevo), ("g", self.ver_grade)):  # vista
            for variante in {tecla, tecla.upper()}:
                self.raiz.bind_all(f"<Key-{variante}>", lambda e, v=variavel: alternar(e, v))

    # ----- ajuste de relevo por forma -----

    def _montar_ajuste(self, pai):
        """Na aba Ajuste: o relevo que cada forma recebe, sem mexer no pintado (que é do molde)."""
        secao = self._secao(pai, "Ajuste de relevo por forma")
        tk.Label(
            secao, anchor="w", justify="left", wraplength=340, fg="#666",
            text="O relevo pintado vale para todas as formas. Aqui você muda só o de uma delas "
            "(ex.: um botão mais raso que o cubo).",
        ).pack(fill="x")
        self.quadro_menu_ajuste = tk.Frame(secao)
        self.quadro_menu_ajuste.pack(fill="x", pady=(4, 0))
        self.lbl_aj_resumo = tk.Label(secao, anchor="w", justify="left", wraplength=340)
        self.lbl_aj_resumo.pack(fill="x")
        self._controles_ajuste = []

        def escala(rotulo, variavel, de, ate, passo, comando):
            controle = tk.Scale(
                secao, from_=de, to=ate, resolution=passo, orient="horizontal",
                variable=variavel, label=rotulo, command=comando,
            )
            controle.pack(fill="x")
            controle.bind("<ButtonPress-1>", self._comecou_ajuste, add="+")
            controle.bind("<ButtonRelease-1>", self._terminou_ajuste, add="+")
            self._controles_ajuste.append(controle)

        escala("Altura do relevo (%)", self.aj_escala, 0, 200, 5, self._ao_escala)
        escala(
            f"Teto do que sai, px ({RELEVO_MAX:g} = sem teto)", self.aj_fora, 0, RELEVO_MAX, PASSO_RELEVO,
            self._ao_fora,
        )
        escala(
            f"Teto do que entra, px ({RELEVO_MAX:g} = sem teto)", self.aj_dentro, 0, RELEVO_MAX, PASSO_RELEVO,
            self._ao_dentro,
        )
        faces = tk.LabelFrame(secao, text="Faces que recebem relevo", padx=4, pady=2)
        faces.pack(fill="x", pady=(4, 0))
        for n, f in enumerate(FACES):
            caixa = tk.Checkbutton(
                faces, text=NOMES_FACE[f], variable=self.aj_faces[f], command=self._ao_face
            )
            caixa.grid(row=n // 3, column=n % 3, sticky="w", padx=2)
            self._controles_ajuste.append(caixa)
        proprio = tk.Checkbutton(
            secao, text="Relevo só desta forma (pintar à parte)", variable=self.aj_proprio, command=self._ao_proprio
        )
        proprio.pack(anchor="w", pady=(4, 0))
        self._controles_ajuste.append(proprio)
        linha = tk.Frame(secao)
        linha.pack(fill="x", pady=(2, 0))
        for texto, comando in (
            ("Copiar relevo do molde", self._copiar_relevo_do_molde),
            ("Restaurar ajuste", self._restaurar_ajuste),
        ):
            botao = tk.Button(linha, text=texto, command=comando)
            botao.pack(side="left", padx=(0, 4))
            self._controles_ajuste.append(botao)
        self._nomes_menu_ajuste = None
        self._assinatura_ajuste = None
        self._remontar_menu_ajuste()

    def _remontar_menu_ajuste(self):
        """O menu das formas marcadas em "Gerar", que são as que se pode ajustar."""
        nomes = [f.nome for f in self._formas_marcadas()]
        if nomes and self.forma_ajuste.get() not in nomes:
            self.forma_ajuste.set(nomes[0])
        if not nomes:
            self.forma_ajuste.set("")
        if nomes == self._nomes_menu_ajuste:
            return
        self._nomes_menu_ajuste = nomes
        self._assinatura_ajuste = None
        for w in self.quadro_menu_ajuste.winfo_children():
            w.destroy()
        if not nomes:
            tk.Label(self.quadro_menu_ajuste, text='Marque uma forma em "Gerar" para ajustar.').pack(side="left")
            return
        tk.Label(self.quadro_menu_ajuste, text="Forma:").pack(side="left")
        tk.OptionMenu(
            self.quadro_menu_ajuste, self.forma_ajuste, *nomes, command=lambda _: self._atualizar()
        ).pack(side="left", padx=2)

    def _forma_do_ajuste(self):
        nome = self.forma_ajuste.get()
        return next((f for f in self._formas_marcadas() if f.nome == nome), None)

    def _atualizar_painel_ajuste(self):
        """Copia o ajuste da forma escolhida para os controles (só quando mudou)."""
        forma = self._forma_do_ajuste()
        ajuste = (self.ajustes.get(forma.id) or {}) if forma else {}
        assinatura = (
            forma.id if forma else None,
            tuple(sorted((k, repr(v)) for k, v in ajuste.items() if k != "relevo")),
            resumo_do_ajuste(ajuste),
        )
        if assinatura == self._assinatura_ajuste:
            return
        self._assinatura_ajuste = assinatura
        self._sincronizando = True
        try:
            self.aj_escala.set(round(ajuste.get("escala", 1.0) * 100))
            fora, dentro = ajuste.get("fora"), ajuste.get("dentro")
            self.aj_fora.set(RELEVO_MAX if fora is None else min(fora, RELEVO_MAX))
            self.aj_dentro.set(RELEVO_MAX if dentro is None else min(dentro, RELEVO_MAX))
            sem = faces_sem_relevo(ajuste)
            for f in FACES:
                self.aj_faces[f].set(f not in sem)
            self.aj_proprio.set(bool(ajuste.get("relevo")))
        finally:
            self._sincronizando = False
        estado = "normal" if forma else "disabled"
        for controle in self._controles_ajuste:
            controle.config(state=estado)
        if not forma:
            texto = ""
        else:
            texto = resumo_do_ajuste(ajuste)
            texto = f"Ajustes de {forma.nome}: {texto}" if texto else f"{forma.nome}: igual ao relevo do molde."
        self.lbl_aj_resumo.config(text=texto)

    def _comecou_ajuste(self, _evento=None):
        """Arrastar um controle muda o ajuste várias vezes: o desfazer guarda só o estado de antes."""
        self._arrastando_ajuste = True
        self._antes_do_ajuste = self._capturar()

    def _terminou_ajuste(self, _evento=None):
        self._arrastando_ajuste = False
        self._antes_do_ajuste = None

    def _mudar_ajuste(self, **campos):
        """Muda campos do ajuste da forma escolhida; o que volta ao padrão sai do dicionário."""
        forma = self._forma_do_ajuste()
        if forma is None or self._sincronizando:
            return
        atual = self.ajustes.get(forma.id, {})
        novo = {**atual, **campos}
        relevo = novo.pop("relevo", None)  # as grades não passam pela normalização: são as que se pintam
        try:
            limpo = normalizar_ajuste(novo)
        except ValueError:
            return
        if relevo:
            limpo["relevo"] = relevo
        if limpo == atual:
            return
        if self._arrastando_ajuste:
            if self._antes_do_ajuste is not None:
                self._empilhar(self._antes_do_ajuste)
                self._antes_do_ajuste = None
        else:
            self._salvar_estado()
        if limpo:
            self.ajustes[forma.id] = limpo
        else:
            self.ajustes.pop(forma.id, None)
        self._atualizar()

    def _mudou_pouco(self, novo, atual, passo):
        """Um controle de verdade anda pelo menos um passo; menos que meio passo é o controle
        repetindo o valor que a tela acabou de pôr nele (ex.: 0,33 de um arquivo vira 0,35)."""
        return abs(novo - atual) < passo / 2

    def _ao_escala(self, _valor=None):
        ajuste = self.ajustes.get(getattr(self._forma_do_ajuste(), "id", None)) or {}
        novo = self.aj_escala.get()
        if self._mudou_pouco(novo, ajuste.get("escala", 1.0) * 100, 5):
            return
        self._mudar_ajuste(escala=novo / 100)

    def _ao_teto(self, chave, variavel, _valor=None):
        ajuste = self.ajustes.get(getattr(self._forma_do_ajuste(), "id", None)) or {}
        atual = ajuste.get(chave)
        atual = RELEVO_MAX if atual is None else min(atual, RELEVO_MAX)
        novo = round(variavel.get(), 2)
        if self._mudou_pouco(novo, atual, PASSO_RELEVO):
            return
        self._mudar_ajuste(**{chave: None if novo >= RELEVO_MAX else novo})

    def _ao_fora(self, valor=None):
        self._ao_teto("fora", self.aj_fora, valor)

    def _ao_dentro(self, valor=None):
        self._ao_teto("dentro", self.aj_dentro, valor)

    def _ao_face(self):
        self._mudar_ajuste(faces_sem_relevo=[f for f in FACES if not self.aj_faces[f].get()])

    def _grades_do_molde(self):
        """Cópia do relevo do molde de cada textura usada: o ponto de partida do relevo da forma."""
        return {
            c: [linha[:] for linha in self.texturas[c]["relevo"]] for c in texturas_usadas(self.faces)
        }

    def _ao_proprio(self):
        forma = self._forma_do_ajuste()
        if forma is None:
            return
        if self.aj_proprio.get():
            self._mudar_ajuste(relevo=self._grades_do_molde())
            self.alvo_edicao = ("f", forma.id)  # já começa a pintar o relevo desta forma
            self.abas.select(0)  # e vai para a aba Pintar
            self.info.config(text=f'Pintando "{forma.nome} (só esta forma)". Para voltar ao molde, use "Editando:".')
        else:
            self._mudar_ajuste(relevo=None)
            self.info.config(text="Relevo próprio removido (Ctrl+Z desfaz).")
        self._atualizar()

    def _copiar_relevo_do_molde(self):
        forma = self._forma_do_ajuste()
        if forma is None or not (self.ajustes.get(forma.id) or {}).get("relevo"):
            self.info.config(text='Marque "Relevo só desta forma" antes de copiar o relevo do molde.')
            return
        self._salvar_estado()
        self.ajustes[forma.id]["relevo"] = self._grades_do_molde()
        self._atualizar()

    def _restaurar_ajuste(self):
        forma = self._forma_do_ajuste()
        if forma is None or forma.id not in self.ajustes:
            return
        self._salvar_estado()
        del self.ajustes[forma.id]
        self._atualizar()

    def _ajuste_em_edicao(self):
        """O ajuste cujo relevo próprio está sendo pintado, ou None."""
        alvo = self.alvo_edicao
        if alvo is None or alvo[0] != "f":
            return None
        ajuste = self.ajustes.get(alvo[1])
        return ajuste if ajuste and ajuste.get("relevo") else None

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
        A variação com model próprio tem arte independente da base. O relevo próprio de uma forma
        não mexe em textura nenhuma."""
        if self._ajuste_em_edicao() is not None:
            return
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
        for forma in self._formas_marcadas():  # o relevo próprio de uma forma (aba Ajuste)
            if (self.ajustes.get(forma.id) or {}).get("relevo"):
                alvos.append((f"{forma.nome} (só esta forma)", ("f", forma.id)))
        return alvos

    def _variacao_em_edicao(self):
        """A variação que está sendo pintada, ou None (a base, ou um alvo que não existe mais)."""
        alvo = self.alvo_edicao
        if alvo is None or alvo[0] != "p":
            return None
        try:
            variacao = self.variacoes_principal[alvo[1]]
        except IndexError:
            return None
        return variacao if variacao.get("relevo") else None

    def _remontar_alvo(self):
        """Menu "Editando:", que só existe quando alguma variação tem relevo próprio."""
        alvos = self._alvos_de_edicao()
        if self.alvo_edicao not in [a for _, a in alvos]:  # a variação ou a forma deixou de existir
            self.alvo_edicao = None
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
        if self.alvo_edicao and self.alvo_edicao[0] == "f":  # a prévia mostra a forma que se está pintando
            self.forma_ajuste.set(next(f.nome for f in self._formas_marcadas() if f.id == self.alvo_edicao[1]))
            self.parte_previa.set(next(p.nome for f, p in self._partes_marcadas() if f.id == self.alvo_edicao[1]))
        self._atualizar()

    # ----- acesso à textura atual -----

    def _textura_atual(self):
        chave = self.faces[self.face_atual.get()]
        ajuste = self._ajuste_em_edicao()
        if ajuste is not None:
            if chave not in ajuste["relevo"]:  # textura que entrou depois: começa com o relevo do molde
                ajuste["relevo"][chave] = [linha[:] for linha in self.texturas[chave]["relevo"]]
            return VistaDoAjuste(ajuste["relevo"], chave, self.texturas[chave])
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
            "ajustes": copiar_ajustes(self.ajustes),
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
        self.ajustes = estado["ajustes"]
        self._pendente = None
        self._atualizar()

    # ----- tela -----

    def _desenhar_cortes(self):
        """Linha amarela onde a forma divide a textura lateral (ex.: o meio, no slab)."""
        self.canvas.delete("corte")
        if not self.ver_cortes.get() or self.face_atual.get() not in LADOS:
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
        editando = f"Editando: {self.alvo_rotulo.get()}   |   " if self.alvo_edicao is not None else ""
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
        imagem = self._imagem_da_tela(textura)
        self.foto = ImageTk.PhotoImage(imagem.resize((TAMANHO * ESCALA, TAMANHO * ESCALA), Image.NEAREST))
        self.canvas.itemconfig(self.imagem_id, image=self.foto)
        self.canvas.itemconfigure("grade", state="normal" if self.ver_grade.get() else "hidden")
        self._desenhar_valores(textura["relevo"])
        self._atualizar_painel_ajuste()
        if self._janela_mosaico is not None:
            if self._janela_mosaico.existe():
                self._janela_mosaico.atualizar()
            else:
                self._janela_mosaico = None

    def _imagem_da_tela(self, textura):
        """A textura e o relevo como a vista pede (aba Vista): só muda o que se vê, não o relevo."""
        if self.esconder.get():
            base = Image.new("RGBA", (TAMANHO, TAMANHO), (200, 200, 200, 255))
        else:
            base = self._quadro_em_exibicao(textura["imagem"])
            brilho = self.brilho_textura.get()
            if brilho < 100:  # escurece só as cores: o alfa da textura fica como está
                r, g, b, a = base.split()
                rgb = ImageEnhance.Brightness(Image.merge("RGB", (r, g, b))).enhance(brilho / 100)
                base = Image.merge("RGBA", (*rgb.split(), a))
        if self.ver_sombra.get():
            sombra = self._sombra_do_que_nao_e_usado()
            if sombra is not None:
                base = Image.alpha_composite(base, sombra)
        if not self.ver_relevo.get():
            return base
        camada = camada_do_relevo(filtrar_relevo(textura["relevo"], self.ver_sinal.get()), RELEVO_MAX)
        opacidade = self.opacidade_relevo.get()
        if opacidade < 100:
            camada.putalpha(camada.getchannel("A").point(lambda v: v * opacidade // 100))
        return Image.alpha_composite(base, camada)

    def _desenhar_valores(self, relevo):
        """O valor de cada pixel com relevo, escrito em cima dele (aba Vista)."""
        self.canvas.delete("valor")
        if not self.ver_valores.get():
            return
        grade = filtrar_relevo(relevo, self.ver_sinal.get())
        for z in range(TAMANHO):
            for x in range(TAMANHO):
                h = grade[z][x]
                if h:
                    self.canvas.create_text(
                        x * ESCALA + ESCALA // 2, z * ESCALA + ESCALA // 2, text=f"{h:+g}",
                        fill="white", font=("TkDefaultFont", 7), tags="valor",
                    )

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
        ajuste = self.ajustes.get(forma.id) or {}
        # uma variação com model próprio (v2, v3...) não usa o relevo próprio da forma, mas usa o resto
        texturas = aplicar_ajuste(
            self._texturas_da_edicao(), ajuste, com_relevo_proprio=self._variacao_em_edicao() is None
        )
        return gerar_modelo(self.faces, texturas, parte, forma.parent, sem_relevo=faces_sem_relevo(ajuste))

    def _andamento(self, feitas, total, nome):
        self.info.config(text=f"Gerando {feitas}/{total}: {nome}...")
        self.raiz.update_idletasks()

    def _previa(self):
        partes = self._partes_marcadas()
        if not partes:
            messagebox.showwarning("Sem formas", 'Marque pelo menos uma forma em "Gerar".')
            return
        faces, texturas = self.faces, self._texturas_da_edicao()
        modelos = gerar_templates(
            faces, texturas, partes, progresso=self._andamento, ajustes=self.ajustes,
            relevo_da_forma=self._variacao_em_edicao() is None,
        )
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
                for ajuste in self.ajustes.values():  # e o relevo próprio das formas também
                    relevo = ajuste.get("relevo")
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
                ajustes=self.ajustes,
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
        self.ajustes = p["ajustes"]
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
        proprios = (g for a in self.ajustes.values() for g in (a.get("relevo") or {}).values())
        if not any(tem_relevo(self.texturas[c]["relevo"]) for c in usados) and not any(
            tem_relevo(g) for g in proprios
        ):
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
                ajustes=self.ajustes,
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
