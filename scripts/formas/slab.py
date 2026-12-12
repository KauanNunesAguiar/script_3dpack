from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_SLAB

# o slab de baixo usa as linhas de baixo da textura lateral (y 0 a 8) e o de cima, as de cima
# (y 8 a 16). Nomes no padrão do vanilla: cobblestone_slab (baixo) e cobblestone_slab_top.
SLAB = Forma(
    id="slab",
    nome="Slab",
    parent=PARENT_SLAB,
    partes=(
        Parte(
            id="slab_baixo",
            arquivo="slab_bot",
            nome="slab de baixo",
            sufixo="_slab",
            volume=((0, 0, 0, 16, 8, 16),),
        ),
        Parte(
            id="slab_cima",
            arquivo="slab_top",
            nome="slab de cima",
            sufixo="_slab_top",
            volume=((0, 8, 0, 16, 16, 16),),
        ),
    ),
    bloco="_slab",  # cobblestone_slab, oak_slab
    usa_prefixo=True,
    # o slab duplo é o cubo do mesmo bloco (cobblestone)
    estados=(
        ("type=bottom", "slab_baixo"),
        ("type=top", "slab_cima"),
        ("type=double", "cubo"),
    ),
    item="slab_baixo",
)
