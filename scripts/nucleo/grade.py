"""Grades de relevo: uma matriz 16x16 com a altura (em px) de cada pixel da textura."""

from nucleo.minecraft import TAMANHO


def nova_grade():
    return [[0.0] * TAMANHO for _ in range(TAMANHO)]


def altura_em(grade, x, z):
    """Valor da grade em (x, z). Fora da textura conta como 0."""
    if 0 <= x < TAMANHO and 0 <= z < TAMANHO:
        return grade[z][x]
    return 0.0


def girar_180(grade):
    """A grade girada 180°: o pixel (x, z) vai para (15 - x, 15 - z)."""
    return [linha[::-1] for linha in grade[::-1]]


def parte_positiva(grade):
    return [[h if h > 0 else 0.0 for h in linha] for linha in grade]


def parte_negativa(grade, passo=None):
    """Profundidades dos recessos, sempre positivas (0 = sem recesso).
    Com passo, cada profundidade é arredondada para múltiplo do passo (mínimo 1 passo).
    """

    def profundidade(h):
        if h >= 0:
            return 0.0
        d = -h
        if passo:
            d = max(passo, round(d / passo) * passo)
        return round(d, 4)

    return [[profundidade(h) for h in linha] for linha in grade]


def recortar_mascara(grade, mascara):
    """Zera os pixels que não fazem parte da superfície (mascara[v][u] falso)."""
    return [
        [h if mascara[z][x] else 0.0 for x, h in enumerate(linha)]
        for z, linha in enumerate(grade)
    ]


def tem_relevo(relevo):
    return any(h != 0 for linha in relevo for h in linha)
