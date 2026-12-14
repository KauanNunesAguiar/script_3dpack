"""Abre o editor de verdade (tkinter) e usa as funções novas com as caixas de diálogo trocadas
por respostas prontas: texturas de uma vez, pincel maior, deslocar, bisel, ruído, mosaico,
mapa de alturas em PNG, manter o relevo, molde sugerido, gerar e regerar projetos.
Precisa de tela: em Linux sem ambiente gráfico, rode com `xvfb-run python tests/test_interface.py`.
Sem tkinter ou sem tela, o teste é pulado.
Rode: python tests/test_interface.py"""

import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

try:
    import tkinter as tk
except ImportError:
    print("PULADO: este Python não tem tkinter.")
    sys.exit(0)

from PIL import Image

from nucleo.minecraft import FACES, LADOS


class Evento:
    def __init__(self, x, z, escala):
        self.x, self.y = x * escala + 1, z * escala + 1


def main():
    try:
        raiz = tk.Tk()
    except tk.TclError as erro:
        print(f"PULADO: sem tela ({erro}).")
        return 0
    raiz.withdraw()

    import ui.editor as ed
    from ui.constantes import ESCALA

    erros = []
    avisos_na_tela = []
    respostas = {"png": [], "faces": [], "salvar": None, "abrir": None, "float": 0.25, "int": 20, "regerar": None, "blocos": None}

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def png(nome, cor):
            caminho = tmp / f"{nome}.png"
            Image.new("RGBA", (16, 16), cor).save(caminho)
            return str(caminho)

        # o pack de teste, com os parents que o escritor confere
        pack = tmp / "pack"
        bases = pack / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        for b in ("block", "slab", "stairs"):
            (bases / f"{b}.json").write_text("{}")

        # as caixas de diálogo respondem o que o teste mandar
        ed.messagebox = type("M", (), {
            "showinfo": staticmethod(lambda t, m, **k: avisos_na_tela.append((t, m))),
            "showwarning": staticmethod(lambda t, m, **k: avisos_na_tela.append((t, m))),
            "showerror": staticmethod(lambda t, m, **k: avisos_na_tela.append((t, m))),
            "askyesno": staticmethod(lambda t, m, **k: False),
        })
        ed.filedialog = type("F", (), {
            "asksaveasfilename": staticmethod(lambda **k: respostas["salvar"]),
            "askopenfilename": staticmethod(lambda **k: respostas["abrir"]),
        })
        ed.simpledialog = type("S", (), {
            "askfloat": staticmethod(lambda *a, **k: respostas["float"]),
            "askinteger": staticmethod(lambda *a, **k: respostas["int"]),
        })
        ed.escolher_faces = lambda *a, **k: respostas["faces"]
        ed.janela_regerar = lambda pai, projetos: respostas["regerar"](projetos)
        ed.janela_blocos = lambda *a, **k: respostas["blocos"].append(a) or None

        e = ed.Editor(raiz)
        e.raiz_pack = pack
        e.canvas.update_idletasks()

        def pedir(*caminhos):
            fila = list(caminhos)
            e._pedir_png = lambda titulo: fila.pop(0) if fila else ""

        # ----- lado + ponta (pilar), com o PNG irmão achado sozinho
        lado, ponta = png("oak_log", (120, 80, 40, 255)), png("oak_log_top", (200, 160, 90, 255))
        pedir(lado)
        e.abrir_lado_ponta()
        chaves = {f: e.faces[f] for f in FACES}
        if len({chaves[f] for f in LADOS}) != 1 or chaves["up"] != chaves["down"] or chaves["up"] == chaves["north"]:
            erros.append(f"lado + ponta: faces {chaves}")
        if e.texturas[chaves["north"]]["nome"] != "oak_log" or e.texturas[chaves["up"]]["nome"] != "oak_log_top":
            erros.append("lado + ponta: nomes das texturas")
        if not e.formas_marcadas["pilar"].get() or e.formas_marcadas["cubo"].get():
            erros.append("lado + ponta deveria marcar o pilar e desmarcar o cubo")
        if e.nome.get() != "oak_log":
            erros.append(f"o nome deveria vir do arquivo: {e.nome.get()!r}")
        if "log" not in e.btn_molde.cget("text") or not e.btn_molde.winfo_manager():
            erros.append("a sugestão de molde deveria aparecer")
        e._usar_molde_sugerido()
        if e.molde.get() != "log" or e.btn_molde.winfo_manager():
            erros.append("usar o molde sugerido")
        # sem a irmã ao lado, o programa pergunta
        sozinho = png("solto", (1, 1, 1, 255))
        ponta_solta = png("qualquer_coisa", (9, 9, 9, 255))
        pedir(sozinho, ponta_solta)
        e.abrir_lado_ponta()
        if e.texturas[e.faces["up"]]["nome"] != "qualquer_coisa":
            erros.append("sem irmã: deveria usar a ponta escolhida")
        e.desfazer()
        if e.texturas[e.faces["up"]]["nome"] != "oak_log_top":
            erros.append("desfazer não voltou ao lado + ponta anterior")

        # ----- pincel maior
        e.face_atual.set("up")
        e.ferramenta.set("pincel")
        e.tamanho_pincel.set(2)
        e.nivel.set(0.5)
        e._pressionou(Evento(5, 5, ESCALA), 0.5)
        e._soltou(Evento(5, 5, ESCALA))
        relevo = e.texturas[e.faces["up"]]["relevo"]
        pintados = sorted((x, z) for z in range(16) for x in range(16) if relevo[z][x] == 0.5)
        if pintados != [(4, 4), (4, 5), (5, 4), (5, 5)] and pintados != [(5, 5), (5, 6), (6, 5), (6, 6)]:
            erros.append(f"pincel 2x2: {pintados}")
        e.tamanho_pincel.set(1)

        # ----- deslocar: relevo e imagem andam juntos, e o desfazer volta
        antes = [linha[:] for linha in relevo]
        e._deslocar(1, 0)
        novo = e.texturas[e.faces["up"]]["relevo"]
        if novo != [[linha[(x - 1) % 16] for x in range(16)] for linha in antes]:
            erros.append("deslocar (1, 0)")
        e.desfazer()
        if e.texturas[e.faces["up"]]["relevo"] != antes:
            erros.append("desfazer o deslocar")

        # ----- bisel e ruído: mudam o relevo, e o desfazer volta
        for x in range(8, 12):
            for z in range(8, 12):
                e.texturas[e.faces["up"]]["relevo"][z][x] = 1.0
        base = [linha[:] for linha in e.texturas[e.faces["up"]]["relevo"]]
        respostas["float"] = 0.25
        e._biselar()
        if e.texturas[e.faces["up"]]["relevo"][8][8] != 0.75 or e.texturas[e.faces["up"]]["relevo"][9][9] != 1.0:
            erros.append("bisel pela interface")
        e.desfazer()
        if e.texturas[e.faces["up"]]["relevo"] != base:
            erros.append("desfazer o bisel")
        e.nivel.set(-0.5)
        respostas["int"] = 30
        e._ruido()
        if sum(1 for linha in e.texturas[e.faces["up"]]["relevo"] for h in linha if h == -0.5) < 20:
            erros.append("ruído pela interface")
        e.desfazer()
        if e.texturas[e.faces["up"]]["relevo"] != base:
            erros.append("desfazer o ruído")

        # ----- mosaico: abre, acompanha a pintura e fecha sem erro
        e._abrir_mosaico()
        janela = e._janela_mosaico
        if janela is None or not janela.existe():
            erros.append("o mosaico não abriu")
        else:
            foto_antes = janela.tela.cget("image")
            e.texturas[e.faces["up"]]["relevo"][0][0] = 1.5
            e._atualizar()
            if janela.tela.cget("image") == foto_antes:
                erros.append("o mosaico deveria atualizar quando o relevo muda")
            e._abrir_mosaico()  # não abre duas
            janela.repeticoes.set(4)
            janela.atualizar()
            janela.janela.destroy()
            e._atualizar()
            if e._janela_mosaico is not None:
                erros.append("o editor deveria esquecer o mosaico fechado")
            e.texturas[e.faces["up"]]["relevo"][0][0] = 0.0

        # ----- mapa de alturas em PNG: sai e volta igual
        alvo = tmp / "mapa.png"
        respostas["salvar"] = str(alvo)
        e.exportar_relevo()
        if not alvo.exists() or Image.open(alvo).mode != "L":
            erros.append("exportar relevo")
        relevo_antes = [linha[:] for linha in e.texturas[e.faces["up"]]["relevo"]]
        e._limpar()
        respostas["abrir"] = str(alvo)
        e.importar_relevo()
        if e.texturas[e.faces["up"]]["relevo"] != relevo_antes:
            erros.append("importar o mapa de alturas não devolveu o relevo")
        respostas["abrir"] = png("grande", (0, 0, 0, 255))
        Image.new("RGBA", (32, 32)).save(respostas["abrir"])
        avisos_na_tela.clear()
        e.importar_relevo()
        if not avisos_na_tela or e.texturas[e.faces["up"]]["relevo"] != relevo_antes:
            erros.append("mapa de 32x32 deveria dar erro sem mexer no relevo")

        # ----- manter o relevo ao trocar a textura (e não manter)
        e.face_atual.set("north")
        e.texturas[e.faces["north"]]["relevo"][3][3] = 1.0
        outra = png("oak_log_nova", (10, 20, 30, 255))
        respostas["abrir"] = None
        pedir(outra)
        respostas["faces"] = list(LADOS)
        e.abrir()
        nova = e.texturas[e.faces["north"]]
        if nova["nome"] != "oak_log_nova" or nova["relevo"][3][3] != 1.0:
            erros.append("a textura nova deveria herdar o relevo")
        nova["relevo"][3][3] = 0.25
        if e.texturas[outra]["relevo"][3][3] != 0.25:
            erros.append("(teste) alteração não chegou")
        e.manter_relevo.set(False)
        outra2 = png("oak_log_outra", (30, 20, 10, 255))
        pedir(outra2)
        e.abrir()
        if any(h != 0 for linha in e.texturas[e.faces["north"]]["relevo"] for h in linha):
            erros.append("sem 'manter relevo' a textura nova deveria começar vazia")
        e.manter_relevo.set(True)

        # ----- topo, lado e baixo (a de baixo falta: usa a de cima)
        grass = png("grass_block_side", (0, 90, 0, 255))
        png("grass_block_top", (0, 200, 0, 255))
        pedir(grass, "")  # o lado; a de baixo não existe e o usuário cancela
        e.abrir_topo_lado_baixo()
        if e.texturas[e.faces["up"]]["nome"] != "grass_block_top" or e.faces["down"] != e.faces["up"]:
            erros.append("topo/lado/baixo sem a de baixo")
        if e.texturas[e.faces["north"]]["nome"] != "grass_block_side":
            erros.append("topo/lado/baixo: o lado")
        png("grass_block_bottom", (90, 60, 30, 255))
        pedir(grass)
        e.abrir_topo_lado_baixo()
        if e.texturas[e.faces["down"]]["nome"] != "grass_block_bottom" or e.faces["down"] == e.faces["up"]:
            erros.append("topo/lado/baixo com a de baixo achada sozinha")

        # ----- blocos e variações com duas texturas: a janela recebe (lado, ponta)
        respostas["blocos"] = []
        pedir(lado)
        e.abrir_lado_ponta()  # volta para o pilar
        e.gerenciar_blocos()
        if not respostas["blocos"]:
            erros.append("a janela de blocos não abriu com duas texturas")
        else:
            args = respostas["blocos"][0]
            chaves_janela, relevos = args[5], args[6]
            if chaves_janela != (e.faces["north"], e.faces["up"]) or set(relevos) != set(chaves_janela):
                erros.append(f"janela de blocos: chaves {chaves_janela}")
        e.faces["down"] = outra2  # três texturas (lado, ponta e esta): não suporta
        avisos_na_tela.clear()
        respostas["blocos"].clear()
        e.gerenciar_blocos()
        if respostas["blocos"] or not avisos_na_tela:
            erros.append("com três texturas deveria avisar e não abrir a janela")
        pedir(lado)
        e.abrir_lado_ponta()

        # ----- gerar de verdade e regerar o projeto
        e.texturas[e.faces["up"]]["relevo"][2][2] = 1.0
        e.texturas[e.faces["north"]]["relevo"][4][4] = -0.5
        avisos_na_tela.clear()
        e.gerar()
        pilar = pack / "assets/model_templates/models/block/log/v1/pillar.json"
        horizontal = pack / "assets/model_templates/models/block/log/v1/pillar_horizontal.json"
        if not pilar.exists() or not horizontal.exists():
            erros.append(f"gerar: faltam os templates do pilar ({avisos_na_tela[-1:]})")
        if not avisos_na_tela or "Elementos:" not in avisos_na_tela[-1][1]:
            erros.append(f"o resumo deveria trazer a contagem de elementos: {avisos_na_tela[-1:]}")
        pilar.unlink()
        horizontal.unlink()
        respostas["regerar"] = lambda projetos: [p["caminho"] for p in projetos]
        avisos_na_tela.clear()
        e.regerar_todos()
        if not pilar.exists() or not horizontal.exists():
            erros.append("regerar projetos não recriou os templates")
        if not avisos_na_tela or "1 de 1 projetos regerados" not in avisos_na_tela[-1][1]:
            erros.append(f"mensagem de regerar: {avisos_na_tela[-1:]}")
        # importar o projeto gravado volta ao mesmo estado
        respostas["abrir"] = str(pack / "scripts_nao_existe")
        import ui.editor as modulo
        caminho_projeto = modulo.pasta_projetos(pack) / "oak_log.json"
        respostas["abrir"] = str(caminho_projeto)
        relevo_up = [linha[:] for linha in e.texturas[e.faces["up"]]["relevo"]]
        e.importar_json()
        if e.texturas[e.faces["up"]]["relevo"] != relevo_up or not e.formas_marcadas["pilar"].get():
            erros.append("importar o projeto regerado")

        # ----- textura animada (prismarina): a pilha de quadros e o .mcmeta
        import json
        pilha = Image.new("RGBA", (16, 64))
        for i, cor in enumerate([(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 0, 255)]):
            pilha.paste(Image.new("RGBA", (16, 16), cor), (0, 16 * i))
        pilha.putpixel((1, 2), (0, 0, 0, 255))
        pilha.save(tmp / "prismarine.png")
        (tmp / "prismarine.png.mcmeta").write_text("s" + json.dumps({"animation": {"frametime": 300, "frames": [0, 1, 2, 3]}}))
        avisos_na_tela.clear()
        pedir(str(tmp / "prismarine.png"))
        respostas["faces"] = list(FACES)
        e.abrir()
        animada = e.texturas[e.faces["north"]]
        if animada["imagem"].size != (16, 64) or animada.get("mcmeta", {}).get("animation", {}).get("frametime") != 300:
            erros.append("a textura animada não entrou com o .mcmeta")
        if not any("mcmeta" in m.lower() for _, m in avisos_na_tela):
            erros.append("o .mcmeta com lixo antes do '{' deveria gerar um aviso")
        e.quadro.set(1)
        e._atualizar()
        if not e.quadro_animacao.winfo_manager() or "4" not in e.lbl_quadros.cget("text"):
            erros.append("o seletor de quadro deveria aparecer com 4 quadros")
        e.face_atual.set("north")
        e.quadro.set(3)
        e._atualizar()
        if e._quadro_em_exibicao(animada["imagem"]).getpixel((8, 8)) != (0, 0, 255, 255):
            erros.append("o quadro 3 deveria ser azul")
        e.quadro.set(9)  # passou do fim: não quebra
        e._atualizar()
        e.quadro.set(2)
        e._espelhar(True)
        espelhada = e.texturas[e.faces["north"]]["imagem"]
        if espelhada.size != (16, 64) or espelhada.getpixel((14, 2)) != (0, 0, 0, 255) or espelhada.getpixel((8, 16 + 8)) != (0, 255, 0, 255):
            erros.append("espelhar deveria virar cada quadro, na mesma ordem")
        e.desfazer()
        if e.texturas[e.faces["north"]].get("mcmeta") is None:
            erros.append("desfazer perdeu o .mcmeta")
        e._abrir_mosaico()
        e._janela_mosaico.janela.destroy()
        e._atualizar()
        e.nome.set("prismarine")
        e.formas_marcadas["cubo"].set(True)
        e.formas_marcadas["pilar"].set(False)
        e.texturas[e.faces["north"]]["relevo"][3][3] = 1.0
        avisos_na_tela.clear()
        e.gerar()
        saida = pack / "assets/minecraft/textures/block"
        if not (saida / "prismarine.png").exists() or not (saida / "prismarine.png.mcmeta").exists():
            erros.append(f"gerar não gravou o PNG animado e o .mcmeta: {avisos_na_tela[-1:]}")

    raiz.destroy()
    if erros:
        print("FALHOU:")
        for erro in erros:
            print(" -", erro)
        return 1
    print("OK: interface (texturas de uma vez, pincel, deslocar, bisel, ruído, mosaico, mapa de alturas, regerar).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
