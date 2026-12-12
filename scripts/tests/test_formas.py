"""Confere as formas. Rode: python tests/test_formas.py"""

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from formas.registro import FORMAS, PARTES
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from nucleo.modelo import gerar_modelo

EPS = 1e-6


def faixa_y(parte):
    return min(c[1] for c in parte.volume), max(c[4] for c in parte.volume)


def montar():
    g = nova_grade()
    for z in range(1, 4):  # relevo que sai, na metade de cima da lateral (linhas 1 a 3)
        for x in range(2, 7):
            g[z][x] = 1.0
    for z in range(10, 13):  # relevo que sai, na metade de baixo (linhas 10 a 12)
        for x in range(9, 14):
            g[z][x] = 0.5
    for z in range(5, 7):  # recesso na metade de cima
        for x in range(2, 5):
            g[z][x] = -0.5
    for z in range(9, 12):  # recesso na metade de baixo
        for x in range(2, 5):
            g[z][x] = -1.0
    g[7][12] = 1.0  # linha 7 = última da metade de cima (y 8 a 9)
    g[8][12] = 1.0  # linha 8 = primeira da metade de baixo (y 7 a 8)
    return {f: "T" for f in FACES}, {"T": {"nome": "teste", "relevo": g}}


def modelo(forma, parte):
    faces, texturas = montar()
    return gerar_modelo(faces, texturas, parte, forma.parent)


def main():
    erros = []

    # registro: ids únicos, nomes únicos e blockstates que só apontam para partes existentes
    ids = [p.id for f in FORMAS.values() for p in f.partes]
    nomes = [p.nome for f in FORMAS.values() for p in f.partes]
    if len(set(ids)) != len(ids) or len(set(nomes)) != len(nomes):
        erros.append("ids ou nomes de partes repetidos")
    for f in FORMAS.values():
        for estado, pid in f.estados:
            if pid not in PARTES:
                erros.append(f"{f.id}: estado '{estado}' aponta para parte inexistente '{pid}'")

    slab = FORMAS["slab"]
    for parte in slab.partes:
        m = modelo(slab, parte)
        y0, y1 = faixa_y(parte)
        assert m["parent"] == slab.parent
        assert "textures" not in m, "o template não define texturas (quem define é o model do jogo)"
        bases = [e for e in m["elements"] if e["name"].startswith("base")]
        for el in m["elements"]:
            if el["name"].startswith(("base", "norte", "sul", "oeste", "leste")):
                if el["from"][1] < y0 - EPS or el["to"][1] > y1 + EPS:
                    erros.append(f"{parte.id}/{el['name']}: fora da faixa {y0}..{y1}")
        if abs(min(e["from"][1] for e in bases) - y0) > EPS or abs(max(e["to"][1] for e in bases) - y1) > EPS:
            erros.append(f"{parte.id}: a base não cobre y {y0}..{y1}")
        # a face do meio do bloco (y=8) não pode ter cullface
        for e in bases:
            for lado, cara in e["faces"].items():
                if lado == "up" and e["to"][1] == 8 and "cullface" in cara:
                    erros.append(f"{parte.id}/{e['name']}: up em y=8 com cullface")
                if lado == "down" and e["from"][1] == 8 and "cullface" in cara:
                    erros.append(f"{parte.id}/{e['name']}: down em y=8 com cullface")

    # cada metade do relevo lateral fica no seu slab; as linhas 7 e 8 (vizinhas do corte) também
    def norte(parte):
        return [e for e in modelo(slab, parte)["elements"] if e["name"].startswith("norte")]

    baixo, cima = norte(slab.partes[0]), norte(slab.partes[1])
    if not baixo or not cima:
        erros.append("cada slab deveria ter relevo lateral da sua metade")
    for lista, linha, nome in ((cima, 7, "cima"), (baixo, 8, "baixo")):
        if not any(e["faces"]["north"]["uv"][1] == linha for e in lista):
            erros.append(f"o pixel da linha {linha} deveria estar no slab {nome}")

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: registro consistente; slabs dentro das faixas, sem cullface no meio do bloco.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
