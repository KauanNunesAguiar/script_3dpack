"""Confere o tapete e a neve em camadas. Rode: python tests/test_camadas.py"""

import json
import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from formas.registro import FORMAS, PARTES
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from nucleo.modelo import gerar_modelo
from pack.blockstate import montar_blockstate
from pack.escritor import escrever_bloco, opcoes_dos_modelos
from pack.nomes import NomesDoBloco

TAPETE, NEVE = FORMAS["tapete"], FORMAS["neve"]


def tex(nome, relevo=None):
    return {"nome": nome, "relevo": relevo or nova_grade(), "imagem": Image.new("RGBA", (16, 16), (240, 240, 240, 255))}


def testar(erros):
    nomes = NomesDoBloco("white_carpet", "white", "carpet")
    bs = montar_blockstate(TAPETE, opcoes_dos_modelos(nomes))["variants"]
    if bs != {"": {"model": "minecraft:block/white_carpet"}}:
        erros.append(f"blockstate do tapete: {bs}")
    if TAPETE.partes[0].volume != ((0, 0, 0, 16, 1, 16),):
        erros.append("altura do tapete")

    nomes = NomesDoBloco("snow", "snow", "snow")
    bs = montar_blockstate(NEVE, opcoes_dos_modelos(nomes))["variants"]
    esperado = {f"layers={n}": {"model": f"minecraft:block/snow_height{2 * n}"} for n in range(1, 9)}
    if bs != esperado:
        erros.append(f"blockstate da neve: {bs}")
    alturas = [p.volume[0][4] for p in NEVE.partes]
    if alturas != [2, 4, 6, 8, 10, 12, 14, 16] or any(p.volume[0][:3] != (0, 0, 0) for p in NEVE.partes):
        erros.append(f"alturas da neve: {alturas}")
    # a camada 8 é um cubo: o modelo gerado é o de um bloco inteiro
    faces, texturas = {f: "T" for f in FACES}, {"T": tex("snow")}
    m = gerar_modelo(faces, texturas, PARTES["neve_8"], NEVE.parent)
    if [(e["from"], e["to"]) for e in m["elements"]] != [([0, 0, 0], [16, 16, 16])]:
        erros.append("a camada 8 deveria ser um cubo")
    m = gerar_modelo(faces, texturas, PARTES["neve_1"], NEVE.parent)
    b = m["elements"][0]
    if (b["from"], b["to"]) != ([0, 0, 0], [16, 2, 16]) or b["faces"]["north"]["uv"] != [0, 14, 16, 16]:
        erros.append(f"neve 1 camada: {b}")

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        (bases / "block.json").write_text("{}")
        relevo = nova_grade()
        relevo[15][5] = 1.0
        r = escrever_bloco("snow", [NEVE], {f: "T" for f in FACES}, {"T": tex("snow", relevo)}, {}, raiz, molde="snow")
        r2 = escrever_bloco("white_carpet", [TAPETE], {f: "T" for f in FACES}, {"T": tex("white_wool", relevo)}, {}, raiz, molde="carpet")
        if r.avisos or r2.avisos:
            erros.append(f"avisos: {r.avisos} {r2.avisos}")
        modelos = raiz / "assets/minecraft/models/block"
        for nome in [f"snow_height{2 * n}" for n in range(1, 9)] + ["white_carpet"]:
            if not (modelos / f"{nome}.json").exists():
                erros.append(f"faltou o model {nome}")
        if (modelos / "snow.json").exists():
            erros.append("a neve não gera model de item próprio (o item usa snow_height2)")
        if len(json.loads((raiz / "assets/minecraft/blockstates/snow.json").read_text())["variants"]) != 8:
            erros.append("snow.json")


def main():
    erros = []
    testar(erros)
    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: tapete (1 px) e neve (8 camadas, alturas 2 a 16, nomes snow_heightN).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
