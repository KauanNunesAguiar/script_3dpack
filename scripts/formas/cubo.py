from formas.base import Forma
from nucleo.parte import CUBO_INTEIRO
from pack.caminhos import PARENT_MODELO

CUBO = Forma(
    id="cubo",
    nome="Cubo",
    parent=PARENT_MODELO,
    partes=(CUBO_INTEIRO,),
    bloco="",  # cobblestone
    estados=(("", "cubo"),),
    item="cubo",
)
