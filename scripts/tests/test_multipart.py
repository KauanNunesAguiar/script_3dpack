"""Confere o blockstate multipart (cerca e parede), o portão e as medidas dessas formas.
Rode: python tests/test_multipart.py"""

import json
import os
import random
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
from pack.blockstate import modelos_referenciados, montar_blockstate
from pack.escritor import escrever_bloco, opcoes_dos_modelos
from pack.nomes import NomesDoBloco

CERCA, PAREDE, PORTAO = FORMAS["cerca"], FORMAS["parede"], FORMAS["portao"]


def tex(nome, relevo=None):
    return {"nome": nome, "relevo": relevo or nova_grade(), "imagem": Image.new("RGBA", (16, 16), (90, 90, 90, 255))}


def testar_blockstates(erros):
    m = "minecraft:block/oak_fence"
    nomes = NomesDoBloco("oak_planks", "oak", "planks")
    bs = montar_blockstate(CERCA, opcoes_dos_modelos(nomes))
    if "variants" in bs:
        erros.append("a cerca é multipart: não pode ter variants")
    esperado = [
        {"apply": {"model": f"{m}_post"}},
        {"when": {"north": "true"}, "apply": {"model": f"{m}_side/north"}},
        {"when": {"east": "true"}, "apply": {"model": f"{m}_side/east"}},
        {"when": {"south": "true"}, "apply": {"model": f"{m}_side/south"}},
        {"when": {"west": "true"}, "apply": {"model": f"{m}_side/west"}},
    ]
    if bs["multipart"] != esperado:
        erros.append(f"multipart da cerca: {bs['multipart']}")
    if modelos_referenciados(bs) != [f"{m}_post"] + [f"{m}_side/{l}" for l in ("north", "east", "south", "west")]:
        erros.append(f"models referenciados da cerca: {modelos_referenciados(bs)}")

    nomes = NomesDoBloco("cobblestone", "cobblestone", "cobble")
    bs = montar_blockstate(PAREDE, opcoes_dos_modelos(nomes))["multipart"]
    w = "minecraft:block/cobblestone_wall"
    quando = [p.get("when") for p in bs]
    esperado = [{"up": "true"}] + [{l: "low"} for l in ("north", "east", "south", "west")] + [
        {l: "tall"} for l in ("north", "east", "south", "west")
    ]
    if quando != esperado:
        erros.append(f"condições da parede: {quando}")
    if bs[0]["apply"] != {"model": f"{w}_post"} or bs[5]["apply"] != {"model": f"{w}_side_tall/north"} or bs[2]["apply"] != {"model": f"{w}_side/east"}:
        erros.append(f"models da parede: {[p['apply'] for p in bs]}")

    # variações com peso: o apply vira uma lista, como no vanilla
    nomes = NomesDoBloco("oak_planks", "oak", "planks")
    bs = montar_blockstate(CERCA, opcoes_dos_modelos(nomes, (1, 3)))["multipart"]
    if bs[0]["apply"] != [{"model": f"{m}_post"}, {"model": "minecraft:block/oak_v2_fence_post", "weight": 3}]:
        erros.append(f"cerca com variação: {bs[0]['apply']}")

    # estados e multipart juntos: erro claro
    import dataclasses

    ruim = dataclasses.replace(CERCA, estados=(("a", "cerca_poste"),))
    try:
        montar_blockstate(ruim, opcoes_dos_modelos(nomes))
        erros.append("estados + multipart deveria dar erro")
    except ValueError:
        pass


def testar_portao(erros):
    estados = dict(PORTAO.estados)
    if len(estados) != 16 or len(PORTAO.partes) != 12:
        erros.append(f"portão: {len(estados)} estados e {len(PORTAO.partes)} partes (esperado 16 e 12)")
    esperado = {
        "facing=north,in_wall=false,open=false": "portao_closed_ns",
        "facing=south,in_wall=false,open=false": "portao_closed_ns",
        "facing=east,in_wall=false,open=false": "portao_closed_ew",
        "facing=west,in_wall=true,open=false": "portao_wall_closed_ew",
        "facing=north,in_wall=false,open=true": "portao_open_north",
        "facing=east,in_wall=true,open=true": "portao_wall_open_east",
    }
    for estado, parte in esperado.items():
        if estados.get(estado) != parte:
            erros.append(f"{estado}: {estados.get(estado)} (esperado {parte})")
    if any(pid not in PARTES for pid in estados.values()):
        erros.append("estado do portão aponta para parte inexistente")
    caixas = {p.id: p.volume for p in PORTAO.partes}
    # aberto no facing=south, as folhas vão para z 13-15; no north, para z 1-3; no west, para x 1-3; no east, x 13-15
    folha = {"south": (0, 6, 13, 2, 15, 15), "north": (14, 6, 1, 16, 15, 3), "west": (1, 6, 0, 3, 15, 2), "east": (13, 6, 14, 15, 15, 16)}
    for facing, caixa in folha.items():
        if caixa not in caixas[f"portao_open_{facing}"]:
            erros.append(f"portão aberto {facing}: sem a folha {caixa} em {caixas[f'portao_open_{facing}']}")
    # fechado ew = ns girado 90°: postes em z 0-2 e 14-16, x 7-9
    if (7, 5, 0, 9, 16, 2) not in caixas["portao_closed_ew"] or (7, 5, 14, 9, 16, 16) not in caixas["portao_closed_ew"]:
        erros.append(f"portão fechado ew: {caixas['portao_closed_ew']}")
    # in_wall = 3 px mais baixo
    for nome in ("closed_ns", "closed_ew", "open_north", "open_east", "open_south", "open_west"):
        a, b = caixas[f"portao_{nome}"], caixas[f"portao_wall_{nome}"]
        if tuple((c[0], c[1] - 3, c[2], c[3], c[4] - 3, c[5]) for c in a) != b:
            erros.append(f"portao_wall_{nome} não é o portão_{nome} 3 px mais baixo")
    if PORTAO.item != "portao_closed_ns":
        erros.append("o item do portão é o portão fechado")


def testar_medidas(erros):
    cx = {p.id: p.volume for p in CERCA.partes}
    if cx["cerca_poste"] != ((6, 0, 6, 10, 16, 10),):
        erros.append(f"poste da cerca: {cx['cerca_poste']}")
    if cx["cerca_lado_north"] != ((7, 12, 0, 9, 15, 9), (7, 6, 0, 9, 9, 9)) or cx["cerca_lado_east"] != ((7, 12, 7, 16, 15, 9), (7, 6, 7, 16, 9, 9)):
        erros.append(f"lados da cerca: {cx['cerca_lado_north']} {cx['cerca_lado_east']}")
    px = {p.id: p.volume for p in PAREDE.partes}
    if px["parede_poste"] != ((4, 0, 4, 12, 16, 12),):
        erros.append(f"poste da parede: {px['parede_poste']}")
    if px["parede_lado_low_north"] != ((5, 0, 0, 11, 14, 8),) or px["parede_lado_tall_west"] != ((0, 0, 5, 8, 16, 11),):
        erros.append("lados da parede")
    if len(PAREDE.partes) != 10 or len(CERCA.partes) != 6:
        erros.append(f"partes: parede {len(PAREDE.partes)}, cerca {len(CERCA.partes)}")
    # nenhuma parte sai do bloco
    for forma in (CERCA, PAREDE, PORTAO):
        for p in forma.partes:
            for c in p.volume:
                if min(c[:3]) < 0 or max(c[3:]) > 16:
                    erros.append(f"{p.id}: caixa fora do bloco {c}")


def testar_modelos(erros):
    """Todas as partes geram model com um relevo aleatório (nada quebra com volumes de várias caixas)."""
    sorteio = random.Random(3)
    g = nova_grade()
    for z in range(16):
        for x in range(16):
            g[z][x] = sorteio.choice([0.0, 0.0, 0.5, 1.0, -0.5])
    faces, texturas = {f: "T" for f in FACES}, {"T": tex("t", g)}
    for forma in (CERCA, PAREDE, PORTAO):
        for p in forma.partes:
            try:
                m = gerar_modelo(faces, texturas, p, forma.parent)
            except Exception as e:  # noqa: BLE001
                erros.append(f"{p.id}: {type(e).__name__}: {e}")
                continue
            bases = [e for e in m["elements"] if e["name"].startswith("base")]
            if not bases:
                erros.append(f"{p.id}: sem elementos de base")
    # o poste da cerca é uma caixa só
    m = gerar_modelo(faces, {"T": tex("t")}, PARTES["cerca_poste"], CERCA.parent)
    if [(e["from"], e["to"]) for e in m["elements"]] != [([6, 0, 6], [10, 16, 10])]:
        erros.append(f"poste liso: {[(e['from'], e['to']) for e in m['elements']]}")


def testar_escritor(erros):
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        (bases / "block.json").write_text("{}")
        relevo = nova_grade()
        relevo[7][7] = 1.0
        r = escrever_bloco(
            "oak_planks", [CERCA, PORTAO, PAREDE], {f: "T" for f in FACES}, {"T": tex("oak_planks", relevo)},
            {}, raiz, molde="planks",
        )
        if r.avisos:
            erros.append(f"avisos: {r.avisos}")  # inclui "Blockstate usa um model que não existe"
        modelos = raiz / "assets/minecraft/models/block"
        for nome in (
            "oak_fence_post", "oak_fence_side/west", "oak_fence_inventory",
            "oak_fence_gate/closed_ns", "oak_fence_gate/wall_open_east", "oak_fence_gate",
            "oak_wall_post", "oak_wall_side/north", "oak_wall_side_tall/south", "oak_wall_inventory",
        ):
            if not (modelos / f"{nome}.json").exists():
                erros.append(f"faltou o model {nome}")
        if (modelos / "oak_fence.json").exists() or (modelos / "oak_wall.json").exists():
            erros.append("cerca e parede não geram model de item próprio (usam o _inventory)")
        estado = raiz / "assets/minecraft/blockstates"
        cerca = json.loads((estado / "oak_fence.json").read_text())
        if "multipart" not in cerca or len(cerca["multipart"]) != 5 or cerca["generator"] != "gerador de relevo":
            erros.append(f"oak_fence.json: {cerca}")
        if len(json.loads((estado / "oak_wall.json").read_text())["multipart"]) != 9:
            erros.append("oak_wall.json")
        if len(json.loads((estado / "oak_fence_gate.json").read_text())["variants"]) != 16:
            erros.append("oak_fence_gate.json")
        # o item do portão é o portão fechado
        item = json.loads((modelos / "oak_fence_gate.json").read_text())
        if item["parent"] != "model_templates:block/planks/v1/fence_gate/closed_ns":
            erros.append(f"item do portão: {item['parent']}")
        # regerar não acusa o blockstate multipart como "feito à mão"
        r = escrever_bloco(
            "oak_planks", [CERCA], {f: "T" for f in FACES}, {"T": tex("oak_planks", relevo)}, {}, raiz, molde="planks"
        )
        if r.avisos:
            erros.append(f"avisos ao regerar: {r.avisos}")


def main():
    erros = []
    testar_blockstates(erros)
    testar_portao(erros)
    testar_medidas(erros)
    testar_modelos(erros)
    testar_escritor(erros)
    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: blockstate multipart (cerca, parede), portão (16 estados) e medidas das três formas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
