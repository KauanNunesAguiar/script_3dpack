"""Escada: 24 partes (12 orientações x metade de baixo e de cima), uma para cada model
que o blockstate pode escolher. Como cada orientação é um model próprio (sem y/x/uvlock
no blockstate), a arte de cada face fica sempre na mesma direção do mundo.

Nomes (como no vanilla): reto = lado do degrau alto (east, west, south, north);
outer_xx = só o canto xx é alto; inner_xx = tudo é alto, menos o canto xx (o vão).
"""

from formas.base import Forma
from nucleo.parte import Parte
from pack.caminhos import PARENT_ESCADA

# cantos: (x0, z0, x1, z1) de cada quadrante do bloco (leste = +x, sul = +z)
QUADRANTES = {"ne": (8, 0, 16, 8), "nw": (0, 0, 8, 8), "se": (8, 8, 16, 16), "sw": (0, 8, 8, 16)}
LADO_ALTO = {"east": ("ne", "se"), "west": ("nw", "sw"), "south": ("se", "sw"), "north": ("ne", "nw")}

ORIENTACOES = (
    [(lado, qs) for lado, qs in LADO_ALTO.items()]
    + [(f"outer_{q}", (q,)) for q in QUADRANTES]
    + [(f"inner_{q}", tuple(o for o in QUADRANTES if o != q)) for q in QUADRANTES]
)


def _volume(quadrantes, topo):
    """Laje inteira + os cantos altos. Na metade de cima tudo vira de cabeça para baixo."""
    laje, (y0, y1) = ((0, 8, 0, 16, 16, 16), (0, 8)) if topo else ((0, 0, 0, 16, 8, 16), (8, 16))
    caixas = [laje]
    for q in quadrantes:
        x0, z0, x1, z1 = QUADRANTES[q]
        caixas.append((x0, y0, z0, x1, y1, z1))
    return tuple(caixas)


def _partes():
    partes = []
    for topo in (False, True):
        for orientacao, quadrantes in ORIENTACOES:
            modelo = ("top_" if topo else "") + orientacao
            partes.append(
                Parte(
                    id=f"escada_{modelo}",
                    arquivo=f"stairs/{modelo}",
                    nome=f"escada {modelo}",
                    sufixo=f"_stairs/{modelo}",
                    volume=_volume(quadrantes, topo),
                )
            )
    return tuple(partes)


# ----- blockstate: que model usar para cada facing/half/shape -----

HORARIO = ["north", "east", "south", "west"]  # sentido horário, visto de cima


def _direita(lado):
    return HORARIO[(HORARIO.index(lado) + 1) % 4]


def _esquerda(lado):
    return HORARIO[(HORARIO.index(lado) - 1) % 4]


def _oposto(lado):
    return HORARIO[(HORARIO.index(lado) + 2) % 4]


def _canto(a, b):
    """Canto entre dois lados perpendiculares: ("east", "north") -> "ne"."""
    ns, lo = (a, b) if a in ("north", "south") else (b, a)
    return ns[0] + lo[0]


def _modelo_do_estado(facing, shape):
    """Costas da escada = facing. Na direita (ou esquerda) de quem sobe fica o canto."""
    if shape == "straight":
        return facing
    if shape == "outer_right":  # só o canto das costas com a direita é alto
        return "outer_" + _canto(facing, _direita(facing))
    if shape == "outer_left":
        return "outer_" + _canto(facing, _esquerda(facing))
    if shape == "inner_right":  # o vão fica na frente, do lado esquerdo
        return "inner_" + _canto(_oposto(facing), _esquerda(facing))
    return "inner_" + _canto(_oposto(facing), _direita(facing))  # inner_left


def _estados():
    saida = []
    for half in ("bottom", "top"):
        for shape in ("straight", "outer_right", "outer_left", "inner_right", "inner_left"):
            for facing in ("east", "west", "south", "north"):
                modelo = ("top_" if half == "top" else "") + _modelo_do_estado(facing, shape)
                saida.append((f"facing={facing},half={half},shape={shape}", f"escada_{modelo}"))
    return tuple(saida)


ESCADA = Forma(
    id="escada",
    nome="Escada",
    parent=PARENT_ESCADA,
    partes=_partes(),
    bloco="_stairs",  # cobblestone_stairs, oak_stairs
    usa_prefixo=True,
    estados=_estados(),
    item="escada_east",  # o item é a escada reta, como no vanilla
)
