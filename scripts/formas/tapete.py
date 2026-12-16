"""Tapete (white_carpet, moss_carpet sem multipart): uma laje de 1 px no chão, como no vanilla
(0,0,0)-(16,1,16). O model é o mesmo para qualquer cor; o prefixo dá o id (white_carpet)."""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

TAPETE = Forma(
    id="tapete",
    nome="Tapete",
    parent=PARENT_MODELO,
    partes=(Parte(id="tapete", arquivo="carpet", nome="tapete", sufixo="_carpet", volume=((0, 0, 0, 16, 1, 16),)),),
    bloco="_carpet",  # white_carpet
    usa_prefixo=True,
    estados=(("", "tapete"),),
    item="tapete",
)
