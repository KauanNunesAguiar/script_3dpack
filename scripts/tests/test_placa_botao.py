"""Confere a placa de pressão e o botão: caixas, blockstates e arquivos gravados.
Rode: python tests/test_placa_botao.py"""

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

PLACA, BOTAO = FORMAS["placa_pressao"], FORMAS["botao"]


def tex(nome, relevo=None):
    return {"nome": nome, "relevo": relevo or nova_grade(), "imagem": Image.new("RGBA", (16, 16), (90, 90, 90, 255))}


def base(modelo):
    return [e for e in modelo["elements"] if e["name"].startswith("base")]


def testar_placa(erros):
    nomes = NomesDoBloco("oak_planks", "oak", "planks")
    bs = montar_blockstate(PLACA, opcoes_dos_modelos(nomes))["variants"]
    esperado = {
        "powered=false": {"model": "minecraft:block/oak_pressure_plate"},
        "powered=true": {"model": "minecraft:block/oak_pressure_plate_down"},
    }
    if bs != esperado:
        erros.append(f"blockstate da placa: {bs}")
    faces, texturas = {f: "T" for f in FACES}, {"T": tex("t")}
    for pid, altura in (("placa_solta", 1), ("placa_pressionada", 0.5)):
        m = gerar_modelo(faces, texturas, PARTES[pid], PLACA.parent)
        b = base(m)
        if len(b) != 1 or b[0]["from"] != [1, 0, 1] or b[0]["to"] != [15, altura, 15]:
            erros.append(f"{pid}: base {[(e['from'], e['to']) for e in b]}")
        elif b[0]["faces"]["down"].get("cullface") != "down":
            erros.append(f"{pid}: a face de baixo deveria ter cullface")
        elif "cullface" in b[0]["faces"]["up"] or any("cullface" in b[0]["faces"][d] for d in ("north", "south", "west", "east")):
            erros.append(f"{pid}: só a face de baixo encosta na borda do bloco")


def testar_botao(erros):
    estados = dict(BOTAO.estados)
    if len(estados) != 24 or len(BOTAO.partes) != 25:
        erros.append(f"botão: {len(estados)} estados e {len(BOTAO.partes)} partes (esperado 24 e 25)")
    if any(pid not in PARTES for pid in estados.values()) or BOTAO.rotacoes:
        erros.append("estados do botão apontam para parte inexistente, ou há rotação (cada posição é um model)")
    caixas = {p.id: p.volume[0] for p in BOTAO.partes}
    esperado = {  # as do vanilla: chão (5,0,6)-(11,2,10); parede norte encostada em z=16
        "botao_floor_north": (5, 0, 6, 11, 2, 10),
        "botao_floor_east": (6, 0, 5, 10, 2, 11),
        "botao_floor_north_pressed": (5, 0, 6, 11, 1, 10),
        "botao_ceiling_south": (5, 14, 6, 11, 16, 10),
        "botao_ceiling_west_pressed": (6, 15, 5, 10, 16, 11),
        "botao_wall_north": (5, 6, 14, 11, 10, 16),
        "botao_wall_east": (0, 6, 5, 2, 10, 11),
        "botao_wall_south": (5, 6, 0, 11, 10, 2),
        "botao_wall_west": (14, 6, 5, 16, 10, 11),
        "botao_wall_west_pressed": (15, 6, 5, 16, 10, 11),
    }
    for pid, caixa in esperado.items():
        if caixas.get(pid) != caixa:
            erros.append(f"{pid}: {caixas.get(pid)} (esperado {caixa})")
    # facing=east na parede olha para +x: o botão fica encostado em x=0
    if estados["face=wall,facing=east,powered=true"] != "botao_wall_east_pressed":
        erros.append("estado wall/east/powered")
    if estados["face=ceiling,facing=north,powered=false"] != "botao_ceiling_north":
        erros.append("estado ceiling/north")
    # todas as caixas ficam dentro do bloco
    for pid, c in caixas.items():
        if min(c[:3]) < 0 or max(c[3:]) > 16:
            erros.append(f"{pid}: fora do bloco {c}")
    # a face encostada no bloco vizinho tem cullface; gerar o modelo não pode falhar em nenhuma parte
    faces, texturas = {f: "T" for f in FACES}, {"T": tex("t")}
    for p in BOTAO.partes:
        m = gerar_modelo(faces, texturas, p, BOTAO.parent)
        if len(base(m)) != 1:
            erros.append(f"{p.id}: {len(base(m))} elementos de base")
    m = gerar_modelo(faces, texturas, PARTES["botao_wall_north"], BOTAO.parent)
    if base(m)[0]["faces"]["south"].get("cullface") != "south":
        erros.append("botão de parede norte: a face sul encosta no bloco e deveria ter cullface")


def testar_escritor(erros):
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        (bases / "block.json").write_text("{}")
        relevo = nova_grade()
        relevo[7][7] = 1.0
        r = escrever_bloco(
            "oak_planks", [PLACA, BOTAO], {f: "T" for f in FACES}, {"T": tex("oak_planks", relevo)},
            {}, raiz, molde="planks",
        )
        if r.avisos:
            erros.append(f"avisos: {r.avisos}")
        modelos = raiz / "assets/minecraft/models/block"
        esperados = [
            "oak_pressure_plate", "oak_pressure_plate_down", "oak_button_inventory",
            "oak_button/floor_north", "oak_button/wall_west_pressed", "oak_button/ceiling_east",
        ]
        for nome in esperados:
            if not (modelos / f"{nome}.json").exists():
                erros.append(f"faltou o model {nome}")
        t = raiz / "assets/model_templates/models/block/planks/v1"
        for nome in ("pressure_plate", "pressure_plate_down", "button_inventory", "button/wall_north"):
            if not (t / f"{nome}.json").exists():
                erros.append(f"faltou o template {nome}")
        bs = json.loads((raiz / "assets/minecraft/blockstates/oak_button.json").read_text())["variants"]
        if bs["face=wall,facing=west,powered=true"] != {"model": "minecraft:block/oak_button/wall_west_pressed"} or len(bs) != 24:
            erros.append(f"blockstate do botão: {len(bs)} estados")
        item = modelos / "oak_button.json"
        if item.exists():
            erros.append("o botão não deve gerar block/oak_button: o item usa oak_button_inventory")
        p = json.loads((modelos / "oak_pressure_plate.json").read_text())
        if p["parent"] != "model_templates:block/planks/v1/pressure_plate":
            erros.append(f"parent da placa: {p['parent']}")


def main():
    erros = []
    testar_placa(erros)
    testar_botao(erros)
    testar_escritor(erros)
    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: placa de pressão (2 estados) e botão (24 estados, 12 posições + inventário), models e blockstates.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
