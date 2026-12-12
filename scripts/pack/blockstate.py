"""Blockstates: dizem ao jogo qual model usar em cada estado do bloco.

Cada estado aponta para uma lista de opções. Hoje cada parte tem uma opção só, mas a
lista já aceita várias, com peso: o jogo sorteia uma delas (é assim que entram as
variações de textura e de model de um mesmo bloco).
"""

from dataclasses import dataclass

from pack.caminhos import CREDITO, MARCA


@dataclass(frozen=True)
class Opcao:
    modelo: str  # "minecraft:block/cobblestone_stairs/east"
    peso: int = 1


def valor_da_variante(opcoes):
    """Uma opção vira {"model": ...}; várias viram uma lista (com "weight" onde o peso não é 1)."""
    itens = []
    for o in opcoes:
        item = {"model": o.modelo}
        if o.peso != 1:
            item["weight"] = o.peso
        itens.append(item)
    return itens[0] if len(itens) == 1 and "weight" not in itens[0] else itens


def montar_blockstate(forma, opcoes_por_parte):
    """Blockstate de uma forma. opcoes_por_parte = {id da parte: [Opcao, ...]}."""
    variantes = {}
    for estado, parte_id in forma.estados:
        if parte_id not in opcoes_por_parte:
            raise ValueError(f"Estado '{estado}' de {forma.id} aponta para a parte '{parte_id}', que não existe.")
        variantes[estado] = valor_da_variante(opcoes_por_parte[parte_id])
    return {"variants": variantes, "credit": CREDITO, MARCA[0]: MARCA[1]}


def modelos_referenciados(blockstate):
    """Todos os models que o blockstate usa (para conferir se os arquivos existem)."""
    usados = []
    for valor in blockstate["variants"].values():
        for item in valor if isinstance(valor, list) else [valor]:
            if item["model"] not in usados:
                usados.append(item["model"])
    return usados
