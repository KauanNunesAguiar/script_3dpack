"""Cubo com giro aleatório (stone, dirt, sand, netherrack...): o blockstate tem quatro entradas
do mesmo model, com y 0, 90, 180 e 270, e o jogo sorteia uma por bloco colocado, para a
textura não repetir em padrão. Com variações de textura, cada variação também ganha os quatro giros
(o peso dela vale para os quatro). Gera o mesmo id do cubo: marque um OU o outro."""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

CUBO_GIRO = Forma(
    id="cubo_giro",
    nome="Cubo com giro",
    parent=PARENT_MODELO,
    partes=(Parte(id="cubo_giro", arquivo="block", nome="cubo com giro", sufixo=""),),
    bloco="",  # stone
    estados=(("", "cubo_giro"),),
    giro_aleatorio=True,
    item="cubo_giro",
)
