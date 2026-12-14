"""Confere as pastas v1, v2... do molde e variações com relevo (model) próprio: templates, parents dos models do jogo,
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
)
from pack.escritor import apagar_antigos, escrever_bloco
from projeto.dados import Variacao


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
        # o principal tem 3 variações: a 2 com model próprio, a 3 só com outra textura
        extra = {
            "nome": "spruce_planks", "prefixo": "", "peso": 1,
            "texturas": {"A": {"nome": "spruce_planks", "imagem": Image.new("RGBA", (16, 16), (5, 5, 5, 255))}},
            "variacoes": [variacao("spruce_b"), variacao("spruce_c"), variacao("spruce_d")],
        }
        r = escrever_bloco(
            "oak_planks", [cubo, slab], faces, texturas, {"versao": 5}, raiz, molde="planks", peso=3,
            variacoes=[variacao("oak_planks_b", relevo={"A": lisa}), variacao("oak_planks_c", peso=2)],
            extras=[extra],
        )
        if r.avisos:
            erros.append(f"avisos inesperados: {r.avisos}")

        modelos = "assets/minecraft/models/block"
        templates = "assets/model_templates/models/block/planks"
        for e in ("v1/block", "v1/slab_bot", "v1/slab_top", "v2/block", "v2/slab_bot", "v2/slab_top"):
            if not (raiz / f"{templates}/{e}.json").exists():
                erros.append(f"faltou o template {e}")
        # nada fica solto na pasta do molde, e a variação 3 (sem relevo próprio) não ganha pasta
        soltos = [p.name for p in (raiz / templates).iterdir() if p.is_file()]
        if soltos or (raiz / f"{templates}/v3").exists():
            erros.append(f"pasta do molde: arquivos soltos {soltos} ou v3 inesperada")

        # cada variação aponta para a versão certa; o spruce usa as MESMAS pastas do oak
        v1, v2 = "model_templates:block/planks/v1", "model_templates:block/planks/v2"
        esperado = {
            "oak_planks": f"{v1}/block",
            "oak_planks_v2": f"{v2}/block",
            "oak_planks_v3": f"{v1}/block",
            "oak_slab": f"{v1}/slab_bot",
            "oak_v2_slab": f"{v2}/slab_bot",
            "oak_v2_slab_top": f"{v2}/slab_top",
            "oak_v3_slab": f"{v1}/slab_bot",
            "spruce_planks": f"{v1}/block",
            "spruce_planks_v2": f"{v2}/block",  # variação 2 do spruce = mesmo model da variação 2 do oak
            "spruce_planks_v3": f"{v1}/block",
            "spruce_v2_slab": f"{v2}/slab_bot",
            "spruce_v3_slab": f"{v1}/slab_bot",
            "spruce_v4_slab": f"{v1}/slab_bot",  # variação 4: o principal não tem, então a base
        }
        for modelo, parent in esperado.items():
            try:
                atual = ler(raiz, f"{modelos}/{modelo}.json")["parent"]
            except OSError:
                erros.append(f"faltou o model {modelo}")
                continue
            if atual != parent:
                erros.append(f"parent de {modelo}: {atual} (esperado {parent})")

        # o v2 foi gerado do relevo da variação (lisa), o v1 do relevo pintado
        base, var2 = ler(raiz, f"{templates}/v1/block.json"), ler(raiz, f"{templates}/v2/block.json")
        if n_relevo(base) == 0 or n_relevo(var2) != 0:
            erros.append(f"relevo: v1 {n_relevo(base)} elementos de relevo, v2 {n_relevo(var2)} (esperado >0 e 0)")
        if base == var2:
            erros.append("o template v2 saiu igual ao v1")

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
        if f"{templates}/v2/block.json" not in gerados["cubo"] or f"{templates}/v1/block.json" not in gerados["cubo"]:
            erros.append("manifesto: faltou um template do cubo")
        if f"{templates}/v2/slab_top.json" not in gerados["slab"]:
            erros.append("manifesto: faltou o template v2 do slab")

        # tirar o relevo próprio: gera de novo e a pasta v2 vira arquivos antigos
        r2 = escrever_bloco(
            "oak_planks", [cubo, slab], faces, texturas, {"versao": 5}, raiz, molde="planks", peso=3,
            variacoes=[variacao("oak_planks_b"), variacao("oak_planks_c", peso=2)], extras=[extra],
        )
        pegos = sorted(a for a in r2.antigos if "/planks/v2/" in a)
        if len(pegos) != 3:
            erros.append(f"antigos: {r2.antigos}")
        for modelo in ("oak_planks_v2", "spruce_planks_v2"):
            if ler(raiz, f"{modelos}/{modelo}.json")["parent"] != f"{v1}/block":
                erros.append(f"sem relevo próprio, {modelo} deveria voltar para o v1")
        if apagar_antigos(raiz, r2.antigos) != 3 or (raiz / f"{templates}/v2").exists():
            erros.append("apagar: a pasta v2 deveria ter sumido")
        if not (raiz / f"{templates}/v1/block.json").exists():
            erros.append("apagar: não pode mexer na v1")

        # molde de outro projeto: sempre a v1 dele
        escrever_bloco(
            "oak_planks", [slab], faces, texturas, {"versao": 5}, raiz, molde="planks",
            variacoes=[variacao("oak_planks_e", molde="planks_b")],
        )
        if ler(raiz, f"{modelos}/oak_v2_slab.json")["parent"] != "model_templates:block/planks_b/v1/slab_bot":
            erros.append("molde externo: deveria apontar para planks_b/v1")

        # erros claros e nada gravado pela metade
        casos = {
            "relevo e molde juntos": dict(variacoes=[variacao("x", molde="outro", relevo={"A": lisa})]),
            "relevo sem a textura": dict(variacoes=[variacao("x", relevo={"B": lisa})]),
            "grade pequena": dict(variacoes=[variacao("x", relevo={"A": [[0.0] * 16] * 15})]),
            "relevo numa variação de bloco extra": dict(extras=[dict(extra, variacoes=[variacao("y", relevo={"A": lisa})])]),
        }
        for nome_do_caso, kwargs in casos.items():
            try:
                escrever_bloco("oak_planks", [cubo], faces, texturas, {}, raiz, molde="novo", **kwargs)
                erros.append(f"'{nome_do_caso}' deveria dar erro")
            except ValueError:
                pass
        if (raiz / "assets/model_templates/models/block/novo").exists():
            erros.append("um erro de validação não pode deixar templates gravados")

    # ida e volta pelo JSON do projeto; copiar não pode compartilhar a grade
    v = variacao("oak_planks_b")
    if not dar_relevo_proprio(v, {"A": grade_com_relevo()}):
        erros.append("dar_relevo_proprio recusou uma variação comum")
    v["relevo"]["A"][0][0] = 1.5
    if grade_com_relevo()[0][0] != 0.0 or v["relevo"]["A"][1][1] != 0.0:
        erros.append("o relevo próprio tem de começar como cópia da base")
    copia = copiar_variacao(v)
    copia["relevo"]["A"][5][5] = 1.0
    if v["relevo"]["A"][5][5] == 1.0:
        erros.append("copiar_variacao compartilhou a grade")
    ida = json.loads(json.dumps(Variacao.de_dict(v).para_json({"A": "0"})))
    volta = Variacao.de_json(ida, {"0": "nova"}).para_dict()
    if list(volta["relevo"]) != ["nova"] or volta["relevo"]["nova"] != v["relevo"]["A"]:
        erros.append("json: o relevo próprio mudou na ida e volta")
    if "relevo" in Variacao.de_dict(variacao("sem")).para_json({"A": "0"}):
        erros.append("json: variação sem relevo próprio não deve gravar o campo")
    if "relevo" in Variacao.de_json(Variacao.de_dict(variacao("sem")).para_json({"A": "0"}), {"0": "A"}).para_dict():
        erros.append("json: projeto antigo (sem o campo) deveria continuar sem relevo próprio")
    if dar_relevo_proprio(variacao("y", molde="outro"), {"A": nova_grade()}):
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
