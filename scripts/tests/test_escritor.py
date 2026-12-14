"""Confere o que o escritor grava no pack, numa pasta temporária.
Rode: python tests/test_escritor.py"""

import json
import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from formas.registro import FORMAS
from nucleo.grade import nova_grade
from nucleo.minecraft import FACES
from pack.escritor import apagar_antigos, escrever_bloco

CREDITO = "Made by Kafei :3"


def ler(raiz, relativo):
    return json.loads((raiz / relativo).read_text(encoding="utf-8"))


def montar(duas_texturas=False, nome_a="cobblestone"):
    a = nova_grade()
    for z in range(2, 4):  # relevo pequeno: o teste não precisa de peças demais
        for x in range(2, 4):
            a[z][x] = 1.0
    a[10][10] = -0.5
    b = nova_grade()
    b[3][3] = -0.5
    texturas = {
        "A": {
            "nome": nome_a,
            "relevo": a,
            "imagem": Image.new("RGBA", (16, 16), (90, 90, 90, 255)),
        },
        "B": {
            "nome": "Mossy Stone",
            "relevo": b,
            "imagem": Image.new("RGBA", (16, 16), (40, 90, 40, 255)),
        },
    }
    faces = {f: "A" for f in FACES}
    if duas_texturas:
        faces["up"] = faces["down"] = "B"
    return faces, texturas


def testar_planks(cubo, slab, escada):
    """Vários blocos no mesmo molde: oak_planks (principal), spruce_planks e dark_oak_planks."""
    erros = []

    def extra(nome, prefixo=""):
        return {
            "nome": nome,
            "prefixo": prefixo,
            "texturas": {
                "A": {
                    "nome": nome,
                    "imagem": Image.new("RGBA", (16, 16), (1, 2, 3, 255)),
                }
            },
        }

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        for b in ("block", "slab", "stairs"):
            (bases / f"{b}.json").write_text("{}")
        faces, texturas = montar(nome_a="oak_planks")
        r = escrever_bloco(
            "oak_planks",
            [cubo, slab, escada],
            faces,
            texturas,
            {"versao": 3},
            raiz,
            molde="planks",
            extras=[extra("spruce_planks"), extra("dark_oak_planks")],
        )
        if r.avisos:
            erros.append(f"planks: avisos inesperados {r.avisos}")

        # templates uma vez só, na pasta v1 do molde
        pasta = raiz / "assets/model_templates/models/block"
        if (
            len(list((pasta / "planks/v1").rglob("*.json"))) != 27
            or len(list((pasta / "planks").rglob("*.json"))) != 27
            or (pasta / "oak_planks").exists()
        ):
            erros.append("planks: os 27 templates deveriam estar só em planks/v1/")

        # ids no padrão do jogo: oak_slab, e não oak_planks_slab
        modelos = raiz / "assets/minecraft/models/block"
        esperados = [
            "oak_planks.json",
            "oak_slab.json",
            "oak_slab_top.json",
            "oak_stairs.json",
            "oak_stairs/east.json",
            "spruce_planks.json",
            "spruce_slab.json",
            "spruce_slab_top.json",
            "spruce_stairs.json",
            "dark_oak_planks.json",
            "dark_oak_slab.json",
            "dark_oak_stairs/outer_se.json",
        ]
        for e in esperados:
            if not (modelos / e).exists():
                erros.append(f"planks: faltou models/block/{e}")
        if any(
            p.name.startswith(("oak_planks_", "spruce_planks_"))
            for p in modelos.iterdir()
        ):
            erros.append("planks: gerou um nome com _planks_slab")
        esperado = {
            "parent": "model_templates:block/planks/v1/slab_bot",
            "textures": {"all": "minecraft:block/spruce_planks"},
            "credit": CREDITO,
        }
        if ler(raiz, "assets/minecraft/models/block/spruce_slab.json") != esperado:
            erros.append("planks: model do spruce_slab")

        # blockstates por bloco; o slab duplo aponta para o cubo do próprio bloco
        for bloco, cubo_do_bloco in (
            ("oak", "oak_planks"),
            ("spruce", "spruce_planks"),
            ("dark_oak", "dark_oak_planks"),
        ):
            bs = ler(raiz, f"assets/minecraft/blockstates/{bloco}_slab.json")[
                "variants"
            ]
            if bs["type=double"] != {"model": f"minecraft:block/{cubo_do_bloco}"} or bs[
                "type=bottom"
            ] != {"model": f"minecraft:block/{bloco}_slab"}:
                erros.append(f"planks: blockstate de {bloco}_slab: {bs}")
            if not (
                raiz / f"assets/minecraft/blockstates/{bloco}_stairs.json"
            ).exists():
                erros.append(f"planks: faltou o blockstate de {bloco}_stairs")
        for png in ("oak_planks", "spruce_planks", "dark_oak_planks"):
            if not (raiz / f"assets/minecraft/textures/block/{png}.png").exists():
                erros.append(f"planks: faltou {png}.png")
        if "dark_oak_planks (prefixo dark_oak)" not in r.resumo():
            erros.append("planks: o resumo deveria listar os blocos e prefixos")

        # prefixo digitado vale mais que o automático
        f2, t2 = montar(nome_a="cobblestone")
        escrever_bloco(
            "cobblestone", [slab], f2, t2, {"versao": 3}, raiz, prefixo="cobble"
        )
        if not (modelos / "cobble_slab.json").exists():
            erros.append("planks: o prefixo digitado não foi usado")

        # erros claros, sem gravar nada pela metade
        casos = {
            "nome repetido": dict(extras=[extra("oak_planks")]),
            "mesmo id": dict(extras=[extra("oak_fence", "oak")]),
            "sem imagem": dict(
                extras=[{"nome": "birch_planks", "prefixo": "", "texturas": {}}]
            ),
            "nome inválido": dict(extras=[extra("Birch Planks")]),
        }
        for nome_do_caso, kwargs in casos.items():
            try:
                escrever_bloco(
                    "oak_planks", [cubo, slab], faces, texturas, {}, raiz, **kwargs
                )
                erros.append(f"planks: '{nome_do_caso}' deveria dar erro")
            except ValueError:
                pass
        if (modelos / "birch_planks.json").exists():
            erros.append(
                "planks: um erro de validação não pode deixar arquivos gravados"
            )
    return erros


def skin(nome, cor=(1, 2, 3, 255)):
    return {"A": {"nome": nome, "imagem": Image.new("RGBA", (16, 16), cor)}}


def variacao(nome, peso=1, molde="", cor=(1, 2, 3, 255)):
    return {"peso": peso, "molde": molde, "texturas": skin(nome, cor)}


def preparar_bases(raiz):
    bases = raiz / "assets/model_templates/models/block/_bases"
    bases.mkdir(parents=True)
    for b in ("block", "slab", "stairs"):
        (bases / f"{b}.json").write_text("{}")


def testar_variacoes(cubo, slab):
    """Variações: nomes _v2/_v3, pesos no blockstate, molde de outro projeto."""
    erros = []
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        preparar_bases(raiz)
        # outro projeto, com o molde "planks_b", cujos templates a variação 3 vai usar
        fb, tb = montar(nome_a="planks_b_base")
        escrever_bloco(
            "planks_b_base", [cubo, slab], fb, tb, {}, raiz, molde="planks_b"
        )

        faces, texturas = montar(nome_a="oak_planks")
        r = escrever_bloco(
            "oak_planks",
            [cubo, slab],
            faces,
            texturas,
            {},
            raiz,
            molde="planks",
            peso=3,
            variacoes=[
                variacao("oak_planks_b"),
                variacao("oak_planks_c", peso=2, molde="planks_b"),
            ],
        )
        if r.avisos:
            erros.append(f"variações: avisos inesperados {r.avisos}")
        modelos = raiz / "assets/minecraft/models/block"
        for e in (
            "oak_planks",
            "oak_planks_v2",
            "oak_planks_v3",
            "oak_slab",
            "oak_v2_slab",
            "oak_v3_slab",
            "oak_v3_slab_top",
        ):
            if not (modelos / f"{e}.json").exists():
                erros.append(f"variações: faltou {e}.json")
        for png in ("oak_planks", "oak_planks_b", "oak_planks_c"):
            if not (raiz / f"assets/minecraft/textures/block/{png}.png").exists():
                erros.append(f"variações: faltou {png}.png")

        parents = {
            "oak_v2_slab": "model_templates:block/planks/v1/slab_bot",
            "oak_v3_slab": "model_templates:block/planks_b/v1/slab_bot",  # molde de outro projeto
            "oak_planks_v3": "model_templates:block/planks_b/v1/block",
        }
        for modelo, parent in parents.items():
            m = ler(raiz, f"assets/minecraft/models/block/{modelo}.json")
            if m["parent"] != parent:
                erros.append(f"variações: parent de {modelo} é {m['parent']}")
        if ler(raiz, "assets/minecraft/models/block/oak_v3_slab.json")["textures"] != {
            "all": "minecraft:block/oak_planks_c"
        }:
            erros.append("variações: textura da variação 3")

        # blockstate: uma opção por variação, com o peso; o slab duplo usa as do cubo
        bs = ler(raiz, "assets/minecraft/blockstates/oak_slab.json")["variants"]
        esperado_baixo = [
            {"model": "minecraft:block/oak_slab", "weight": 3},
            {"model": "minecraft:block/oak_v2_slab"},
            {"model": "minecraft:block/oak_v3_slab", "weight": 2},
        ]
        esperado_duplo = [
            {"model": "minecraft:block/oak_planks", "weight": 3},
            {"model": "minecraft:block/oak_planks_v2"},
            {"model": "minecraft:block/oak_planks_v3", "weight": 2},
        ]
        if bs["type=bottom"] != esperado_baixo or bs["type=double"] != esperado_duplo:
            erros.append(f"variações: blockstate do slab {bs}")
        if (
            ler(raiz, "assets/minecraft/blockstates/oak_planks.json")["variants"][""]
            != esperado_duplo
        ):
            erros.append("variações: blockstate do cubo")
        if "3 variações" not in r.resumo():
            erros.append("variações: o resumo deveria contar as variações")

        # extra com variações próprias, e variação que repete a mesma imagem (gravada uma vez)
        fe, te = montar(nome_a="oak_planks")
        extra = {
            "nome": "spruce_planks",
            "prefixo": "",
            "peso": 1,
            "texturas": skin("spruce_planks"),
            "variacoes": [variacao("spruce_planks")],
        }
        r2 = escrever_bloco(
            "oak_planks", [slab], fe, te, {}, raiz, molde="planks", extras=[extra]
        )
        if (modelos / "spruce_v2_slab.json").exists() is False:
            erros.append("variações: o extra deveria ter a variação 2")
        if sum(1 for a in r2.arquivos if a.endswith("spruce_planks.png")) != 1:
            erros.append("variações: a mesma imagem não deveria ser gravada duas vezes")

        # aviso: molde que não existe; erros: peso inválido
        r3 = escrever_bloco(
            "oak_planks",
            [slab],
            fe,
            te,
            {},
            raiz,
            molde="planks",
            variacoes=[variacao("oak_planks_d", molde="nao_existe")],
        )
        if not any("nao_existe" in a and "não encontrado" in a for a in r3.avisos):
            erros.append(f"variações: faltou o aviso do molde inexistente {r3.avisos}")
        for peso in (0, -1, 1.5):
            try:
                escrever_bloco(
                    "oak_planks",
                    [slab],
                    fe,
                    te,
                    {},
                    raiz,
                    variacoes=[variacao("x", peso=peso)],
                )
                erros.append(f"variações: peso {peso} deveria dar erro")
            except ValueError:
                pass
    return erros


def testar_manifesto(cubo, slab, escada):
    """O projeto lembra o que gravou, por forma; reduzir variações deixa arquivos antigos."""
    erros = []
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        preparar_bases(raiz)
        faces, texturas = montar(nome_a="cobblestone")
        todas = [cubo, slab, escada]
        r1 = escrever_bloco(
            "cobblestone",
            todas,
            faces,
            texturas,
            {"versao": 4},
            raiz,
            variacoes=[variacao("cobblestone_b")],
        )
        if r1.antigos:
            erros.append("manifesto: a primeira geração não tem arquivos antigos")
        gerados = ler(raiz, "scripts/models/cobblestone.json")["gerados"]
        if (
            sorted(gerados) != ["cubo", "escada", "slab"]
            or ler(raiz, "scripts/models/cobblestone.json")["versao"] != 4
        ):
            erros.append(f"manifesto: {sorted(gerados)}")
        if any(p.endswith(".png") for lista in gerados.values() for p in lista):
            erros.append("manifesto: texturas não entram (podem ser de outro bloco)")

        # voltar para uma variação só: as da variação 2 ficam como antigas (cubo 1 + slab 2 + escada 24)
        r2 = escrever_bloco("cobblestone", todas, faces, texturas, {"versao": 4}, raiz)
        esperadas = 1 + 2 + 24
        if len(r2.antigos) != esperadas or not all("_v2" in a for a in r2.antigos):
            erros.append(
                f"manifesto: {len(r2.antigos)} antigos, esperava {esperadas} da variação 2"
            )
        if any(a.endswith(".png") for a in r2.antigos):
            erros.append("manifesto: textura apareceu como antiga")
        if not (raiz / r2.antigos[0]).exists():
            erros.append("manifesto: o script não apaga sozinho, só avisa")

        # gerar só a escada não mexe no que as outras formas gravaram. Os antigos já foram
        # avisados na geração anterior (quem escolheu manter não é perguntado de novo)
        r3 = escrever_bloco(
            "cobblestone", [escada], faces, texturas, {"versao": 4}, raiz
        )
        if r3.antigos:
            erros.append(f"manifesto: não deveria perguntar de novo: {r3.antigos[:2]}")
        if not (raiz / r2.antigos[0]).exists():
            erros.append(
                "manifesto: gerar só a escada não pode apagar nada do cubo e do slab"
            )
        if sorted(ler(raiz, "scripts/models/cobblestone.json")["gerados"]) != [
            "cubo",
            "escada",
            "slab",
        ]:
            erros.append(
                "manifesto: formas não geradas agora têm de continuar lembradas"
            )

        # apagar: tira os arquivos e as pastas vazias, e só mexe dentro de assets/
        escrever_bloco(
            "cobblestone",
            todas,
            faces,
            texturas,
            {"versao": 4},
            raiz,
            variacoes=[variacao("cobblestone_b")],
        )
        r4 = escrever_bloco("cobblestone", todas, faces, texturas, {"versao": 4}, raiz)
        fora = raiz / "scripts/models/cobblestone.json"
        n = apagar_antigos(
            raiz, r4.antigos + ["../fora.json", "scripts/models/cobblestone.json"]
        )
        if n != esperadas:
            erros.append(f"apagar: apagou {n}, esperava {esperadas}")
        if not fora.exists():
            erros.append("apagar: apagou um arquivo fora de assets/")
        if (raiz / "assets/minecraft/models/block/cobblestone_v2_stairs").exists():
            erros.append("apagar: a pasta vazia deveria ter sido removida")
        if (
            not (raiz / "assets/minecraft/models/block/cobblestone.json").exists()
            or not (raiz / "assets/minecraft/models/block").exists()
        ):
            erros.append("apagar: não pode mexer no que continua valendo")

        # blockstate que virou de outra pessoa (sem a marca) nunca é apagado
        escrever_bloco(
            "cobblestone",
            [slab],
            faces,
            texturas,
            {"versao": 4},
            raiz,
            prefixo="cobble",
        )
        (raiz / "assets/minecraft/blockstates/cobble_slab.json").write_text(
            '{"variants": {}}'
        )
        r5 = escrever_bloco(
            "cobblestone", [slab], faces, texturas, {"versao": 4}, raiz, prefixo="cb"
        )
        if any("blockstates" in a for a in r5.antigos) or not any(
            a.endswith("cobble_slab.json") and "models" in a for a in r5.antigos
        ):
            erros.append(
                f"manifesto: blockstate manual não pode ser apagado, models sim: {r5.antigos}"
            )
    return erros


def main():
    erros = []
    cubo, slab, escada = FORMAS["cubo"], FORMAS["slab"], FORMAS["escada"]
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        for b in ("slab", "stairs"):  # o parent do cubo não existe: testa o aviso
            (bases / f"{b}.json").write_text("{}")
        # blockstate escrito à mão antes do script: não pode ser sobrescrito
        manual = raiz / "assets/minecraft/blockstates/cobblestone_slab.json"
        manual.parent.mkdir(parents=True)
        manual.write_text('{"variants": {"": {"model": "feito_a_mao"}}}')

        faces, texturas = montar()
        projeto = {
            "versao": 2,
            "nome": "cobblestone",
            "formas": ["cubo", "slab", "escada"],
        }
        andamento = []
        r = escrever_bloco(
            "cobblestone",
            [cubo, slab, escada],
            faces,
            texturas,
            projeto,
            raiz,
            progresso=lambda feitas, total, nome: andamento.append((feitas, total)),
        )

        if not andamento or andamento[-1] != (27, 27):
            erros.append(f"progresso: {andamento[-1:] or 'nenhum'}")
        for e in (
            "assets/model_templates/models/block/cobblestone/v1/block.json",
            "assets/model_templates/models/block/cobblestone/v1/slab_bot.json",
            "assets/model_templates/models/block/cobblestone/v1/slab_top.json",
            "assets/model_templates/models/block/cobblestone/v1/stairs/east.json",
            "assets/model_templates/models/block/cobblestone/v1/stairs/top_inner_sw.json",
            "assets/minecraft/models/block/cobblestone.json",
            "assets/minecraft/models/block/cobblestone_slab.json",
            "assets/minecraft/models/block/cobblestone_slab_top.json",
            "assets/minecraft/models/block/cobblestone_stairs.json",  # item da escada
            "assets/minecraft/models/block/cobblestone_stairs/east.json",
            "assets/minecraft/models/block/cobblestone_stairs/outer_se.json",
            "assets/minecraft/blockstates/cobblestone.json",
            "assets/minecraft/blockstates/cobblestone_stairs.json",
            "assets/minecraft/textures/block/cobblestone.png",
            "scripts/models/cobblestone.json",
        ):
            if not (raiz / e).exists():
                erros.append(f"faltou: {e}")
        # templates + models das partes + model do item da escada, 2 blockstates
        # (o do slab é protegido), PNG e projeto
        esperados = 27 * 2 + 1 + 2 + 1 + 1
        if len(r.arquivos) != esperados:
            erros.append(f"{len(r.arquivos)} arquivos gravados, esperava {esperados}")

        # models do jogo no formato do exemplo
        for modelo, template in {
            "cobblestone": "block",
            "cobblestone_slab": "slab_bot",
            "cobblestone_slab_top": "slab_top",
            "cobblestone_stairs/east": "stairs/east",
            "cobblestone_stairs": "stairs/east",  # item: a escada reta, como no vanilla
            "cobblestone_stairs/top_outer_ne": "stairs/top_outer_ne",
        }.items():
            esperado = {
                "parent": f"model_templates:block/cobblestone/v1/{template}",
                "textures": {"all": "minecraft:block/cobblestone"},
                "credit": CREDITO,
            }
            if ler(raiz, f"assets/minecraft/models/block/{modelo}.json") != esperado:
                erros.append(f"model do jogo {modelo} diferente do esperado")

        # templates: parent certo, sem textures, faces usando #all
        for rel, parent in (
            ("block", "model_templates:block/_bases/block"),
            ("slab_bot", "model_templates:block/_bases/slab"),
            ("stairs/east", "model_templates:block/_bases/stairs"),
        ):
            m = ler(raiz, f"assets/model_templates/models/block/cobblestone/v1/{rel}.json")
            if m["parent"] != parent or "textures" in m or "gerador_dados" in m:
                erros.append(
                    f"template {rel}: parent/textures/gerador_dados inesperados"
                )
            if {c["texture"] for e in m["elements"] for c in e["faces"].values()} != {
                "#all"
            }:
                erros.append(f"template {rel}: deveria usar só #all")

        # blockstates gerados: com a marca, apontando para models que existem
        bs = ler(raiz, "assets/minecraft/blockstates/cobblestone_stairs.json")
        if (
            len(bs["variants"]) != 40
            or bs.get("generator") != "gerador de relevo"
            or bs.get("credit") != CREDITO
        ):
            erros.append("blockstate da escada com conteúdo inesperado")
        if ler(raiz, "assets/minecraft/blockstates/cobblestone.json")["variants"] != {
            "": {"model": "minecraft:block/cobblestone"}
        }:
            erros.append("blockstate do cubo errado")

        # o blockstate feito à mão não foi tocado e isso foi avisado; o parent que falta também
        if "feito_a_mao" not in manual.read_text():
            erros.append("blockstate manual foi sobrescrito")
        if not any(
            "cobblestone_slab.json" in a and "não sobrescrito" in a for a in r.avisos
        ):
            erros.append(f"faltou o aviso do blockstate manual: {r.avisos}")
        if not any("bases/block.json" in a for a in r.avisos) or any(
            "bases/stairs.json" in a or "bases/slab.json" in a for a in r.avisos
        ):
            erros.append(f"avisos de parent inesperados: {r.avisos}")
        if any("não existe" in a for a in r.avisos):
            erros.append(f"nenhum model referenciado deveria faltar: {r.avisos}")
        resumo = r.resumo()
        if (
            "27 templates" not in resumo
            or "28 models do jogo" not in resumo
            or "2 blockstates" not in resumo
        ):
            erros.append(f"resumo inesperado:\n{resumo}")

        # gerar de novo sobrescreve o que o script mesmo gerou, sem aviso de blockstate
        r2 = escrever_bloco("cobblestone", [cubo], faces, texturas, projeto, raiz)
        if any("Blockstate não sobrescrito" in a for a in r2.avisos):
            erros.append("blockstate gerado pelo script deveria poder ser regerado")

        # slab sem o cubo do mesmo bloco: o slab duplo aponta para um model que não existe
        f2, t2 = montar(nome_a="granite")
        r3 = escrever_bloco("granite", [slab], f2, t2, {"versao": 2}, raiz)
        if not any("granite.json" in a and "não existe" in a for a in r3.avisos):
            erros.append(f"faltou o aviso do slab duplo sem cubo: {r3.avisos}")

        # duas texturas: variáveis all e tex1; um PNG para cada
        f4, t4 = montar(duas_texturas=True)
        escrever_bloco("misto", [cubo], f4, t4, {"versao": 2}, raiz)
        jogo = ler(raiz, "assets/minecraft/models/block/misto.json")
        if jogo["textures"] != {
            "all": "minecraft:block/cobblestone",
            "tex1": "minecraft:block/mossy_stone",
        }:
            erros.append(f"texturas do misto: {jogo['textures']}")
        template = ler(raiz, "assets/model_templates/models/block/misto/v1/block.json")
        if {
            c["texture"] for e in template["elements"] for c in e["faces"].values()
        } != {"#all", "#tex1"}:
            erros.append("variáveis usadas no misto")

    erros += testar_planks(cubo, slab, escada)
    erros += testar_variacoes(cubo, slab)
    erros += testar_manifesto(cubo, slab, escada)

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print(
        "OK: templates, models do jogo, blockstates, texturas e projeto nos lugares certos."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
