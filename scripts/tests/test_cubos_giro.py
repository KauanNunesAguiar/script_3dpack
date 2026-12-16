"""Confere o cubo direcional (facing -> y) e o cubo com giro aleatório (4 giros por opção).
Rode: python tests/test_cubos_giro.py"""

import json
import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from formas.registro import FORMAS, PARTES
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from pack.blockstate import Opcao, montar_blockstate, valor_da_variante
from pack.escritor import escrever_bloco, opcoes_dos_modelos
from pack.nomes import NomesDoBloco

DIR, GIRO = FORMAS["cubo_direcional"], FORMAS["cubo_giro"]


def tex(nome, cor=(90, 90, 90, 255)):
    return {"nome": nome, "relevo": nova_grade(), "imagem": Image.new("RGBA", (16, 16), cor)}


def testar_blockstates(erros):
    nomes = NomesDoBloco("furnace", "furnace", "furnace")
    bs = montar_blockstate(DIR, opcoes_dos_modelos(nomes))["variants"]
    m = "minecraft:block/furnace"
    esperado = {
        "facing=north": {"model": m},
        "facing=east": {"model": m, "y": 90},
        "facing=south": {"model": m, "y": 180},
        "facing=west": {"model": m, "y": 270},
    }
    if bs != esperado:
        erros.append(f"blockstate direcional: {bs}")

    nomes = NomesDoBloco("stone", "stone", "stone")
    bs = montar_blockstate(GIRO, opcoes_dos_modelos(nomes))["variants"]
    esperado = [{"model": "minecraft:block/stone", **({"y": y} if y else {})} for y in (0, 90, 180, 270)]
    if bs != {"": esperado}:
        erros.append(f"blockstate com giro: {bs}")
    # duas variações, pesos 1 e 3: oito entradas, o peso vale para os quatro giros da variação
    bs = montar_blockstate(GIRO, opcoes_dos_modelos(nomes, (1, 3)))["variants"][""]
    modelos = [(i["model"].rsplit("/", 1)[1], i.get("y", 0), i.get("weight", 1)) for i in bs]
    esperado = [("stone", y, 1) for y in (0, 90, 180, 270)] + [("stone_v2", y, 3) for y in (0, 90, 180, 270)]
    if modelos != esperado or list(bs[5]) != ["model", "y", "weight"]:
        erros.append(f"giro com pesos: {modelos} / chaves {list(bs[5])}")
    # sem giro nada muda; o giro soma com a rotação do estado
    if valor_da_variante([Opcao("a")], (0, 90)) != {"model": "a", "y": 90}:
        erros.append("sem giro, a rotação do estado não pode mudar")
    soma = valor_da_variante([Opcao("a")], (90, 270), giro_aleatorio=True)
    if [i.get("y", 0) for i in soma] != [270, 0, 90, 180] or any(i["x"] != 90 for i in soma):
        erros.append(f"giro somado à rotação do estado: {soma}")


def testar_registro(erros):
    for f in (DIR, GIRO):
        for estado, pid in f.estados:
            if pid not in PARTES:
                erros.append(f"{f.id}: estado '{estado}' aponta para parte inexistente")
    if any(e not in dict(DIR.estados) for e, _ in DIR.rotacoes):
        erros.append("rotação de um estado que a forma não tem")
    if FORMAS["cubo"].giro_aleatorio or not GIRO.giro_aleatorio:
        erros.append("só o cubo com giro tem giro aleatório")


def testar_escritor(erros):
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        (bases / "block.json").write_text("{}")
        modelos = raiz / "assets/minecraft/models/block"

        # direcional: a frente (norte) tem a própria textura
        faces = {f: "S" for f in FACES}
        faces["north"], faces["up"], faces["down"] = "F", "T", "T"
        texturas = {"F": tex("furnace_front"), "S": tex("furnace_side"), "T": tex("furnace_top")}
        r = escrever_bloco("furnace", [DIR], faces, texturas, {}, raiz, molde="furnace")
        if r.avisos:
            erros.append(f"avisos: {r.avisos}")
        modelo = json.loads((modelos / "furnace.json").read_text())
        if modelo["parent"] != "model_templates:block/furnace/v1/block" or len(modelo["textures"]) != 3:
            erros.append(f"model do furnace: {modelo}")
        bs = json.loads((raiz / "assets/minecraft/blockstates/furnace.json").read_text())["variants"]
        if bs["facing=west"] != {"model": "minecraft:block/furnace", "y": 270} or len(bs) != 4:
            erros.append(f"blockstate do furnace: {bs}")

        # giro: stone com uma variação de textura
        var = {"peso": 2, "molde": "", "texturas": {"T": tex("stone_b", (9, 9, 9, 255))}}
        r = escrever_bloco(
            "stone", [GIRO], {f: "T" for f in FACES}, {"T": tex("stone")}, {}, raiz, molde="stone", variacoes=[var]
        )
        if r.avisos:
            erros.append(f"avisos do stone: {r.avisos}")
        bs = json.loads((raiz / "assets/minecraft/blockstates/stone.json").read_text())["variants"][""]
        if len(bs) != 8 or [i.get("weight", 1) for i in bs] != [1] * 4 + [2] * 4:
            erros.append(f"blockstate do stone: {bs}")
        for nome in ("stone", "stone_v2"):
            if not (modelos / f"{nome}.json").exists():
                erros.append(f"faltou o model {nome}")
        if (modelos / "stone_v2_v2.json").exists():
            erros.append("model repetido")

        # cubo comum + cubo direcional geram o mesmo id: erro, sem gravar nada
        antes = sorted(p.name for p in raiz.rglob("*") if p.is_file())
        for outra in (DIR, GIRO):
            try:
                escrever_bloco("x", [FORMAS["cubo"], outra], {f: "T" for f in FACES}, {"T": tex("x")}, {}, raiz, molde="x")
                erros.append(f"cubo + {outra.id} deveria dar erro")
            except ValueError as erro:
                if "mesmo bloco" not in str(erro):
                    erros.append(f"mensagem de cubo + {outra.id}: {erro}")
        if sorted(p.name for p in raiz.rglob("*") if p.is_file()) != antes:
            erros.append("gravou arquivos antes de dar erro")


def main():
    erros = []
    testar_registro(erros)
    testar_blockstates(erros)
    testar_escritor(erros)
    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: cubo direcional (facing -> y) e cubo com giro (4 giros por opção, pesos, soma com a rotação).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
