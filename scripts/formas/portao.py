"""Portão de cerca: 12 partes, cada uma um model próprio (sem y/uvlock no blockstate).

Fechado, o portão é simétrico: facing north e south usam o mesmo model ("ns") e east e west o
mesmo model girado 90° ("ew"). Aberto, as folhas se abrem para o lado do facing, então cada
facing tem o seu. Cada um tem a versão in_wall (encostado numa parede), 3 px mais baixa.

Medidas do vanilla: postes (0,5,7)-(2,16,9) e (14,5,7)-(16,16,9), trava (6,6,7)-(10,15,9) e
as ripas em y 6-9 e 12-15. Aberto (facing south), as folhas giram para z 9 a 15.
Nomes: oak_fence_gate/<posição>; o item usa block/oak_fence_gate, gerado a partir do portão
fechado (ns).
"""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_MODELO

FACINGS = ("north", "east", "south", "west")

FECHADO = (
    (0, 5, 7, 2, 16, 9),
    (14, 5, 7, 16, 16, 9),
    (6, 6, 7, 10, 15, 9),
    (2, 6, 7, 6, 9, 9),
    (10, 6, 7, 14, 9, 9),
    (2, 12, 7, 6, 15, 9),
    (10, 12, 7, 14, 15, 9),
)
# aberto, no facing=south (folhas para o lado de +z)
ABERTO = (
    (0, 5, 7, 2, 16, 9),
    (14, 5, 7, 16, 16, 9),
    (0, 6, 13, 2, 15, 15),
    (14, 6, 13, 16, 15, 15),
    (0, 6, 9, 2, 9, 13),
    (14, 6, 9, 16, 9, 13),
    (0, 12, 9, 2, 15, 13),
    (14, 12, 9, 16, 15, 13),
)
# quantas vezes girar 90° no sentido horário (visto de cima) a partir do facing=south
GIROS = {"south": 0, "west": 1, "north": 2, "east": 3}


def _girar(caixa, vezes):
    x0, y0, z0, x1, y1, z1 = caixa
    for _ in range(vezes % 4):  # (x, z) -> (16 - z, x)
        x0, z0, x1, z1 = 16 - z1, x0, 16 - z0, x1
    return (x0, y0, z0, x1, y1, z1)


def _baixar(caixas, dy):
    return tuple((x0, y0 - dy, z0, x1, y1 - dy, z1) for x0, y0, z0, x1, y1, z1 in caixas)


def _partes():
    partes = []
    for na_parede in (False, True):
        dy = 3 if na_parede else 0
        prefixo = "wall_" if na_parede else ""
        for eixo, vezes in (("ns", 0), ("ew", 1)):
            partes.append(
                _parte(f"{prefixo}closed_{eixo}", _baixar(tuple(_girar(c, vezes) for c in FECHADO), dy))
            )
        for facing in FACINGS:
            caixas = tuple(_girar(c, GIROS[facing]) for c in ABERTO)
            partes.append(_parte(f"{prefixo}open_{facing}", _baixar(caixas, dy)))
    return tuple(partes)


def _parte(nome, volume):
    return Parte(
        id=f"portao_{nome}",
        arquivo=f"fence_gate/{nome}",
        nome=f"portão {nome}",
        sufixo=f"_fence_gate/{nome}",
        volume=volume,
    )


def _estados():
    estados = []
    for facing in FACINGS:
        for na_parede in ("false", "true"):
            for aberto in ("false", "true"):
                prefixo = "wall_" if na_parede == "true" else ""
                if aberto == "true":
                    parte = f"portao_{prefixo}open_{facing}"
                else:
                    parte = f"portao_{prefixo}closed_{'ns' if facing in ('north', 'south') else 'ew'}"
                estados.append((f"facing={facing},in_wall={na_parede},open={aberto}", parte))
    return tuple(estados)


PORTAO = Forma(
    id="portao",
    nome="Portão",
    parent=PARENT_MODELO,
    partes=_partes(),
    bloco="_fence_gate",  # oak_fence_gate
    usa_prefixo=True,
    estados=_estados(),
    item="portao_closed_ns",
)
