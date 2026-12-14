"""Uma Parte é um arquivo de model: o volume que ele ocupa e como se chama.

O volume é uma união de caixas (x0, y0, z0, x1, y1, z1), em px. Cubo e slab têm uma caixa;
a escada tem a laje e até quatro cantos altos. Parede e cerca vão usar o mesmo mecanismo.
"""

from dataclasses import dataclass

Volume = tuple  # tupla de caixas (x0, y0, z0, x1, y1, z1)

CUBO_VOLUME = ((0, 0, 0, 16, 16, 16),)


@dataclass(frozen=True)
class Parte:
    id: str  # único entre todas as formas: "cubo", "slab_baixo", "escada_east"...
    arquivo: str  # template em model_templates/.../<bloco>/: "block", "slab_bot", "stairs/east"
    nome: str = ""  # como aparece na interface (único)
    sufixo: str = ""  # sufixo do model do jogo: "" -> cobblestone, "_slab" -> cobblestone_slab
    volume: Volume = CUBO_VOLUME
    # faces cuja textura é girada 180° neste model (o "rotation": 180 do vanilla). O pilar
    # horizontal gira a face "up", para a textura da ponta ficar certa depois da rotação do blockstate.
    faces_giradas: tuple = ()


CUBO_INTEIRO = Parte(id="cubo", arquivo="block", nome="cubo")
