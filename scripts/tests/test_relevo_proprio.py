"""Confere variações com relevo (modelo) próprio: templates separados, parent dos models do jogo,
validação, ida e volta pelo JSON do projeto e limpeza dos arquivos antigos.
Rode: python tests/test_relevo_proprio.py"""

import json
import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from formas.registro import FORMAS
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from pack.blocos import (
    copiar_variacao,
    dar_relevo_proprio,
    tirar_relevo_proprio,
    variacao_de_json,
    variacao_para_json,
)
from pack.escritor import apagar_antigos, escrever_bloco


def ler(raiz, relativo):
    return json.loads((raiz / relativo).read_text(encoding="utf-8"))


def preparar_bases(raiz):
    bases = raiz / "assets/model_templates/models/block/_bases"
    bases.mkdir(parents=True)
    for b in ("block", "slab", "stairs"):
        (bases / f"{b}.json").write_text("{}")


def grade_com_relevo():
    g = nova_grade()
    for z in range(2, 4):
        for x in range(2, 4):
            g[z][x] = 1.0
    g[10][10] = -0.5
    return g


def bloco(nome="oak_planks"):
    faces = {f: "A" for f in FACES}
    texturas = {
        "A": {"nome": nome, "relevo": grade_com_relevo(), "imagem": Image.new("RGBA", (16, 16), (90, 90, 90, 255))}
    }
    return faces, texturas


def variacao(nome, peso=1, molde="", relevo=None):
    v = {"peso": peso, "molde": molde, "texturas": {"A": {"nome": nome, "imagem": Image.new("RGBA", (16, 16), (1, 2, 3, 255))}}}
    if relevo is not None:
        v["relevo"] = relevo
    return v


def n_relevo(modelo):
    """Quantos elementos de relevo (os que não são da base) o template tem."""
    return sum(1 for e in modelo["elements"] if not e["name"].startswith("base"))


def main():
    erros = []
    cubo, slab = FORMAS["cubo"], FORMAS["slab"]
    lisa = nova_grade()  # variação sem relevo nenhum: o oposto do relevo da base

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        preparar_bases(raiz)
        faces, texturas = bloco()
        r = escrever_bloco(
            "oak_planks", [cubo, slab], faces, texturas, {"versao": 5}, raiz, molde="planks", peso=3,
            variacoes=[variacao("oak_planks_b", relevo={"A": lisa}), variacao("oak_planks_c", peso=2)],
        )
        if r.avisos:
            erros.append(f"avisos inesperados: {r.avisos}")

        modelos = "assets/minecraft/models/block"
        templates = "assets/model_templates/models/block/planks"
        for e in ("block", "slab_bot", "slab_top", "oak_planks_v2/block", "oak_planks_v2/slab_bot", "oak_planks_v2/slab_top"):
            if not (raiz / f"{templates}/{e}.json").exists():
                erros.append(f"faltou o template {e}")
        # a variação 3 não tem relevo próprio: não ganha pasta
        if (raiz / f"{templates}/oak_planks_v3").exists():
            erros.append("a variação sem relevo próprio não deveria ter pasta de templates")

        # cada variação aponta para o template certo
        esperado = {
            "oak_planks": "model_templates:block/planks/block",
            "oak_planks_v2": "model_templates:block/planks/oak_planks_v2/block",
            "oak_planks_v3": "model_templates:block/planks/block",
            "oak_slab": "model_templates:block/planks/slab_bot",
            "oak_v2_slab": "model_templates:block/planks/oak_planks_v2/slab_bot",
            "oak_v2_slab_top": "model_templates:block/planks/oak_planks_v2/slab_top",
            "oak_v3_slab": "model_templates:block/planks/slab_bot",
        }
        for modelo, parent in esperado.items():
            if ler(raiz, f"{modelos}/{modelo}.json")["parent"] != parent:
                erros.append(f"parent de {modelo}: {ler(raiz, f'{modelos}/{modelo}.json')['parent']}")

        # o template da variação 2 foi gerado do relevo dela (lisa), o da base do relevo pintado
        base, v2 = ler(raiz, f"{templates}/block.json"), ler(raiz, f"{templates}/oak_planks_v2/block.json")
        if n_relevo(base) == 0 or n_relevo(v2) != 0:
            erros.append(f"relevo: base {n_relevo(base)} elementos de relevo, variação 2 {n_relevo(v2)} (esperado >0 e 0)")
        if base == v2:
            erros.append("o template da variação 2 saiu igual ao da base")

        # blockstate: as três opções, com os pesos
        bs = ler(raiz, "assets/minecraft/blockstates/oak_planks.json")["variants"][""]
        if bs != [
            {"model": "minecraft:block/oak_planks", "weight": 3},
            {"model": "minecraft:block/oak_planks_v2"},
            {"model": "minecraft:block/oak_planks_v3", "weight": 2},
        ]:
            erros.append(f"blockstate do cubo: {bs}")

        # tudo que foi gravado entra no manifesto, para a limpeza saber o que é do projeto
        gerados = ler(raiz, "scripts/models/oak_planks.json")["gerados"]
        if f"{templates}/oak_planks_v2/block.json" not in gerados["cubo"]:
            erros.append("manifesto: faltou o template da variação 2 (cubo)")
        if f"{templates}/oak_planks_v2/slab_top.json" not in gerados["slab"]:
            erros.append("manifesto: faltou o template da variação 2 (slab)")

        # tirar o relevo próprio: gera de novo e os templates da variação viram arquivos antigos
        r2 = escrever_bloco(
            "oak_planks", [cubo, slab], faces, texturas, {"versao": 5}, raiz, molde="planks", peso=3,
            variacoes=[variacao("oak_planks_b"), variacao("oak_planks_c", peso=2)],
        )
        pegos = sorted(a for a in r2.antigos if "oak_planks_v2" in a)
        if len(pegos) != 3 or any("/assets/" in a for a in pegos):
            erros.append(f"antigos: {r2.antigos}")
        if ler(raiz, f"{modelos}/oak_planks_v2.json")["parent"] != "model_templates:block/planks/block":
            erros.append("sem relevo próprio, a variação 2 deveria voltar para o template do molde")
        if apagar_antigos(raiz, r2.antigos) != 3 or (raiz / f"{templates}/oak_planks_v2").exists():
            erros.append("apagar: a pasta da variação 2 deveria ter sumido")
        if not (raiz / f"{templates}/block.json").exists():
            erros.append("apagar: não pode mexer nos templates do molde")

        # bloco extra com variação de relevo próprio: pasta com o nome do extra
        extra = {
            "nome": "spruce_planks", "prefixo": "", "peso": 1,
            "texturas": {"A": {"nome": "spruce_planks", "imagem": Image.new("RGBA", (16, 16), (5, 5, 5, 255))}},
            "variacoes": [variacao("spruce_b", relevo={"A": lisa})],
        }
        escrever_bloco("oak_planks", [slab], faces, texturas, {"versao": 5}, raiz, molde="planks", extras=[extra])
        if not (raiz / f"{templates}/spruce_planks_v2/slab_bot.json").exists():
            erros.append("extra: faltou o template da variação do spruce_planks")
        if ler(raiz, f"{modelos}/spruce_v2_slab.json")["parent"] != "model_templates:block/planks/spruce_planks_v2/slab_bot":
            erros.append("extra: parent da variação do spruce")

        # erros claros e nada gravado pela metade
        casos = {
            "relevo e molde juntos": variacao("x", molde="outro", relevo={"A": lisa}),
            "relevo sem a textura": variacao("x", relevo={"B": lisa}),
            "grade pequena": variacao("x", relevo={"A": [[0.0] * 16] * 15}),
        }
        for nome_do_caso, v in casos.items():
            try:
                escrever_bloco("oak_planks", [cubo], faces, texturas, {}, raiz, molde="novo", variacoes=[v])
                erros.append(f"'{nome_do_caso}' deveria dar erro")
            except ValueError:
                pass
        if (raiz / "assets/model_templates/models/block/novo").exists():
            erros.append("um erro de validação não pode deixar templates gravados")

    # ida e volta pelo JSON do projeto; copiar não pode compartilhar a grade
    v = variacao("oak_planks_b")
    if not dar_relevo_proprio(v, "A", grade_com_relevo()):
        erros.append("dar_relevo_proprio recusou uma variação comum")
    v["relevo"]["A"][0][0] = 1.5
    if grade_com_relevo()[0][0] != 0.0 or v["relevo"]["A"][1][1] != 0.0:
        erros.append("o relevo próprio tem de começar como cópia da base")
    copia = copiar_variacao(v)
    copia["relevo"]["A"][5][5] = 1.0
    if v["relevo"]["A"][5][5] == 1.0:
        erros.append("copiar_variacao compartilhou a grade")
    ida = json.loads(json.dumps(variacao_para_json(v, {"A": "0"})))
    volta = variacao_de_json(ida, {"0": "nova"})
    if list(volta["relevo"]) != ["nova"] or volta["relevo"]["nova"] != v["relevo"]["A"]:
        erros.append("json: o relevo próprio mudou na ida e volta")
    if "relevo" in variacao_para_json(variacao("sem"), {"A": "0"}):
        erros.append("json: variação sem relevo próprio não deve gravar o campo")
    if "relevo" in variacao_de_json(variacao_para_json(variacao("sem"), {"A": "0"}), {"0": "A"}):
        erros.append("json: projeto antigo (sem o campo) deveria continuar sem relevo próprio")
    if dar_relevo_proprio(variacao("y", molde="outro"), "A", nova_grade()):
        erros.append("dar_relevo_proprio deveria recusar variação com molde de outro projeto")
    tirar_relevo_proprio(v)
    if "relevo" in v:
        erros.append("tirar_relevo_proprio não removeu")

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: variações com relevo próprio (templates, parents, blockstate, manifesto, JSON).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
