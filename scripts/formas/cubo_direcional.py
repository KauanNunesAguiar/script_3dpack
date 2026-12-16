"""Cubo direcional (fornalha, abóbora talhada, terracota vitrificada): um model só e o blockstate
gira em y conforme o facing, como no vanilla (north y 0, east y 90, south y 180, west y 270).

A face norte do model é a frente: dê a ela a textura da frente em "Textura desta face" e as outras
faces como quiser. Sem uvlock, as texturas de cima e de baixo giram junto (é o que a terracota
vitrificada precisa). Gera o mesmo id do cubo (furnace): marque um OU o outro.
Não cobre blocos com facing para cima e para baixo (dispenser, observer): esses precisam de um
model vertical próprio."""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

CUBO_DIRECIONAL = Forma(
    id="cubo_direcional",
    nome="Cubo direcional",
    parent=PARENT_MODELO,
    partes=(Parte(id="cubo_direcional", arquivo="block", nome="cubo direcional", sufixo=""),),
    bloco="",  # furnace
    estados=(
        ("facing=north", "cubo_direcional"),
        ("facing=east", "cubo_direcional"),
        ("facing=south", "cubo_direcional"),
        ("facing=west", "cubo_direcional"),
    ),
    rotacoes=(
        ("facing=east", (0, 90)),
        ("facing=south", (0, 180)),
        ("facing=west", (0, 270)),
    ),
    item="cubo_direcional",
)
