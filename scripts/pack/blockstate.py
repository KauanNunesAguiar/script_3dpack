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


GIROS_Y = (0, 90, 180, 270)


def valor_da_variante(opcoes, rotacao=(0, 0), giro_aleatorio=False):
    """Uma opção vira {"model": ...}; várias viram uma lista (com "weight" onde o peso não é 1).
    rotacao = (x, y) em graus; só entra no JSON o que não é zero, antes do peso, como no vanilla.
    Com giro_aleatorio, cada opção vira quatro (y + 0, 90, 180 e 270), todas com o peso da opção."""
    itens = []
    for o in opcoes:
        for giro in GIROS_Y if giro_aleatorio else (0,):
            item = {"model": o.modelo}
            y = (rotacao[1] + giro) % 360
            if rotacao[0]:
                item["x"] = rotacao[0]
            if y:
                item["y"] = y
            if o.peso != 1:
                item["weight"] = o.peso
            itens.append(item)
    return itens[0] if len(itens) == 1 and "weight" not in itens[0] else itens


def montar_blockstate(forma, opcoes_por_parte):
    """Blockstate de uma forma. opcoes_por_parte = {id da parte: [Opcao, ...]}.
    Com "estados" sai {"variants": ...}; com "multipart", {"multipart": [...]} (cerca e parede)."""
    for estado, _ in forma.rotacoes:
        if estado not in dict(forma.estados):
            raise ValueError(f"Rotação de {forma.id} para o estado '{estado}', que a forma não tem.")
    if forma.estados and forma.multipart:
        raise ValueError(f"{forma.id} usa estados e multipart ao mesmo tempo.")
    rotacoes = dict(forma.rotacoes)
    if forma.multipart:
        pecas = []
        for condicao, parte_id in forma.multipart:
            if parte_id not in opcoes_por_parte:
                raise ValueError(f"Multipart de {forma.id} aponta para a parte '{parte_id}', que não existe.")
            peca = {"when": dict(condicao)} if condicao else {}
            peca["apply"] = valor_da_variante(opcoes_por_parte[parte_id], (0, 0), forma.giro_aleatorio)
            pecas.append(peca)
        return {"multipart": pecas, "credit": CREDITO, MARCA[0]: MARCA[1]}
    variantes = {}
    for estado, parte_id in forma.estados:
        if parte_id not in opcoes_por_parte:
            raise ValueError(f"Estado '{estado}' de {forma.id} aponta para a parte '{parte_id}', que não existe.")
        variantes[estado] = valor_da_variante(
            opcoes_por_parte[parte_id], rotacoes.get(estado, (0, 0)), forma.giro_aleatorio
        )
    return {"variants": variantes, "credit": CREDITO, MARCA[0]: MARCA[1]}


def modelos_referenciados(blockstate):
    """Todos os models que o blockstate usa (para conferir se os arquivos existem)."""
    valores = list(blockstate["variants"].values()) if "variants" in blockstate else [
        peca["apply"] for peca in blockstate.get("multipart", [])
    ]
    usados = []
    for valor in valores:
        for item in valor if isinstance(valor, list) else [valor]:
            if item["model"] not in usados:
                usados.append(item["model"])
    return usados
