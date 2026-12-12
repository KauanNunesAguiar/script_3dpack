"""Confere a montagem dos blockstates, inclusive várias opções com peso (variações).
Rode: python tests/test_blockstate.py"""

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from formas.registro import FORMAS
from pack.blockstate import Opcao, modelos_referenciados, montar_blockstate, valor_da_variante
from pack.escritor import opcoes_dos_modelos
from pack.nomes import NomesDoBloco


def main():
    erros = []
    opcoes = opcoes_dos_modelos(NomesDoBloco("cobblestone", "cobblestone", "cobblestone"))

    cubo = montar_blockstate(FORMAS["cubo"], opcoes)
    if cubo["variants"] != {"": {"model": "minecraft:block/cobblestone"}}:
        erros.append(f"cubo: {cubo['variants']}")

    slab = montar_blockstate(FORMAS["slab"], opcoes)["variants"]
    esperado = {
        "type=bottom": {"model": "minecraft:block/cobblestone_slab"},
        "type=top": {"model": "minecraft:block/cobblestone_slab_top"},
        "type=double": {"model": "minecraft:block/cobblestone"},
    }
    if slab != esperado:
        erros.append(f"slab: {slab}")

    escada = montar_blockstate(FORMAS["escada"], opcoes)["variants"]
    if len(escada) != 40:
        erros.append(f"escada: {len(escada)} estados")
    if escada["facing=east,half=bottom,shape=outer_right"] != {"model": "minecraft:block/cobblestone_stairs/outer_se"}:
        erros.append("escada east outer_right errado")
    if escada["facing=south,half=top,shape=inner_left"] != {"model": "minecraft:block/cobblestone_stairs/top_inner_nw"}:
        erros.append("escada south top inner_left errado")

    # variações: várias opções viram lista; peso só aparece quando não é 1
    iguais = valor_da_variante([Opcao("a"), Opcao("b")])
    if iguais != [{"model": "a"}, {"model": "b"}]:
        erros.append(f"opções iguais: {iguais}")
    pesos = valor_da_variante([Opcao("a", 3), Opcao("b")])
    if pesos != [{"model": "a", "weight": 3}, {"model": "b"}]:
        erros.append(f"opções com peso: {pesos}")

    # o blockstate aceita lista no lugar de um model só, e a lista de referências vê todas
    com_variacao = dict(opcoes)
    com_variacao["slab_baixo"] = [Opcao("minecraft:block/x_slab", 2), Opcao("minecraft:block/x_slab_v2")]
    bs = montar_blockstate(FORMAS["slab"], com_variacao)
    if not isinstance(bs["variants"]["type=bottom"], list):
        erros.append("type=bottom deveria ser uma lista")
    if "minecraft:block/x_slab_v2" not in modelos_referenciados(bs):
        erros.append("modelos_referenciados não viu a segunda opção")

    # parte inexistente é erro claro
    try:
        montar_blockstate(FORMAS["slab"], {"cubo": opcoes["cubo"]})
        erros.append("deveria falhar quando falta uma parte")
    except ValueError:
        pass

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: blockstates de cubo, slab e escada; variações com peso.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
