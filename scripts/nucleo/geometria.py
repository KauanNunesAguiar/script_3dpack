"""Cantos das faces das caixas e arredondamento de coordenadas."""

from nucleo.minecraft import EIXO_DO_LADO


def pontos_da_face(lado, de, para):
    """Os 4 cantos de uma face da caixa (lado = direção da face)."""
    eixo = EIXO_DO_LADO[lado]
    fixo = para[eixo] if lado in ("east", "up", "south") else de[eixo]
    a, b = [i for i in range(3) if i != eixo]
    cantos = []
    for va in (de[a], para[a]):
        for vb in (de[b], para[b]):
            p = [0, 0, 0]
            p[eixo], p[a], p[b] = fixo, va, vb
            cantos.append(p)
    return cantos


def girar_uv_180(uv):
    """UV de uma face cuja textura está girada 180°. As coordenadas ficam trocadas
    (u0 > u1, v0 > v1), que é como o jogo e o Blockbench espelham nos dois eixos."""
    u0, v0, u1, v1 = uv
    return arredonda([16 - u0, 16 - v0, 16 - u1, 16 - v1])


def arredonda(valores):
    """Arredonda para 4 casas; valores inteiros saem sem o ".0"."""
    return [int(v) if v == int(v) else v for v in (round(x, 4) for x in valores)]
