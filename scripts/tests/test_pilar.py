"""Confere o pilar (oak_log): o blockstate com x e y, a face "up" girada 180° no model horizontal,
o escritor com blocos de duas texturas (lado e ponta) e o carregamento dos pares de PNG.
Rode: python tests/test_pilar.py"""

import json
import os
import random
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from formas.registro import FORMA_DA_PARTE, FORMAS, PARTES
from nucleo.ajustes import EPS_RELEVO
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from nucleo.modelo import gerar_modelo
from pack.blocos import carregar_extras, carregar_variacoes, dar_relevo_proprio
from pack.blockstate import Opcao, montar_blockstate, valor_da_variante
from pack.escritor import escrever_bloco, opcoes_dos_modelos
from pack.nomes import NomesDoBloco

PILAR = FORMAS["pilar"]
VERTICAL, HORIZONTAL = PARTES["pilar_vertical"], PARTES["pilar_horizontal"]


def ler(raiz, relativo):
    return json.loads((raiz / relativo).read_text(encoding="utf-8"))


def imagem(cor=(90, 90, 90, 255)):
    return Image.new("RGBA", (16, 16), cor)


def tex(nome, relevo=None):
    return {"nome": nome, "relevo": relevo or nova_grade(), "imagem": imagem()}


def faces_do_pilar(lado="L", cima="C", baixo=None):
    f = {d: lado for d in ("north", "south", "west", "east")}
    f["up"], f["down"] = cima, baixo or cima
    return f


def dentro(elemento, ponto):
    return all(a < p < b for a, p, b in zip(elemento["from"], ponto, elemento["to"]))


def so_relevo(modelo, grupo):
    nomes = {modelo["elements"][i]["name"] for g in modelo["groups"] if g["name"] == grupo for i in g["children"]}
    return [e for e in modelo["elements"] if e["name"] in nomes]


def testar_registro(erros):
    if "pilar" not in FORMAS:
        erros.append("o pilar não está no registro")
        return
    ids = [p.id for f in FORMAS.values() for p in f.partes]
    if len(ids) != len(set(ids)):
        erros.append("ids de parte repetidos entre as formas")
    estados = dict(PILAR.estados)
    if any(pid not in PARTES for pid in estados.values()):
        erros.append("estado do pilar aponta para parte inexistente")
    if any(e not in estados for e, _ in PILAR.rotacoes):
        erros.append("rotação de um estado que o pilar não tem")
    if HORIZONTAL.faces_giradas != ("up",) or VERTICAL.faces_giradas != ():
        erros.append(f"faces giradas: {VERTICAL.faces_giradas} / {HORIZONTAL.faces_giradas}")
    if FORMA_DA_PARTE["pilar_horizontal"] is not PILAR:
        erros.append("FORMA_DA_PARTE do pilar")


def testar_blockstate(erros):
    nomes = NomesDoBloco("oak_log", "oak", "log")
    bs = montar_blockstate(PILAR, opcoes_dos_modelos(nomes))["variants"]
    esperado = {
        "axis=y": {"model": "minecraft:block/oak_log"},
        "axis=z": {"model": "minecraft:block/oak_log_horizontal", "x": 90},
        "axis=x": {"model": "minecraft:block/oak_log_horizontal", "x": 90, "y": 90},
    }
    if bs != esperado:
        erros.append(f"blockstate do pilar: {bs}")
    # x e y vêm antes do peso, como no vanilla
    com_peso = montar_blockstate(PILAR, opcoes_dos_modelos(nomes, (1, 2)))["variants"]
    esperado_x = [
        {"model": "minecraft:block/oak_log_horizontal", "x": 90, "y": 90},
        {"model": "minecraft:block/oak_log_v2_horizontal", "x": 90, "y": 90, "weight": 2},
    ]
    if com_peso["axis=x"] != esperado_x or list(com_peso["axis=x"][1]) != ["model", "x", "y", "weight"]:
        erros.append(f"blockstate com peso: {com_peso['axis=x']}")
    if valor_da_variante([Opcao("a")], (0, 0)) != {"model": "a"}:
        erros.append("sem rotação o JSON não pode ganhar x e y")
    if valor_da_variante([Opcao("a")], (0, 90)) != {"model": "a", "y": 90}:
        erros.append("só o y: o x zero não entra")


def testar_motor(erros):
    # --- um pixel de relevo conhecido: (2, 3) na textura da ponta
    relevo = nova_grade()
    relevo[3][2] = 1.0
    texturas = {"L": tex("lado"), "C": tex("ponta", relevo)}
    faces = faces_do_pilar()
    vertical = gerar_modelo(faces, texturas, VERTICAL)
    horizontal = gerar_modelo(faces, texturas, HORIZONTAL)

    def elemento_de(modelo, grupo):
        achados = so_relevo(modelo, grupo)
        if len(achados) != 1:
            erros.append(f"{grupo}: esperava 1 elemento de relevo, achei {len(achados)}")
            return None
        return achados[0]

    v = elemento_de(vertical, "Cima")
    h = elemento_de(horizontal, "Cima")
    if v and h:
        if tuple(round(c) for c in (v["from"][0], v["from"][2], v["to"][0], v["to"][2])) != (2, 3, 3, 4) or v["faces"]["up"]["uv"] != [2, 3, 3, 4]:
            erros.append(f"pilar vertical, relevo (2,3): {v['from']} {v['to']} uv {v['faces']['up']['uv']}")
        if tuple(round(c) for c in (h["from"][0], h["from"][2], h["to"][0], h["to"][2])) != (13, 12, 14, 13) or h["faces"]["up"]["uv"] != [3, 4, 2, 3]:
            erros.append(f"pilar horizontal, relevo (2,3): {h['from']} {h['to']} uv {h['faces']['up']['uv']}")
    # a face "down" não gira: a mesma posição nos dois models
    vb, hb = elemento_de(vertical, "Baixo"), elemento_de(horizontal, "Baixo")
    if vb and hb and vb != dict(hb, name=vb["name"]):
        erros.append(f"a face down mudou no horizontal: {vb} / {hb}")

    # --- relevo aleatório: cada pixel tem de aparecer onde a textura girada o mostra
    sorteio = random.Random(7)
    grade = nova_grade()
    for z in range(16):
        for x in range(16):
            sorteio.seed(z * 16 + x)
            grade[z][x] = sorteio.choice([0.0, 0.0, 1.0, 2.0, -1.0])
    texturas = {"L": tex("lado"), "C": tex("ponta", grade)}
    horizontal = gerar_modelo(faces, texturas, HORIZONTAL)
    vertical = gerar_modelo(faces, texturas, VERTICAL)
    for e in so_relevo(horizontal, "Cima"):
        u0, v0, u1, v1 = e["faces"]["up"]["uv"]
        if not (u0 > u1 and v0 > v1):
            erros.append(f"{e['name']}: a UV do up deveria estar girada: {[u0, v0, u1, v1]}")
            continue
        colunas, linhas = range(u1, u0), range(v1, v0)
        alturas = {grade[r][c] for r in linhas for c in colunas}
        if alturas != {e["to"][1] - 16}:
            erros.append(f"{e['name']}: a textura {alturas} não bate com a altura {e['to'][1] - 16}")
        # as arestas paralelas à face ficam recuadas até max(EPS_RELEVO) px
        posicao = (e["from"][0], e["to"][0], e["from"][2], e["to"][2])
        if any(abs(a - b) > max(EPS_RELEVO) + 0.005 for a, b in zip(posicao, (16 - u0, 16 - u1, 16 - v0, 16 - v1))):
            erros.append(f"{e['name']}: posição {e['from']} {e['to']} não é a da textura girada")
    # o relevo positivo do horizontal é o do vertical girado 180° (mesma quantidade de peças)
    if len(so_relevo(horizontal, "Cima")) != len(so_relevo(vertical, "Cima")):
        erros.append("quantidade de peças de relevo do up diferente entre vertical e horizontal")

    # --- recesso: o buraco da ponta em (5, 5) fica em (10, 10) no horizontal
    furo = nova_grade()
    furo[5][5] = -2.0
    texturas = {"L": tex("lado"), "C": tex("ponta", furo)}
    vertical = gerar_modelo(faces, texturas, VERTICAL)
    horizontal = gerar_modelo(faces, texturas, HORIZONTAL)
    bases = lambda m: [e for e in m["elements"] if e["name"].startswith("base")]
    cheio = lambda m, p: any(dentro(e, p) for e in bases(m))
    if cheio(vertical, (5.5, 15.5, 5.5)) or not cheio(vertical, (10.5, 15.5, 10.5)):
        erros.append("vertical: o furo deveria estar em (5, 5)")
    if cheio(horizontal, (10.5, 15.5, 10.5)) or not cheio(horizontal, (5.5, 15.5, 5.5)):
        erros.append("horizontal: o furo deveria estar em (10, 10)")

    # --- só as faces da textura de cima giram; lado e baixo, não
    texturas = {"L": tex("lado", furo), "C": tex("ponta", furo), "B": tex("baixo", furo)}
    modelo = gerar_modelo(faces_do_pilar("L", "C", "B"), texturas, HORIZONTAL)
    vertical = gerar_modelo(faces_do_pilar("L", "C", "B"), texturas, VERTICAL)
    # slots pela ordem de uso: all = lado, tex1 = cima, tex2 = baixo
    for rotulo, modelo_, deve_girar in (("horizontal", modelo, True), ("vertical", vertical, False)):
        for e in modelo_["elements"]:
            for d, cara in e["faces"].items():
                u0, v0, u1, v1 = cara["uv"]
                girada = u0 > u1 and v0 > v1
                esperado = deve_girar and cara["texture"] == "#tex1"
                if girada != esperado or (u0 > u1) != (v0 > v1):
                    erros.append(f"{rotulo}: {e['name']}.{d} ({cara['texture']}) uv {cara['uv']}")
                    return


def testar_escritor(erros):
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        for b in ("block", "slab", "stairs"):
            (bases / f"{b}.json").write_text("{}")

        relevo = nova_grade()
        relevo[3][2] = 1.0
        faces = faces_do_pilar()
        texturas = {"L": tex("oak_log", relevo), "C": tex("oak_log_top", relevo)}

        def par(lado, ponta, cor):
            return {
                "L": {"nome": lado, "imagem": imagem(cor)},
                "C": {"nome": ponta, "imagem": imagem(cor)},
            }

        var2 = {"peso": 1, "molde": "", "texturas": par("oak_log_b", "oak_log_b_top", (1, 2, 3, 255))}
        dar_relevo_proprio(var2, {"L": nova_grade(), "C": nova_grade()})
        extra = {
            "nome": "birch_log", "prefixo": "", "peso": 1,
            "texturas": par("birch_log", "birch_log_top", (5, 5, 5, 255)),
            "variacoes": [{"peso": 1, "molde": "", "texturas": par("birch_log_b", "birch_log_b_top", (6, 6, 6, 255))}],
        }
        r = escrever_bloco(
            "oak_log", [PILAR], faces, texturas, {"versao": 5}, raiz, molde="log", variacoes=[var2], extras=[extra]
        )
        if r.avisos:
            erros.append(f"avisos inesperados: {r.avisos}")

        t = "assets/model_templates/models/block/log"
        for e in ("v1/pillar", "v1/pillar_horizontal", "v2/pillar", "v2/pillar_horizontal"):
            if not (raiz / f"{t}/{e}.json").exists():
                erros.append(f"faltou o template {e}")
        # o template de relevo próprio (liso) não tem relevo, o v1 tem
        n = lambda m: sum(1 for e in m["elements"] if not e["name"].startswith("base"))
        if n(ler(raiz, f"{t}/v1/pillar.json")) == 0 or n(ler(raiz, f"{t}/v2/pillar.json")) != 0:
            erros.append("relevo de v1/v2 do pilar")

        modelos = "assets/minecraft/models/block"
        v1, v2 = "model_templates:block/log/v1", "model_templates:block/log/v2"
        esperado = {
            "oak_log": f"{v1}/pillar",
            "oak_log_horizontal": f"{v1}/pillar_horizontal",
            "oak_log_v2": f"{v2}/pillar",
            "oak_log_v2_horizontal": f"{v2}/pillar_horizontal",
            "birch_log": f"{v1}/pillar",
            "birch_log_horizontal": f"{v1}/pillar_horizontal",
            "birch_log_v2": f"{v2}/pillar",  # a variação 2 do extra usa o mesmo model da do principal
            "birch_log_v2_horizontal": f"{v2}/pillar_horizontal",
        }
        for modelo, parent in esperado.items():
            try:
                dados = ler(raiz, f"{modelos}/{modelo}.json")
            except OSError:
                erros.append(f"faltou o model {modelo}")
                continue
            if dados["parent"] != parent:
                erros.append(f"parent de {modelo}: {dados['parent']} (esperado {parent})")
        # o lado é "all" (também a partícula) e a ponta, "tex1"
        texturas_jogo = ler(raiz, f"{modelos}/oak_log.json")["textures"]
        if texturas_jogo != {"all": "minecraft:block/oak_log", "tex1": "minecraft:block/oak_log_top"}:
            erros.append(f"texturas do model: {texturas_jogo}")
        if ler(raiz, f"{modelos}/birch_log_v2.json")["textures"] != {
            "all": "minecraft:block/birch_log_b", "tex1": "minecraft:block/birch_log_b_top",
        }:
            erros.append("texturas da variação 2 do birch")
        # o item é o próprio model vertical (oak_log): nada a mais é gravado
        if any(p.name.endswith("_item.json") for p in (raiz / modelos).iterdir()):
            erros.append("model de item inesperado")

        estado = ler(raiz, "assets/minecraft/blockstates/oak_log.json")["variants"]
        x = [
            {"model": "minecraft:block/oak_log_horizontal", "x": 90, "y": 90},
            {"model": "minecraft:block/oak_log_v2_horizontal", "x": 90, "y": 90},
        ]
        if estado["axis=x"] != x or estado["axis=y"] != [{"model": "minecraft:block/oak_log"}, {"model": "minecraft:block/oak_log_v2"}]:
            erros.append(f"blockstate do oak_log: {estado}")
        for png in ("oak_log", "oak_log_top", "oak_log_b", "oak_log_b_top", "birch_log", "birch_log_top"):
            if not (raiz / f"assets/minecraft/textures/block/{png}.png").exists():
                erros.append(f"faltou a textura {png}")

        # cubo e pilar gerariam o mesmo oak_log: erro claro, sem gravar nada
        antes = sorted(p.name for p in raiz.rglob("*") if p.is_file())
        try:
            escrever_bloco("oak_log", [FORMAS["cubo"], PILAR], faces, texturas, {}, raiz, molde="log")
            erros.append("cubo + pilar deveria dar erro")
        except ValueError as erro:
            if "oak_log" not in str(erro) or "pilar" not in str(erro).lower():
                erros.append(f"mensagem de cubo + pilar: {erro}")
        if sorted(p.name for p in raiz.rglob("*") if p.is_file()) != antes:
            erros.append("cubo + pilar gravou arquivos antes de dar erro")
        # pilar com a mesma textura nas seis faces também funciona (uma textura só)
        escrever_bloco("log_liso", [PILAR], {f: "L" for f in FACES}, {"L": tex("log_liso", relevo)}, {}, raiz, molde="liso")
        if ler(raiz, f"{modelos}/log_liso.json")["textures"] != {"all": "minecraft:block/log_liso"}:
            erros.append("pilar de uma textura só")


def testar_pares_de_png(erros):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def png(nome, tamanho=(16, 16)):
            Image.new("RGBA", tamanho, (10, 20, 30, 255)).save(tmp / f"{nome}.png")
            return str(tmp / f"{nome}.png")

        arquivos = [
            png("birch_log_top"), png("birch_log"),          # par fora de ordem
            png("bone_block_side"), png("bone_block_top"),    # lado com _side
            png("spruce_log"),                                # falta a ponta
            png("acacia_log_end"),                            # falta o lado
            png("oak_log"), png("oak_log_top"),               # já existe
            png("grande_top", (32, 32)), png("grande"),       # ponta com o tamanho errado
        ]
        novos, problemas = carregar_extras(arquivos, ("L", "C"), ["oak_log"])
        if [e["nome"] for e in novos] != ["birch_log", "bone_block"]:
            erros.append(f"extras de duas texturas: {[e['nome'] for e in novos]}")
        textos = " | ".join(problemas)
        for trecho in ("spruce_log: falta a imagem de ponta", "acacia_log: falta a imagem de lado", "oak_log: já existe", "32x32"):
            if trecho not in textos:
                erros.append(f"faltou o problema '{trecho}' em: {textos}")
        if novos:
            t = novos[0]["texturas"]
            if set(t) != {"L", "C"} or t["L"]["nome"] != "birch_log" or t["C"]["nome"] != "birch_log_top":
                erros.append(f"texturas do extra: { {k: v['nome'] for k, v in t.items()} }")
            t = novos[1]["texturas"]
            if t["L"]["nome"] != "bone_block_side" or t["C"]["nome"] != "bone_block_top":
                erros.append("texturas do bone_block")

        variacoes, problemas = carregar_variacoes([arquivos[0], arquivos[1], arquivos[4]], ("L", "C"))
        if len(variacoes) != 1 or len(problemas) != 1 or set(variacoes[0]["texturas"]) != {"L", "C"}:
            erros.append(f"variações de duas texturas: {len(variacoes)} / {problemas}")

        # com uma textura nada muda: cada PNG é um bloco, sufixos e tudo
        novos, problemas = carregar_extras([arquivos[0], arquivos[1]], "A", [])
        if [e["nome"] for e in novos] != ["birch_log_top", "birch_log"] or problemas:
            erros.append(f"uma textura: {[e['nome'] for e in novos]} {problemas}")


def main():
    erros = []
    testar_registro(erros)
    testar_blockstate(erros)
    testar_motor(erros)
    testar_escritor(erros)
    testar_pares_de_png(erros)
    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: pilar (blockstate com x/y, up girado no horizontal, duas texturas, pares de PNG).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
