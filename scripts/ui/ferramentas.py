"""Ferramentas de edição sobre a textura e o relevo: balde, preencher, inverter, espelhar,
girar e retângulo."""

from PIL import Image

from nucleo.minecraft import TAMANHO


def alvos_do_balde(imagem, x, z, contiguo):
    """Pixels com a mesma cor do clicado. Contíguo = só os que estão ligados ao clique."""
    pixels = imagem.load()
    cor = pixels[x, z]
    if not contiguo:
        return [
            (a, b)
            for b in range(TAMANHO)
            for a in range(TAMANHO)
            if pixels[a, b] == cor
        ]
    pilha, visto, saida = [(x, z)], {(x, z)}, []
    while pilha:
        a, b = pilha.pop()
        saida.append((a, b))
        for na, nb in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
            if (
                0 <= na < TAMANHO
                and 0 <= nb < TAMANHO
                and (na, nb) not in visto
                and pixels[na, nb] == cor
            ):
                visto.add((na, nb))
                pilha.append((na, nb))
    return saida


def preencher(grade, valor):
    """Altera a grade in place: todos os pixels recebem o mesmo valor."""
    for z in range(TAMANHO):
        for x in range(TAMANHO):
            grade[z][x] = valor


def inverter(grade):
    """Altera a grade in place: troca positivo por negativo."""
    for z in range(TAMANHO):
        for x in range(TAMANHO):
            grade[z][x] = -grade[z][x]


def espelhar_imagem(imagem, horizontal):
    if horizontal:
        return imagem.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return imagem.transpose(Image.Transpose.FLIP_TOP_BOTTOM)


def girar_imagem(imagem):
    return imagem.transpose(Image.Transpose.ROTATE_270)


def espelhar(grade, imagem, horizontal):
    """Devolve (nova_grade, nova_imagem) espelhadas na horizontal ou na vertical."""
    if horizontal:
        nova = [linha[::-1] for linha in grade]
    else:
        nova = [linha[:] for linha in grade[::-1]]
    return nova, espelhar_imagem(imagem, horizontal)


def girar(grade, imagem):
    """Gira 90° no sentido horário. Devolve (nova_grade, nova_imagem)."""
    n = TAMANHO
    nova = [[grade[n - 1 - x][z] for x in range(n)] for z in range(n)]
    return nova, girar_imagem(imagem)


def preencher_retangulo(grade, x0, z0, x1, z1, valor):
    """Pinta o retângulo entre dois pixels (incluídos). Devolve True se algo mudou."""
    xa, xb = sorted((x0, x1))
    za, zb = sorted((z0, z1))
    mudou = False
    for z in range(za, zb + 1):
        for x in range(xa, xb + 1):
            if grade[z][x] != valor:
                grade[z][x] = valor
                mudou = True
    return mudou
