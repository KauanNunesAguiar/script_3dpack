"""Placa de pressão: dois models, solta (1 px de altura) e pressionada (0,5 px), como no vanilla.
O blockstate escolhe pelo estado powered. Vale para todas as madeiras e pedras (oak_pressure_plate,
stone_pressure_plate...). Nomes do vanilla: oak_pressure_plate e oak_pressure_plate_down."""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

PLACA_PRESSAO = Forma(
    id="placa_pressao",
    nome="Placa de pressão",
    parent=PARENT_MODELO,
    partes=(
        Parte(
            id="placa_solta",
            arquivo="pressure_plate",
            nome="placa de pressão solta",
            sufixo="_pressure_plate",
            volume=((1, 0, 1, 15, 1, 15),),
        ),
        Parte(
            id="placa_pressionada",
            arquivo="pressure_plate_down",
            nome="placa de pressão pressionada",
            sufixo="_pressure_plate_down",
            volume=((1, 0, 1, 15, 0.5, 15),),
        ),
    ),
    bloco="_pressure_plate",  # oak_pressure_plate
    usa_prefixo=True,
    estados=(
        ("powered=false", "placa_solta"),
        ("powered=true", "placa_pressionada"),
    ),
    item="placa_solta",
)
