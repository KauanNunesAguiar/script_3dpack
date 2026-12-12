"""Confere o prefixo automático e os nomes gerados. Rode: python tests/test_nomes.py"""

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from formas.registro import FORMAS
from pack.nomes import NomesDoBloco, prefixo_automatico


def main():
    erros = []
    esperado = {
        "cobblestone": "cobblestone",  # cobblestone_slab, e não cobblestone_planks_slab
        "oak_planks": "oak",
        "pale_oak_planks": "pale_oak",
        "stone_bricks": "stone_brick",
        "nether_bricks": "nether_brick",
        "bricks": "brick",
        "deepslate_tiles": "deepslate_tile",
        "quartz_block": "quartz",
        "smooth_stone": "smooth_stone",
        "planks": "planks",
        "_planks": "_planks",
    }
    for nome, prefixo in esperado.items():
        if prefixo_automatico(nome) != prefixo:
            erros.append(f"{nome}: {prefixo_automatico(nome)} (esperado {prefixo})")

    n = NomesDoBloco("oak_planks", "oak", "planks")
    cubo, slab, escada = FORMAS["cubo"], FORMAS["slab"], FORMAS["escada"]
    ids = [n.id_do_bloco(f) for f in (cubo, slab, escada)]
    if ids != ["oak_planks", "oak_slab", "oak_stairs"]:
        erros.append(f"ids: {ids}")
    if n.modelo_do_jogo(slab, slab.partes[1]) != "minecraft:block/oak_slab_top":
        erros.append("model do slab de cima")
    if n.modelo_do_jogo(cubo, cubo.partes[0]) != "minecraft:block/oak_planks":
        erros.append("model do cubo")
    if n.modelo_do_jogo(escada, escada.partes[0]) != "minecraft:block/oak_stairs/east":
        erros.append("model da escada")
    if n.template(slab.partes[0]) != "model_templates:block/planks/slab_bot":
        erros.append("template usa a pasta do molde")
    if n.template(slab.partes[0], "planks_b") != "model_templates:block/planks_b/slab_bot":
        erros.append("template com o molde de outro projeto")
    variacoes = [
        n.modelo_do_jogo(cubo, cubo.partes[0], 2),
        n.modelo_do_jogo(slab, slab.partes[1], 2),
        n.modelo_do_jogo(escada, escada.partes[0], 3),
    ]
    if variacoes != ["minecraft:block/oak_planks_v2", "minecraft:block/oak_v2_slab_top", "minecraft:block/oak_v3_stairs/east"]:
        erros.append(f"nomes das variações: {variacoes}")

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: prefixo automático e nomes de bloco, model e template.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
