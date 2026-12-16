"""Neve em camadas (snow): 8 estados layers=1..8, cada um com um model de altura 2, 4... 16 px.
Nomes do vanilla: snow_height2 ... snow_height14. No vanilla a camada 8 usa o model do bloco de
neve (snow_block); aqui ela tem o próprio model snow_height16, um cubo, para a forma não depender
de outro bloco. O nome do projeto é "snow" (o id do bloco): o bloco de neve é outro projeto, cubo.
O item do vanilla usa snow_height2, que já é a parte da camada 1: sem model extra."""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

CAMADAS = range(1, 9)


def _partes():
    return tuple(
        Parte(
            id=f"neve_{n}",
            arquivo=f"snow/height{2 * n}",
            nome=f"neve {n} camada" + ("s" if n > 1 else ""),
            sufixo=f"_height{2 * n}",
            volume=((0, 0, 0, 16, 2 * n, 16),),
        )
        for n in CAMADAS
    )


NEVE = Forma(
    id="neve",
    nome="Neve (camadas)",
    parent=PARENT_MODELO,
    partes=_partes(),
    bloco="",  # snow
    estados=tuple((f"layers={n}", f"neve_{n}") for n in CAMADAS),
    item="",
)
