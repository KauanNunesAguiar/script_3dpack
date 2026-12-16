"""Botão: 12 partes de model (6 posições x solto e pressionado) mais o model do inventário.

Como na escada, cada posição é um model próprio, sem x/y/uvlock no blockstate: assim a arte
(relevo) de cada face fica sempre na mesma direção do mundo. As caixas abaixo são as do botão
do vanilla (6 x 4 px de face, 2 px de altura solto e 1 px pressionado) já giradas para cada posição.

Posições: chão e teto (floor/ceiling) com facing norte/sul (lado longo em x) ou leste/oeste
(lado longo em z); parede (wall) com o botão encostado no bloco do lado oposto ao facing.
Nomes: oak_button/<posição> e oak_button/<posição>_pressed. O model oak_button_inventory
substitui o do vanilla, que é o que o item usa.
"""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

FACINGS = ("north", "east", "south", "west")


def _caixa(face, facing, h):
    """Caixa (x0, y0, z0, x1, y1, z1) do botão com altura h (2 solto, 1 pressionado)."""
    if face in ("floor", "ceiling"):
        x, z = ((5, 11), (6, 10)) if facing in ("north", "south") else ((6, 10), (5, 11))
        y = (0, h) if face == "floor" else (16 - h, 16)
        return (x[0], y[0], z[0], x[1], y[1], z[1])
    # parede: encostado no bloco atrás; o facing aponta para onde o botão olha
    return {
        "north": (5, 6, 16 - h, 11, 10, 16),
        "south": (5, 6, 0, 11, 10, h),
        "east": (0, 6, 5, h, 10, 11),
        "west": (16 - h, 6, 5, 16, 10, 11),
    }[facing]


def _partes():
    partes = []
    for face in ("floor", "wall", "ceiling"):
        for facing in FACINGS:
            for pressionado in (False, True):
                posicao = f"{face}_{facing}"
                nome = posicao + ("_pressed" if pressionado else "")
                partes.append(
                    Parte(
                        id=f"botao_{nome}",
                        arquivo=f"button/{nome}",
                        nome=f"botão {nome}",
                        sufixo=f"_button/{nome}",
                        volume=(_caixa(face, facing, 1 if pressionado else 2),),
                    )
                )
    partes.append(
        Parte(
            id="botao_inventario",
            arquivo="button_inventory",
            nome="botão inventário",
            sufixo="_button_inventory",
            volume=((5, 6, 6, 11, 10, 10),),
        )
    )
    return tuple(partes)


def _estados():
    estados = []
    for face in ("floor", "wall", "ceiling"):
        for facing in FACINGS:
            for poder in ("false", "true"):
                parte = f"botao_{face}_{facing}" + ("_pressed" if poder == "true" else "")
                estados.append((f"face={face},facing={facing},powered={poder}", parte))
    return tuple(estados)


BOTAO = Forma(
    id="botao",
    nome="Botão",
    parent=PARENT_MODELO,
    partes=_partes(),
    bloco="_button",  # oak_button, stone_button
    usa_prefixo=True,
    estados=_estados(),
    # o item do vanilla usa block/<id>_inventory, que é a parte "botao_inventario": sem model extra
    item="",
)
