"""Parede (blockstate multipart): o poste quando up=true, mais um lado baixo (low) ou alto (tall)
em cada direção. Como na escada e na cerca, cada lado é um model próprio (sem y/uvlock).

Medidas do vanilla: poste (4,0,4)-(12,16,12); lado baixo 6 px de largura e 14 de altura, lado alto
com 16, os dois indo da borda do bloco até 8 px dentro (por baixo do poste).
O model <bloco>_wall_inventory (usado pelo item) substitui o do vanilla e tem as mesmas medidas:
o poste e uma barra de 13 px de ponta a ponta.
"""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

LADOS = ("north", "east", "south", "west")


def _lado(lado, altura):
    return {
        "north": (5, 0, 0, 11, altura, 8),
        "south": (5, 0, 8, 11, altura, 16),
        "west": (0, 0, 5, 8, altura, 11),
        "east": (8, 0, 5, 16, altura, 11),
    }[lado]


def _partes():
    partes = [Parte(id="parede_poste", arquivo="wall/post", nome="parede poste", sufixo="_wall_post", volume=((4, 0, 4, 12, 16, 12),))]
    for tipo, sufixo, altura in (("low", "_wall_side", 14), ("tall", "_wall_side_tall", 16)):
        for lado in LADOS:
            partes.append(
                Parte(
                    id=f"parede_lado_{tipo}_{lado}",
                    arquivo=f"wall/side_{tipo}_{lado}",
                    nome=f"parede lado {tipo} {lado}",
                    sufixo=f"{sufixo}/{lado}",
                    volume=(_lado(lado, altura),),
                )
            )
    partes.append(
        Parte(
            id="parede_inventario",
            arquivo="wall/inventory",
            nome="parede inventário",
            sufixo="_wall_inventory",
            volume=((4, 0, 4, 12, 16, 12), (5, 0, 0, 11, 13, 16)),
        )
    )
    return tuple(partes)


PAREDE = Forma(
    id="parede",
    nome="Parede",
    parent=PARENT_MODELO,
    partes=_partes(),
    bloco="_wall",  # cobblestone_wall
    usa_prefixo=True,
    # poste só com up=true; os lados baixos e depois os altos, como no vanilla
    multipart=(
        ((("up", "true"),), "parede_poste"),
        *((((lado, "low"),), f"parede_lado_low_{lado}") for lado in LADOS),
        *((((lado, "tall"),), f"parede_lado_tall_{lado}") for lado in LADOS),
    ),
    # o item do vanilla usa block/<id>_inventory, que é a parte "parede_inventario": sem model extra
    item="",
)
