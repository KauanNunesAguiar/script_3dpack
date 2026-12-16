"""Monta o editor com um tkinter falso (tests/tk_falso.py) e usa a interface sem abrir janela.
Pega erros de montagem (opção que o widget não tem, pack misturado com grid, nome que não existe)
e de lógica da interface: abas, vista, ajuste de relevo por forma, desfazer, gerar, importar, 3D.
Não vê a aparência: para isso, test_interface.py com o Tk de verdade.
Rode: python tests/test_interface_falsa.py"""

import json
import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)

import tk_falso

tk = tk_falso.instalar()


class Evento:
    def __init__(self, x, z, escala):
        self.x, self.y = x * escala + 1, z * escala + 1


def todos(widget):
    for filho in widget.filhos:
        if not filho.destruido:
            yield filho
            yield from todos(filho)


def achar(raiz, classe, **opcoes):
    """Os widgets da classe cujas opções batem (ex.: text="Botão")."""
    return [
        w for w in todos(raiz)
        if w._classe == classe and all(w._opcoes.get(k) == v for k, v in opcoes.items())
    ]


def um(raiz, classe, **opcoes):
    achados = achar(raiz, classe, **opcoes)
    assert len(achados) == 1, f"esperava 1 {classe} {opcoes}, achei {len(achados)}"
    return achados[0]


def volume_do_relevo(modelo):
    """O volume (px³) dos elementos que não são da base: o relevo que sai da peça."""
    total = 0.0
    for el in modelo["elements"]:
        if not el["name"].startswith("base"):
            dx, dy, dz = (el["to"][i] - el["from"][i] for i in range(3))
            total += dx * dy * dz
    return total


def main():
    import ui.editor as ed
    from formas.registro import FORMAS
    from nucleo.minecraft import FACES
    from nucleo.grade import tem_relevo
    from ui.constantes import ESCALA, RELEVO_MAX
    from ui.visualizador import JanelaVisualizacao, renderizar

    erros = []
    avisos = []
    ed.messagebox = type("M", (), {
        "showinfo": staticmethod(lambda t, m, **k: avisos.append((t, m))),
        "showwarning": staticmethod(lambda t, m, **k: avisos.append((t, m))),
        "showerror": staticmethod(lambda t, m, **k: avisos.append((t, m))),
        "askyesno": staticmethod(lambda t, m, **k: False),
    })

    raiz = tk.Tk()
    e = ed.Editor(raiz)

    # ----- layout: abas, uma caixa por forma, nenhuma opção inválida (o tk falso levanta)
    if len(e.abas.tabs()) != 6:
        erros.append(f"esperava 6 abas, tem {len(e.abas.tabs())}")
    for id_forma, forma in FORMAS.items():
        if len(achar(raiz, "Checkbutton", text=forma.nome)) != 1:
            erros.append(f"falta a caixa da forma {forma.nome}")
    for texto in ("Mostrar o relevo (H)", "Grade dos pixels (G)", "Linhas amarelas de corte"):
        um(raiz, "Checkbutton", text=texto)
    um(raiz, "Scale", label="Altura do relevo (%)")

    # ----- vista: nada disso mexe no relevo
    e.nivel.set(0.5)
    e.face_atual.set("up")
    e.ferramenta.set("pincel")
    e._pressionou(Evento(3, 3, ESCALA), 0.5)
    e._soltou(Evento(3, 3, ESCALA))
    e._pressionou(Evento(4, 3, ESCALA), -0.75)
    e._soltou(Evento(4, 3, ESCALA))
    relevo = e._relevo_atual()
    if relevo[3][3] != 0.5 or relevo[3][4] != -0.75:
        erros.append(f"pintura: {relevo[3][2:6]}")
    copia = [linha[:] for linha in relevo]

    e.ver_valores.set(True)
    e._atualizar()
    textos = e.canvas.find_withtag("valor")
    if len(textos) != 2:
        erros.append(f"valores na tela: esperava 2, tem {len(textos)}")
    e.ver_sinal.set("fora")
    e._atualizar()
    if len(e.canvas.find_withtag("valor")) != 1:
        erros.append("'só o que sai' deveria mostrar 1 valor")
    e.ver_sinal.set("dentro")
    e._atualizar()
    if len(e.canvas.find_withtag("valor")) != 1:
        erros.append("'só o que entra' deveria mostrar 1 valor")
    e.ver_sinal.set("tudo")
    e.ver_valores.set(False)
    e._atualizar()
    if e.canvas.find_withtag("valor"):
        erros.append("os valores deveriam sumir")
    e.ver_grade.set(False)
    e._atualizar()
    grade_itens = [e.canvas.itens[i] for i in e.canvas.find_withtag("grade")]
    if not grade_itens or any(it["opcoes"].get("state") != "hidden" for it in grade_itens):
        erros.append("a grade deveria ficar escondida")
    e.ver_grade.set(True)
    for var in (e.ver_relevo, e.ver_sombra, e.ver_cortes, e.esconder):
        var.set(not var.get())
        e._atualizar()
        var.set(not var.get())
    e.opacidade_relevo.set(30)
    e.brilho_textura.set(40)
    e.ver_relevo.set(True)
    e._atualizar()
    # a imagem de verdade: sem relevo é diferente de com relevo, e a opacidade mexe só na camada
    e.opacidade_relevo.set(100)
    e.brilho_textura.set(100)
    com = e._imagem_da_tela(e._textura_atual())
    e.ver_relevo.set(False)
    sem = e._imagem_da_tela(e._textura_atual())
    e.ver_relevo.set(True)
    if com.tobytes() == sem.tobytes():
        erros.append("ocultar o relevo não mudou a imagem")
    e.ver_sinal.set("dentro")
    so_dentro = e._imagem_da_tela(e._textura_atual())
    e.ver_sinal.set("tudo")
    if so_dentro.getpixel((3, 3)) != sem.getpixel((3, 3)):
        erros.append("'só o que entra' deveria esconder o relevo que sai")
    e.brilho_textura.set(50)
    escura = e._imagem_da_tela(e._textura_atual())
    e.brilho_textura.set(100)
    if escura.getpixel((0, 0))[3] != sem.getpixel((0, 0))[3] or escura.getpixel((0, 0))[0] >= sem.getpixel((0, 0))[0]:
        erros.append("o brilho deveria escurecer as cores e manter o alfa")
    if e._relevo_atual() != copia:
        erros.append("a vista não pode mexer no relevo")
    # ----- ajuste por forma: o botão com o relevo mais baixo
    e.formas_marcadas["cubo"].set(False)
    e.formas_marcadas["botao"].set(True)
    e._trocar_formas("botao")
    botao = FORMAS["botao"]
    if e.forma_ajuste.get() != botao.nome:
        erros.append(f"a forma do ajuste deveria ser o botão: {e.forma_ajuste.get()!r}")
    parte = next(p for p in botao.partes if p.volume)

    def altura(forma=botao, parte=parte):
        return volume_do_relevo(e._modelo_da_parte(forma, parte))

    e.nivel.set(1.0)
    e.face_atual.set("up")
    e._atualizar()
    e._preencher()  # relevo em todos os pixels: a textura é a mesma em todas as faces
    e.nivel.set(0.5)
    nivel_cheio = altura()
    if nivel_cheio <= 0:
        erros.append("o botão com relevo deveria ter elementos de relevo")
    # (a parte escolhida na prévia é a que o painel de ajuste usa: o botão tem várias partes)
    e._atualizar()
    escala = um(raiz, "Scale", label="Altura do relevo (%)")
    escala.set(50)  # arrasta: o tk falso chama o command como o de verdade
    if e.ajustes.get("botao", {}).get("escala") != 0.5:
        erros.append(f"escala 50%: {e.ajustes}")
    if len(e.historico) < 1:
        erros.append("mudar o ajuste deveria entrar no desfazer")
    e.desfazer()
    if "botao" in e.ajustes:
        erros.append("desfazer deveria remover o ajuste")
    if e.aj_escala.get() != 100:
        erros.append(f"os controles deveriam voltar a 100%: {e.aj_escala.get()}")

    # arrastar muda várias vezes e conta como uma ação só no desfazer
    n0 = len(e.historico)
    e._comecou_ajuste()
    for v in (90, 80, 70, 60):
        e.aj_escala.set(v)
        e._ao_escala()
    e._terminou_ajuste()
    if len(e.historico) != n0 + 1:
        erros.append(f"arrastar deveria guardar 1 estado, guardou {len(e.historico) - n0}")
    if e.ajustes["botao"]["escala"] != 0.6:
        erros.append(f"escala 60%: {e.ajustes['botao']}")
    # o controle repetindo o valor (0,33 vira 0,35) não pode mexer no ajuste
    e.ajustes["botao"]["fora"] = 0.33
    antes = dict(e.ajustes["botao"])
    e.aj_fora.set(0.35)
    e._ao_fora()
    if e.ajustes["botao"] != antes:
        erros.append("o valor repetido pelo controle não deveria mudar o ajuste")
    e.desfazer()

    # teto, faces
    e.aj_fora.set(0.25)
    e._ao_fora()
    if e.ajustes["botao"].get("fora") != 0.25:
        erros.append(f"teto: {e.ajustes}")
    e.aj_fora.set(RELEVO_MAX)
    e._ao_fora()
    if e.ajustes.get("botao", {}).get("fora") is not None:
        erros.append("teto no máximo deveria ser sem teto")
    e.aj_faces["north"].set(False)
    e._ao_face()
    if e.ajustes["botao"].get("faces_sem_relevo") != ["north"]:
        erros.append(f"faces: {e.ajustes}")
    e._restaurar_ajuste()
    if "botao" in e.ajustes:
        erros.append("restaurar deveria limpar o ajuste")
    e.desfazer()  # volta ao ajuste das faces
    if "botao" not in e.ajustes:
        erros.append("desfazer o restaurar")
    e._restaurar_ajuste()

    # o relevo da forma muda o model do botão, e o do cubo não
    e.formas_marcadas["cubo"].set(True)
    e._trocar_formas("cubo")
    cubo = FORMAS["cubo"]
    e.forma_ajuste.set(botao.nome)
    e._atualizar()
    base_botao = altura()
    e.aj_escala.set(50)
    e._ao_escala()
    meio = altura()
    if not meio < base_botao or e.ajustes.get("cubo"):
        erros.append(f"a escala deveria baixar só o botão: {base_botao} -> {meio}")
    cubo_depois = volume_do_relevo(e._modelo_da_parte(cubo, cubo.partes[0]))
    e.desfazer()
    if cubo_depois != volume_do_relevo(e._modelo_da_parte(cubo, cubo.partes[0])):
        erros.append("o cubo não pode mudar com o ajuste do botão")

    # ----- relevo só desta forma: pinta à parte, e o do molde não muda
    molde_antes = [linha[:] for linha in e.texturas[e.faces["up"]]["relevo"]]
    e.formas_marcadas["cubo"].set(False)
    e._trocar_formas("cubo")
    e.forma_ajuste.set(botao.nome)
    e._atualizar()
    e.aj_proprio.set(True)
    e._ao_proprio()
    if e.alvo_edicao != ("f", "botao"):
        erros.append(f"deveria estar pintando o relevo do botão: {e.alvo_edicao}")
    if "(só esta forma)" not in e.alvo_rotulo.get():
        erros.append(f"o menu 'Editando:' deveria mostrar a forma: {e.alvo_rotulo.get()!r}")
    if not achar(e.quadro_alvo, "Button"):
        erros.append("o menu 'Editando:' deveria aparecer")
    e.face_atual.set("up")
    e.ferramenta.set("pincel")
    e._pressionou(Evento(8, 8, ESCALA), 1.0)
    e._soltou(Evento(8, 8, ESCALA))
    proprio = e.ajustes["botao"]["relevo"][e.faces["up"]]
    if proprio[8][8] != 1.0:
        erros.append("a pintura deveria ir para o relevo da forma")
    if e.texturas[e.faces["up"]]["relevo"] != molde_antes:
        erros.append("o relevo do molde não pode mudar ao pintar o da forma")
    e._espelhar(True)  # só o relevo da forma gira; a textura do molde fica
    if e.ajustes["botao"]["relevo"][e.faces["up"]][8][7] != 1.0:
        erros.append("espelhar deveria valer para o relevo da forma")
    e._limpar()
    if tem_relevo(e.ajustes["botao"]["relevo"][e.faces["up"]]):
        erros.append("limpar deveria zerar o relevo da forma")
    e.desfazer()
    if e.ajustes["botao"]["relevo"][e.faces["up"]][8][7] != 1.0:
        erros.append("desfazer o limpar deveria trazer o relevo da forma de volta")
    e._girar()
    e._deslocar(1, 0)
    e.nivel.set(0.25)
    e._preencher()
    e._inverter()
    if e.ajustes["botao"]["relevo"][e.faces["up"]][0][0] != -0.25:
        erros.append("preencher e inverter deveriam valer para o relevo da forma")
    for _ in range(4):
        e.desfazer()
    if e.ajustes["botao"]["relevo"][e.faces["up"]][8][7] != 1.0:
        erros.append("desfazer 4 vezes deveria voltar ao relevo espelhado")
    if e.texturas[e.faces["up"]]["relevo"] != molde_antes:
        erros.append("nada disso podia mexer no relevo do molde")
    # voltar para o molde pelo menu
    e._escolher_alvo("Base (relevo do molde)")
    if e.alvo_edicao is not None:
        erros.append("deveria voltar a pintar o molde")
    e._pressionou(Evento(1, 1, ESCALA), 0.5)
    e._soltou(Evento(1, 1, ESCALA))
    if e.texturas[e.faces["up"]]["relevo"][1][1] != 0.5:
        erros.append("deveria pintar o molde de novo")
    if e.ajustes["botao"]["relevo"][e.faces["up"]][1][1] == 0.5:
        erros.append("pintar o molde não pode mexer no relevo da forma")
    e._escolher_alvo("Botão (só esta forma)")
    # copiar do molde e tirar o relevo próprio
    e._copiar_relevo_do_molde()
    if e.ajustes["botao"]["relevo"][e.faces["up"]][1][1] != 0.5:
        erros.append("copiar do molde deveria trazer o relevo do molde")
    e.aj_proprio.set(False)
    e._ao_proprio()
    if "botao" in e.ajustes or e.alvo_edicao is not None:
        erros.append("sem relevo próprio e sem outro ajuste, o ajuste some e a edição volta ao molde")
    e.desfazer()
    if not (e.ajustes.get("botao") or {}).get("relevo"):
        erros.append("desfazer deveria trazer o relevo próprio de volta")
    e._atualizar()

    # ----- prévia de elementos e 3D usam o ajuste
    e.formas_marcadas["cubo"].set(True)
    e._trocar_formas("cubo")
    e._previa()
    if not avisos or avisos[-1][0] != "Prévia de elementos":
        erros.append(f"a prévia de elementos não abriu: {avisos[-1:]}")
    modelo, imagens = e._obter_modelo_3d()
    janela = JanelaVisualizacao(raiz, lambda: (modelo, imagens))
    cheio = renderizar(modelo, imagens, 0).tobytes()
    base = renderizar(modelo, imagens, 0, so_base=True).tobytes()
    linhas = renderizar(modelo, imagens, 0, contorno=True).tobytes()
    if len({cheio, base, linhas}) != 3 and any(el["name"].startswith("base") is False for el in modelo["elements"]):
        erros.append("'só a base' e 'contorno' deveriam mudar a imagem")
    janela.so_base.set(True)
    janela.atualizar()
    janela.contorno.set(True)
    janela.atualizar()
    janela.girar(1)

    # ----- gerar com o ajuste, guardar no projeto e importar de volta
    with tempfile.TemporaryDirectory() as tmp:
        pack = Path(tmp) / "pack"
        bases = pack / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        for b in ("block", "slab", "stairs"):
            (bases / f"{b}.json").write_text("{}")
        e.raiz_pack = pack
        e.formas_marcadas["cubo"].set(False)
        e._trocar_formas("cubo")
        e.nome.set("teste_botao")
        e.molde.set("teste")
        e.forma_ajuste.set(botao.nome)
        e._atualizar()
        e.aj_escala.set(50)
        e._ao_escala()
        e.gerar()
        if not avisos or avisos[-1][0] != "Pronto":
            erros.append(f"gerar não terminou: {avisos[-1:]}")
        elif "Ajustes de relevo" not in avisos[-1][1]:
            erros.append("o resumo do gerar deveria citar os ajustes")
        dados = list((pack / "scripts" / "models").glob("teste_botao.json"))
        if not dados:
            erros.append("o projeto não foi guardado")
        else:
            conteudo = json.loads(dados[0].read_text(encoding="utf-8"))
            if conteudo.get("versao") != 7 or not conteudo.get("ajustes"):
                erros.append(f"o projeto deveria ter versão 7 e ajustes: {list(conteudo)}")
            esperado = e.ajustes
            e.ajustes = {}
            ed.filedialog = type("F", (), {"askopenfilename": staticmethod(lambda **k: str(dados[0]))})
            e.importar_json()
            if e.ajustes.get("botao", {}).get("escala") != esperado["botao"]["escala"]:
                erros.append(f"importar deveria trazer o ajuste: {e.ajustes}")
            if e.forma_ajuste.get() != botao.nome:
                erros.append("depois de importar, o menu do ajuste deveria estar na forma marcada")
        # sem nenhum relevo pintado, mas com relevo próprio: gera
        e.ajustes = {}
        e.desfazer()

    # ----- sem forma marcada o painel fica desligado
    for id_forma, var in e.formas_marcadas.items():
        var.set(False)
    e._trocar_formas()
    if e.forma_ajuste.get() != "":
        erros.append("sem forma marcada, o ajuste não tem forma")
    if any(c._opcoes.get("state") != "disabled" for c in e._controles_ajuste):
        erros.append("sem forma marcada, os controles do ajuste ficam desligados")

    if erros:
        print("FALHOU:")
        for erro in erros:
            print("  -", erro)
        return 1
    print("OK: interface falsa (abas, vista, ajuste por forma, desfazer, 3D, gerar e importar).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
