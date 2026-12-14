"""Confere que dois blocos lado a lado não têm faces coplanares de mesmo sentido expostas
(o pisca, ou z-fighting): cubo, slab e escada vizinhos, com o relevo das laterais entrando no
espaço do vizinho. Rode: python tests/test_pisca.py"""

import itertools
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

import nucleo.relevo as relevo
from formas.registro import FORMAS
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from nucleo.motor import gerar_elementos
from nucleo.parte import CUBO_INTEIRO

EIXO = {"west": (0, -1), "east": (0, 1), "down": (1, -1), "up": (1, 1), "north": (2, -1), "south": (2, 1)}
DESLOCAMENTO = {"east": (1, 0, 0), "south": (0, 0, 1)}
OPOSTO = {"east": "west", "south": "north"}


def grades():
    sorteio = random.Random(7)
    aleatoria = [[sorteio.choice([0, 0, 0.5, 1.0]) for _ in range(16)] for _ in range(16)]
    linhas, colunas = nova_grade(), nova_grade()
    for i in (3, 7, 8, 12):
        for k in range(16):
            linhas[i][k] = 1.0
            colunas[k][i] = 1.0
    return [aleatoria, linhas, colunas]


def elementos(parte, grade):
    tex = {f: "#all" for f in FACES}
    return gerar_elementos({f: "A" for f in FACES}, {"A": {"relevo": grade}}, tex, parte)[0]


def caixas_e_faces(els, desloc, cheio_vizinho):
    """Caixas do mundo e faces visíveis: (eixo, coordenada, intervalo a, intervalo b, sentido)."""
    caixas, faces = [], []
    for el in els:
        de = [el["from"][i] + desloc[i] * 16 for i in range(3)]
        para = [el["to"][i] + desloc[i] * 16 for i in range(3)]
        caixas.append((de, para))
        for lado, cara in el["faces"].items():
            eixo, sentido = EIXO[lado]
            if cara.get("cullface") and cheio_vizinho.get(cara["cullface"]):
                continue  # o jogo esconde a face quando o vizinho é um bloco cheio
            outros = [i for i in range(3) if i != eixo]
            coord = para[eixo] if sentido > 0 else de[eixo]
            faces.append((eixo, coord, (de[outros[0]], para[outros[0]]), (de[outros[1]], para[outros[1]]), sentido, outros))
    return caixas, faces


def sobrepoe(a, b):
    return min(a[1], b[1]) - max(a[0], b[0]) > 1e-6


def pares_que_piscam(parte_a, parte_b, grade, direcao, cheio_a, cheio_b):
    caixas_a, faces_a = caixas_e_faces(elementos(parte_a, grade), (0, 0, 0), {direcao: cheio_b})
    caixas_b, faces_b = caixas_e_faces(elementos(parte_b, grade), DESLOCAMENTO[direcao], {OPOSTO[direcao]: cheio_a})
    caixas = caixas_a + caixas_b
    ruins = 0
    for x, y in itertools.product(faces_a, faces_b):
        if x[0] != y[0] or abs(x[1] - y[1]) > 1e-4 or x[4] != y[4] or not sobrepoe(x[2], y[2]) or not sobrepoe(x[3], y[3]):
            continue
        ponto = [0.0, 0.0, 0.0]  # logo à frente da face, no meio da sobreposição
        ponto[x[0]] = x[1] + 0.01 * x[4]
        for i, (a, b) in zip(x[5], ((x[2], y[2]), (x[3], y[3]))):
            ponto[i] = (max(a[0], b[0]) + min(a[1], b[1])) / 2
        escondida = any(all(de[i] + 1e-6 < ponto[i] < para[i] - 1e-6 for i in range(3)) for de, para in caixas)
        ruins += not escondida  # dentro de um sólido ninguém vê
    return ruins


def casos():
    slab = FORMAS["slab"].partes[0]
    escada = FORMAS["escada"].partes[0]
    return [
        ("cubo|slab", CUBO_INTEIRO, slab, True, False),
        ("slab|cubo", slab, CUBO_INTEIRO, False, True),
        ("slab|slab", slab, slab, False, False),
        ("escada|escada", escada, escada, False, False),
        ("cubo|escada", CUBO_INTEIRO, escada, True, False),
    ]


def total(grade_lista=None):
    soma = {}
    for grade in grade_lista or grades():
        for nome, a, b, cheio_a, cheio_b in casos():
            for direcao in DESLOCAMENTO:
                soma[(nome, direcao)] = soma.get((nome, direcao), 0) + pares_que_piscam(a, b, grade, direcao, cheio_a, cheio_b)
    return soma


def main():
    erros = []
    for (nome, direcao), n in total().items():
        if n:
            erros.append(f"{nome} ({direcao}): {n} pares de faces coplanares expostas")

    # a conferência tem de enxergar o problema: sem o recuo, o relevo pisca
    original = relevo.EPS_RELEVO
    relevo.EPS_RELEVO = (0.0, 0.0, 0.0)
    try:
        sem_recuo = sum(total([grades()[0]]).values())
    finally:
        relevo.EPS_RELEVO = original
    if sem_recuo == 0:
        erros.append("sem o recuo (EPS_RELEVO = 0) a conferência deveria achar faces coplanares")

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: sem faces coplanares expostas entre cubo, slab e escada vizinhos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
