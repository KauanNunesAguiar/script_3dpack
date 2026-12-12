"""Confere as 24 partes da escada e a tabela do blockstate. Rode: python tests/test_escadas.py"""

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from formas.registro import FORMAS
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from nucleo.modelo import gerar_modelo
from nucleo.volume import patches_do_volume

ESCADA = FORMAS["escada"]

# o que cada estado do jogo deve usar (metade de baixo; a de cima é igual com prefixo top_)
ESPERADO = {
    "straight": dict(east="east", west="west", south="south", north="north"),
    "outer_right": dict(east="outer_se", west="outer_nw", south="outer_sw", north="outer_ne"),
    "outer_left": dict(east="outer_ne", west="outer_sw", south="outer_se", north="outer_nw"),
    "inner_right": dict(east="inner_nw", west="inner_se", south="inner_ne", north="inner_sw"),
    "inner_left": dict(east="inner_sw", west="inner_ne", south="inner_nw", north="inner_se"),
}


def ocupado(caixas, p):
    return any(c[0] < p[0] < c[3] and c[1] < p[1] < c[4] and c[2] < p[2] < c[5] for c in caixas)


def main():
    erros = []
    partes = {p.id: p for p in ESCADA.partes}
    if len(partes) != 24:
        erros.append(f"esperava 24 partes, tem {len(partes)}")

    # tabela do blockstate
    esperado = {
        f"facing={f},half={h},shape={s}": f"escada_{pref}{m}"
        for h, pref in (("bottom", ""), ("top", "top_"))
        for s, por_lado in ESPERADO.items()
        for f, m in por_lado.items()
    }
    if dict(ESCADA.estados) != esperado:
        erros.append("a tabela de estados da escada não bate com a esperada")

    # geometria sem relevo: a base cobre exatamente o volume (conferido a cada 1 px)
    faces = {f: "T" for f in FACES}
    liso = {"T": {"nome": "t", "relevo": nova_grade()}}
    for parte in ESCADA.partes:
        caixas = [tuple(e["from"]) + tuple(e["to"]) for e in gerar_modelo(faces, liso, parte, "p")["elements"]]
        for x in range(16):
            for y in range(16):
                for z in range(16):
                    p = (x + 0.5, y + 0.5, z + 0.5)
                    if ocupado(caixas, p) != ocupado(parte.volume, p):
                        erros.append(f"{parte.id}: voxel {p} diferente do volume")
                        break

    # cada pixel de cada face pertence a no máximo um patch (senão a arte seria ambígua)
    for parte in ESCADA.partes:
        for f in FACES:
            cobertos = [[0] * 16 for _ in range(16)]
            for patch in patches_do_volume(parte.volume)[f]:
                for v in range(16):
                    for u in range(16):
                        cobertos[v][u] += patch.mascara[v][u]
            if any(n > 1 for linha in cobertos for n in linha):
                erros.append(f"{parte.id}/{f}: pixel em mais de um patch")

    # a frente do degrau baixo e o espelho do degrau alto dividem a textura de oeste
    reta = partes["escada_east"]
    oeste = patches_do_volume(reta.volume)["west"]
    if sorted(p.plano for p in oeste) != [0, 8]:
        erros.append(f"escada east: planos da face oeste {[p.plano for p in oeste]} (esperado 0 e 8)")
    for p in oeste:
        linhas = {v for v in range(16) if any(p.mascara[v])}
        esperado_linhas = set(range(8, 16)) if p.plano == 0 else set(range(0, 8))
        if linhas != esperado_linhas:
            erros.append(f"escada east/oeste plano {p.plano}: linhas {sorted(linhas)}")

    if erros:
        print("FALHOU:")
        for e in erros[:15]:
            print(" -", e)
        return 1
    print("OK: 24 partes, tabela do blockstate, volumes exatos e superfícies sem ambiguidade.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
