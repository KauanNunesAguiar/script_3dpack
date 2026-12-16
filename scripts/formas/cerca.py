"""Cerca (blockstate multipart): o poste sempre, mais uma barra (duas ripas) em cada lado com
north/east/south/west = true. Como na escada, cada lado é um model próprio (sem y/uvlock no
blockstate), para a arte de cada face ficar sempre na mesma direção do mundo.

Medidas do vanilla: poste (6,0,6)-(10,16,10); barras de 2 px de largura, ripas em y 12-15 e 6-9,
indo da borda do bloco até 9 px dentro. O model oak_fence_inventory (usado pelo item) substitui o
do vanilla e tem as mesmas medidas, menos os 2 px que o vanilla põe além das bordas do bloco
(uma parte não pode sair do bloco).
"""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

LADOS = ("north", "east", "south", "west")


def _ripas(lado):
    """As duas ripas do lado indicado, da borda do bloco até 9 px dentro (entram no poste)."""
    caixas = []
    for y0, y1 in ((12, 15), (6, 9)):
        caixas.append(
            {
                "north": (7, y0, 0, 9, y1, 9),
                "south": (7, y0, 7, 9, y1, 16),
                "west": (0, y0, 7, 9, y1, 9),
                "east": (7, y0, 7, 16, y1, 9),
            }[lado]
        )
    return tuple(caixas)


def _partes():
    partes = [Parte(id="cerca_poste", arquivo="fence/post", nome="cerca poste", sufixo="_fence_post", volume=((6, 0, 6, 10, 16, 10),))]
    for lado in LADOS:
        partes.append(
            Parte(
                id=f"cerca_lado_{lado}",
                arquivo=f"fence/side_{lado}",
                nome=f"cerca lado {lado}",
                sufixo=f"_fence_side/{lado}",
                volume=_ripas(lado),
            )
        )
    partes.append(
        Parte(
            id="cerca_inventario",
            arquivo="fence/inventory",
            nome="cerca inventário",
            sufixo="_fence_inventory",
            volume=((6, 0, 0, 10, 16, 4), (6, 0, 12, 10, 16, 16), (7, 12, 0, 9, 15, 16), (7, 6, 0, 9, 9, 16)),
        )
    )
    return tuple(partes)


CERCA = Forma(
    id="cerca",
    nome="Cerca",
    parent=PARENT_MODELO,
    partes=_partes(),
    bloco="_fence",  # oak_fence
    usa_prefixo=True,
    # o poste sempre; cada lado com <lado>=true ganha a sua barra
    multipart=(((), "cerca_poste"),) + tuple((((lado, "true"),), f"cerca_lado_{lado}") for lado in LADOS),
    # o item do vanilla usa block/<id>_inventory, que é a parte "cerca_inventario": sem model extra
    item="",
)
