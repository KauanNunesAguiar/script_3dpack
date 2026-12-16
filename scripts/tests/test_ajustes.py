"""Confere os ajustes de relevo por forma (escala, tetos, faces sem relevo, relevo próprio): o cálculo,
o motor, o escritor, o JSON do projeto (versão 7 e projetos antigos) e o regerar.
Rode: python tests/test_ajustes.py"""

import json
import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from formas.registro import FORMAS, PARTES
from nucleo import ajuste as aj
from nucleo.grade import nova_grade
from nucleo.imagens import png_em_base64
from nucleo.minecraft import FACES
from nucleo.modelo import gerar_modelo
from pack.caminhos import pasta_projetos
from pack.escritor import escrever_bloco
from pack.geracao import gerar_templates
from projeto.arquivo import VERSAO_ATUAL, abrir, de_json, migrar, para_json, regerar_projeto
from projeto.dados import Projeto

BOTAO = FORMAS["botao"]


def relevo_de_teste():
    g = nova_grade()
    for z in range(5, 9):
        for x in range(4, 10):
            g[z][x] = 1.0
    g[12][12] = -0.5
    return g


def texturas(g=None):
    return {"T": {"nome": "t", "relevo": g or relevo_de_teste(), "imagem": Image.new("RGBA", (16, 16), (90, 90, 90, 255))}}


EIXO_DO_NOME = {"cima": 1, "baixo": 1, "norte": 2, "sul": 2, "leste": 0, "oeste": 0}


def altura_maxima(modelo):
    """O quanto o relevo sai da base: a maior espessura, no eixo da face, dos elementos de relevo."""
    espessuras = [
        e["to"][EIXO_DO_NOME[e["name"].split("_")[0]]] - e["from"][EIXO_DO_NOME[e["name"].split("_")[0]]]
        for e in modelo["elements"]
        if not e["name"].startswith("base")
    ]
    return round(max(espessuras, default=0), 2)


def testar_calculo(erros):
    g = nova_grade()
    g[0][0], g[0][1], g[0][2], g[0][3] = 1.0, -1.0, 0.25, 0.05
    if aj.ajustar_grade(g, {"escala": 0.5})[0][:4] != [0.5, -0.5, 0.1, 0.0]:
        erros.append(f"escala: {aj.ajustar_grade(g, {'escala': 0.5})[0][:4]}")
    if aj.ajustar_grade(g, {"fora": 0.4, "dentro": 0.2})[0][:4] != [0.4, -0.2, 0.25, 0.05]:
        erros.append("tetos")
    if aj.ajustar_grade(g, {"escala": 0})[0][:4] != [0.0, 0.0, 0.0, 0.0]:
        erros.append("escala 0 tira o relevo")
    if aj.ajustar_grade(g, {})[0][:4] != g[0][:4] or aj.ajustar_grade(g, None) is g:
        erros.append("sem ajuste devolve uma cópia igual")
    # escala vem antes dos tetos: 1.0 * 1.5 = 1.5, teto 1.2
    if aj.ajustar_grade(g, {"escala": 1.5, "fora": 1.2})[0][0] != 1.2:
        erros.append("escala depois teto")
    if aj.normalizar({"escala": 1.0, "fora": None, "faces_sem_relevo": []}) != {}:
        erros.append("o padrão some do ajuste")
    n = aj.normalizar({"escala": 0.5, "faces_sem_relevo": ["up", "down", "up"]})
    if n != {"escala": 0.5, "faces_sem_relevo": ["up", "down"]}:
        erros.append(f"normalizar: {n}")
    for ruim in ({"escala": -1}, {"escala": 3}, {"fora": -1}, {"faces_sem_relevo": ["cima"]}, {"relevo": {"T": [[0]]}}, "x", {"escala": "a"}):
        try:
            aj.normalizar(ruim)
            erros.append(f"deveria recusar {ruim}")
        except ValueError:
            pass
    # aplicar: relevo próprio no lugar, escala por cima; sem relevo próprio nas variações com model próprio
    proprio = nova_grade()
    proprio[1][1] = 1.0
    relevos = {"T": {"relevo": relevo_de_teste()}}
    r = aj.aplicar(relevos, {"escala": 0.5, "relevo": {"T": proprio}})
    if r["T"]["relevo"][1][1] != 0.5 or r["T"]["relevo"][5][4] != 0.0:
        erros.append("relevo próprio no lugar do do molde, com escala")
    r = aj.aplicar(relevos, {"escala": 0.5, "relevo": {"T": proprio}}, com_relevo_proprio=False)
    if r["T"]["relevo"][5][4] != 0.5 or r["T"]["relevo"][1][1] != 0.0:
        erros.append("variações com model próprio ficam com o relevo delas")
    if relevos["T"]["relevo"][5][4] != 1.0:
        erros.append("aplicar não pode mexer no original")
    if aj.resumo({"escala": 0.5, "fora": 0.4, "faces_sem_relevo": ["up"]}) != "escala 50%, teto para fora 0.4 px, 1 face(s) sem relevo":
        erros.append(f"resumo: {aj.resumo({'escala': 0.5, 'fora': 0.4, 'faces_sem_relevo': ['up']})}")


def testar_motor(erros):
    faces = {f: "T" for f in FACES}
    parte = PARTES["botao_floor_north"]
    cheio = gerar_modelo(faces, texturas(), parte, BOTAO.parent)
    liso = gerar_modelo(faces, texturas(), parte, BOTAO.parent, sem_relevo=tuple(FACES))
    if altura_maxima(cheio) == 0 or altura_maxima(liso) != 0:
        erros.append(f"sem_relevo em todas as faces: {altura_maxima(cheio)} / {altura_maxima(liso)}")
    # só a face de cima sem relevo: os elementos "cima_" somem, os das outras faces ficam
    sem_cima = gerar_modelo(faces, texturas(), parte, BOTAO.parent, sem_relevo=("up",))
    nomes = lambda m: {e["name"].split("_")[0] for e in m["elements"]}
    if "cima" in nomes(sem_cima) or not ({"norte", "sul", "leste", "oeste"} & nomes(sem_cima) or "baixo" in nomes(sem_cima)):
        erros.append(f"sem relevo só em cima: {nomes(sem_cima)} (cheio: {nomes(cheio)})")
    # gerar_templates: só a forma ajustada muda
    partes = [(BOTAO, parte), (FORMAS["cubo"], PARTES["cubo"])]
    base = gerar_templates(faces, texturas(), partes)
    meio = gerar_templates(faces, texturas(), partes, ajustes={"botao": {"escala": 0.5}})
    if base["cubo"] != meio["cubo"]:
        erros.append("o cubo não pode mudar com o ajuste do botão")
    if not altura_maxima(meio["botao_floor_north"]) < altura_maxima(base["botao_floor_north"]):
        erros.append("o botão com escala 50% deveria ter o relevo mais baixo")
    liso = gerar_templates(faces, texturas(), partes, ajustes={"botao": {"escala": 0}})
    if altura_maxima(liso["botao_floor_north"]) != 0:
        erros.append("escala 0 = botão liso")


def preparar_pack(raiz):
    bases = raiz / "assets/model_templates/models/block/_bases"
    bases.mkdir(parents=True)
    (bases / "block.json").write_text("{}")


def lido(raiz, molde, arquivo, versao="v1"):
    return json.loads((raiz / f"assets/model_templates/models/block/{molde}/{versao}/{arquivo}.json").read_text())


def projeto_com_ajuste(nome, ajustes, variacoes=()):
    g = relevo_de_teste()
    return Projeto.de_argumentos(
        nome, "", "", ["cubo", "botao"], 1, {f: "T" for f in FACES}, texturas(g), [], list(variacoes), ajustes,
    )


def testar_escritor_e_json(erros):
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        preparar_pack(raiz)
        proprio = nova_grade()
        proprio[6][6] = 1.0
        ajustes = {"botao": {"escala": 0.5, "fora": 0.4, "faces_sem_relevo": ["down"], "relevo": {"T": proprio}}, "slab": {}}
        projeto = projeto_com_ajuste("pedra", ajustes)
        a = projeto.argumentos()
        r = escrever_bloco(
            a["nome"], [FORMAS[f] for f in a["formas"]], a["faces"], a["texturas"], para_json(projeto), raiz,
            molde=a["molde"], ajustes=a["ajustes"],
        )
        if r.avisos:
            erros.append(f"avisos: {r.avisos}")
        if "Botão" not in r.ajustes or "Ajustes de relevo: Botão" not in r.resumo():
            erros.append(f"resumo do resultado: {r.ajustes}")
        cubo = lido(raiz, "pedra", "block")
        botao = lido(raiz, "pedra", "button/floor_north")
        sem_ajuste = gerar_modelo({f: "T" for f in FACES}, texturas(), PARTES["botao_floor_north"], BOTAO.parent, "Made by Kafei :3")
        if altura_maxima(cubo) != 1.0:
            erros.append("o cubo não recebe o ajuste do botão")
        if botao["elements"] == sem_ajuste["elements"] or "down" in {e["name"] for e in botao["elements"]}:
            erros.append("o template do botão deveria sair ajustado")
        # relevo próprio: o pixel (6, 6) da face de cima aparece no botão
        cima = [e for e in botao["elements"] if e["name"].startswith("cima")]
        if len(cima) != 1 or round(cima[0]["to"][1] - cima[0]["from"][1], 2) != 0.4:
            erros.append(f"relevo próprio com teto 0,4: {[(e['from'], e['to']) for e in cima]}")

        # o JSON gravado tem o ajuste, com o relevo por índice de textura
        gravado = json.loads((pasta_projetos(raiz) / "pedra.json").read_text())
        if gravado["versao"] != 7 or list(gravado["ajustes"]) != ["botao"] or list(gravado["ajustes"]["botao"]["relevo"]) != ["0"]:
            erros.append(f"JSON gravado: {gravado.get('ajustes', '(sem ajustes)')}")
        if "slab" in gravado["ajustes"]:
            erros.append("ajuste vazio não vai para o JSON")
        # ida e volta
        volta = abrir(pasta_projetos(raiz) / "pedra.json")
        ajuste = volta.molde.ajustes["botao"]
        chave = next(iter(volta.molde.texturas))
        if ajuste["escala"] != 0.5 or ajuste["fora"] != 0.4 or ajuste["faces_sem_relevo"] != ["down"] or ajuste["relevo"][chave][6][6] != 1.0:
            erros.append(f"ida e volta: {ajuste}")

        # regerar dá os mesmos arquivos
        antes = botao
        res = regerar_projeto(pasta_projetos(raiz) / "pedra.json", raiz)
        if res.erro or lido(raiz, "pedra", "button/floor_north") != antes:
            erros.append(f"regerar mudou o botão ou falhou: {res.erro}")

        # variação com model próprio: ignora o relevo próprio da forma, mas escala e tetos valem
        v2 = {"peso": 1, "molde": "", "texturas": {"T": {"nome": "t2", "imagem": Image.new("RGBA", (16, 16), (1, 2, 3, 255))}}}
        outro = nova_grade()
        outro[10][10] = 1.0
        v2["relevo"] = {"T": outro}
        projeto = projeto_com_ajuste("tijolo", {"botao": {"escala": 0.5, "relevo": {"T": proprio}}}, [v2])
        a = projeto.argumentos()
        escrever_bloco(
            a["nome"], [FORMAS[f] for f in a["formas"]], a["faces"], a["texturas"], para_json(projeto), raiz,
            molde=a["molde"], variacoes=a["variacoes"], ajustes=a["ajustes"],
        )
        botao_v2 = lido(raiz, "tijolo", "button/floor_north", "v2")
        cima = [e for e in botao_v2["elements"] if e["name"].startswith("cima")]
        # o pixel (10, 10) está fora do botão (5-11 em x, 6-10 em z): o que vale é "o relevo da variação", não o próprio da forma
        v1 = lido(raiz, "tijolo", "button/floor_north")
        if botao_v2 == v1:
            erros.append("v2 deveria usar o relevo da variação, não o relevo próprio da forma")

        # erros claros e nada gravado
        ruim = projeto_com_ajuste("ruim", {"botao": {"escala": 5}})
        a = ruim.argumentos()
        antes = sorted(p.name for p in raiz.rglob("*") if p.is_file())
        try:
            escrever_bloco(a["nome"], [FORMAS[f] for f in a["formas"]], a["faces"], a["texturas"], para_json(ruim), raiz, ajustes=a["ajustes"])
            erros.append("escala 5 deveria dar erro")
        except ValueError as erro:
            if "Botão" not in str(erro):
                erros.append(f"mensagem: {erro}")
        if sorted(p.name for p in raiz.rglob("*") if p.is_file()) != antes:
            erros.append("gravou arquivos antes de dar erro")


def testar_versoes(erros):
    if VERSAO_ATUAL != 7:
        erros.append(f"versão atual {VERSAO_ATUAL}")
    g = relevo_de_teste()
    antigo = {
        "versao": 6, "nome": "velho", "prefixo": "", "molde": "", "formas": ["cubo"], "peso": 1,
        "variacoes": [], "extras": [], "faces": {f: "0" for f in FACES},
        "texturas": {"0": {"nome": "velho", "relevo": g, "png": png_em_base64(Image.new("RGBA", (16, 16)))}},
    }
    if migrar(antigo)["ajustes"] != {} or de_json(antigo).molde.ajustes != {}:
        erros.append("projeto da versão 6 abre sem ajustes")
    novo = dict(antigo, versao=7, ajustes={"forma_que_nao_existe": {"escala": 0.5}, "botao": {"escala": 0.5}, "cubo": {}})
    if de_json(novo).molde.ajustes != {"botao": {"escala": 0.5}}:
        erros.append(f"ajustes de formas desconhecidas ou vazios: {de_json(novo).molde.ajustes}")
    futuro = dict(antigo, versao=8)
    try:
        de_json(futuro)
        erros.append("versão 8 não deveria abrir")
    except ValueError:
        pass


def testar_copia_e_vista(erros):
    from nucleo.ajuste import copiar
    from ui.ferramentas import filtrar_relevo

    grade = nova_grade()
    grade[2][3], grade[4][5] = 0.5, -0.75
    original = {"botao": {"escala": 0.5, "faces_sem_relevo": ["up"], "relevo": {"t": grade}}}
    duplicata = copiar(original)
    duplicata["botao"]["relevo"]["t"][2][3] = 9.0
    duplicata["botao"]["faces_sem_relevo"].append("down")
    duplicata["botao"]["escala"] = 1.0
    if grade[2][3] != 0.5 or original["botao"]["faces_sem_relevo"] != ["up"] or original["botao"]["escala"] != 0.5:
        erros.append("copiar deveria ser uma cópia funda (desfazer depende disso)")
    if copiar({}) != {}:
        erros.append("copiar de nada")

    if filtrar_relevo(grade, "tudo") is not grade:
        erros.append("filtrar 'tudo' devolve a própria grade")
    fora, dentro = filtrar_relevo(grade, "fora"), filtrar_relevo(grade, "dentro")
    if (fora[2][3], fora[4][5], dentro[2][3], dentro[4][5]) != (0.5, 0.0, 0.0, -0.75):
        erros.append(f"filtrar fora/dentro: {fora[2][3]}, {fora[4][5]}, {dentro[2][3]}, {dentro[4][5]}")
    if grade[4][5] != -0.75:
        erros.append("filtrar não pode mexer na grade original")


def main():
    erros = []
    testar_copia_e_vista(erros)
    testar_calculo(erros)
    testar_motor(erros)
    testar_escritor_e_json(erros)
    testar_versoes(erros)
    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: ajustes por forma (escala, tetos, faces sem relevo, relevo próprio), escritor, JSON v7 e regerar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
