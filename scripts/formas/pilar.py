from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

# Pilar no estilo do vanilla (oak_log): um model vertical e um horizontal, e o blockstate gira o
# horizontal nos eixos z (x 90) e x (x 90, y 90). O horizontal tem a face "up" girada 180°, como o
# cube_column_horizontal, para a ponta ficar certa depois da rotação.
# O pilar gera o mesmo id do cubo (oak_log): marque um OU o outro.
# Texturas: a primeira (a dos lados, também a partícula) e a da ponta, em cima e embaixo.
PILAR = Forma(
    id="pilar",
    nome="Pilar",
    parent=PARENT_MODELO,
    partes=(
        Parte(id="pilar_vertical", arquivo="pillar", nome="pilar vertical", sufixo=""),
        Parte(
            id="pilar_horizontal",
            arquivo="pillar_horizontal",
            nome="pilar horizontal",
            sufixo="_horizontal",
            faces_giradas=("up",),
        ),
    ),
    bloco="",  # oak_log
    estados=(
        ("axis=y", "pilar_vertical"),
        ("axis=z", "pilar_horizontal"),
        ("axis=x", "pilar_horizontal"),
    ),
    rotacoes=(
        ("axis=z", (90, 0)),
        ("axis=x", (90, 90)),
    ),
    item="pilar_vertical",
)
