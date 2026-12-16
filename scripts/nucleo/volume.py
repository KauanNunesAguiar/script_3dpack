"""Volume de uma parte (união de caixas) e as superfícies que ele expõe.

Cada superfície exposta, em cada direção (norte, cima...), é um "patch": o plano onde ela
está (posição ao longo da normal) e uma máscara dos pixels da textura daquela direção que
caem nela. O relevo pintado em um pixel vale para o patch que contém o pixel.

No cubo, cada face tem um patch que cobre a textura inteira. Num slab de baixo, as laterais
só cobrem as linhas de baixo e o "up" fica em y=8. Numa escada, a textura de oeste se divide
entre a frente do degrau baixo (x=0) e o espelho do degrau alto (x=8).

Bordas fora da grade de pixels (0,5 px) entram: o patch cobre todo pixel que a superfície toca.
"""

import math
from dataclasses import dataclass
from functools import lru_cache

from nucleo.minecraft import EIXO_DO_LADO, FACES, NORMAL, PROJECAO, TAMANHO


@dataclass(frozen=True)
class Patch:
    plano: float  # posição da superfície ao longo do eixo da face (0 e 16 = borda do bloco)
    mascara: tuple  # TAMANHO linhas (v) de TAMANHO booleanos (u)


def cortes_do_volume(volume):
    """Coordenadas ordenadas onde há borda do bloco ou de alguma caixa, em cada eixo."""
    eixos = [{0.0, 16.0} for _ in range(3)]
    for caixa in volume:
        for e in range(3):
            eixos[e].add(float(caixa[e]))
            eixos[e].add(float(caixa[e + 3]))
    return [sorted(e) for e in eixos]


def _dentro(volume, ponto):
    return any(all(c[e] < ponto[e] < c[e + 3] for e in range(3)) for c in volume)


def celulas_solidas(volume, cortes):
    """Células da grade de cortes que estão dentro do volume (o centro decide)."""
    xs, ys, zs = cortes
    return {
        (i, j, k)
        for i in range(len(xs) - 1)
        for j in range(len(ys) - 1)
        for k in range(len(zs) - 1)
        if _dentro(
            volume,
            ((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, (zs[k] + zs[k + 1]) / 2),
        )
    }


def _pixel(x, para_cima):
    """Pixel da textura que a borda x alcança. Borda na grade vale ela mesma; borda fracionada
    (a placa de pressão afundada tem 0,5 px de altura) alcança o pixel que ela corta:
    o mínimo arredonda para baixo e o máximo para cima."""
    r = round(x)
    if abs(x - r) < 1e-6:
        return r
    return math.ceil(x) if para_cima else math.floor(x)


@lru_cache(maxsize=None)
def patches_do_volume(volume):
    """{face: (Patch, ...)} do volume. volume = tupla de caixas (x0, y0, z0, x1, y1, z1)."""
    cortes = cortes_do_volume(volume)
    solidas = celulas_solidas(volume, cortes)
    mascaras = {}  # (face, plano) -> máscara
    for cel in solidas:
        limites = [(cortes[e][cel[e]], cortes[e][cel[e] + 1]) for e in range(3)]
        for d in FACES:
            if tuple(cel[e] + NORMAL[d][e] for e in range(3)) in solidas:
                continue  # encostada em outra parte do volume: não aparece
            eixo = EIXO_DO_LADO[d]
            plano = limites[eixo][1] if d in ("east", "up", "south") else limites[eixo][0]
            a, b = [e for e in range(3) if e != eixo]
            us, vs = [], []
            for pa in limites[a]:
                for pb in limites[b]:
                    p = [0.0, 0.0, 0.0]
                    p[eixo], p[a], p[b] = plano, pa, pb
                    u, v = PROJECAO[d](*p)
                    us.append(u)
                    vs.append(v)
            u0, u1 = _pixel(min(us), False), _pixel(max(us), True)
            v0, v1 = _pixel(min(vs), False), _pixel(max(vs), True)
            mascara = mascaras.setdefault(
                (d, plano), [[False] * TAMANHO for _ in range(TAMANHO)]
            )
            for v in range(v0, v1):
                for u in range(u0, u1):
                    mascara[v][u] = True
    resultado = {f: [] for f in FACES}
    for (d, plano), m in sorted(mascaras.items()):
        resultado[d].append(Patch(plano, tuple(tuple(linha) for linha in m)))
    return {f: tuple(ps) for f, ps in resultado.items()}
