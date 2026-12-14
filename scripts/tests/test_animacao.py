"""Confere as texturas animadas (pilha de quadros + .mcmeta), como a prismarina: leitura do
.mcmeta, ferramentas por quadro, carregar extras e variações, projeto e escritor.
Rode: python tests/test_animacao.py"""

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
from nucleo.imagens import ler_mcmeta, n_quadros, quadro, quadros_do_mcmeta, tamanho_valido
from nucleo.minecraft import FACES
from pack.blocos import carregar_extras, carregar_variacoes, copiar_extra
from pack.escritor import escrever_bloco
from projeto.arquivo import de_json, para_json
from projeto.dados import Bloco, Molde, Projeto, Textura
from ui.ferramentas import deslocar_imagem, espelhar_imagem, girar_imagem, montar_mosaico

MCMETA = {"animation": {"frametime": 300, "interpolate": True, "frames": [0, 1, 0, 2, 0, 3]}}
CORES = [(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 0, 255)]


def pilha(n=4):
    """n quadros; cada um é de uma cor, com um pixel marcado em (1, 2)."""
    imagem = Image.new("RGBA", (16, 16 * n))
    for i in range(n):
        imagem.paste(Image.new("RGBA", (16, 16), CORES[i % 4]), (0, 16 * i))
        imagem.putpixel((1, 16 * i + 2), (0, 0, 0, 255))
    return imagem


def main():
    erros = []

    # tamanhos
    for tam, ok in {(16, 16): True, (16, 64): True, (16, 20): False, (32, 32): False, (32, 64): False, (16, 8): False}.items():
        if tamanho_valido(Image.new("RGBA", tam)) != ok:
            erros.append(f"tamanho_valido{tam} deveria ser {ok}")
    p = pilha()
    if n_quadros(p) != 4 or n_quadros(Image.new("RGBA", (16, 16))) != 1:
        erros.append("n_quadros")
    if quadro(p, 2).getpixel((5, 5)) != CORES[2] or quadro(p, 6).getpixel((5, 5)) != CORES[2]:
        erros.append("quadro(i) e a volta ao começo")

    # ferramentas: cada quadro é transformado, e a ordem dos quadros não muda
    e = espelhar_imagem(p, True)
    if e.size != p.size or any(quadro(e, i).getpixel((14, 2)) != (0, 0, 0, 255) or quadro(e, i).getpixel((5, 5)) != CORES[i] for i in range(4)):
        erros.append("espelhar por quadro")
    g = girar_imagem(p)
    if g.size != p.size or any(quadro(g, i).getpixel((5, 5)) != CORES[i] for i in range(4)):
        erros.append("girar por quadro")
    d = deslocar_imagem(p, 3, 1)
    if any(quadro(d, i).getpixel((4, 3)) != (0, 0, 0, 255) or quadro(d, i).getpixel((5, 5)) != CORES[i] for i in range(4)):
        erros.append("deslocar por quadro: o pixel não deveria atravessar para o quadro vizinho")
    d = deslocar_imagem(p, 0, 15)  # o que sai por cima do quadro volta embaixo DELE, não no quadro de cima
    if any(quadro(d, i).getpixel((1, 1)) != (0, 0, 0, 255) for i in range(4)):
        erros.append("deslocar (0, 15): o pixel (1,2) deveria ir para (1,1) no mesmo quadro")
    m = montar_mosaico(p, nova_grade(), 2, indice_do_quadro=1)
    if m.size != (32, 32) or m.getpixel((20, 20)) != CORES[1]:
        erros.append("mosaico do quadro 1")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        # .mcmeta: o do usuário tinha um "s" antes do "{"
        def mcmeta(nome, texto):
            (tmp / f"{nome}.png.mcmeta").write_text(texto, encoding="utf-8")
            return str(tmp / f"{nome}.png")

        bom = mcmeta("bom", json.dumps(MCMETA))
        dados, aviso = ler_mcmeta(bom)
        if dados != MCMETA or aviso:
            erros.append(f"mcmeta válido: {dados} {aviso!r}")
        sujo = mcmeta("sujo", "s" + json.dumps(MCMETA, indent=2) + "\n")
        dados, aviso = ler_mcmeta(sujo)
        if dados != MCMETA or "1 caractere" not in aviso:
            erros.append(f"mcmeta com lixo antes do '{{': {dados} {aviso!r}")
        for nome, texto in {"lixo": "isso não é json", "lista": "[1, 2]", "vazio": ""}.items():
            dados, aviso = ler_mcmeta(mcmeta(nome, texto))
            if dados is not None or not aviso:
                erros.append(f"mcmeta ruim '{nome}': {dados} {aviso!r}")
        if ler_mcmeta(str(tmp / "naoexiste.png")) != (None, ""):
            erros.append("sem .mcmeta: (None, '')")
        if quadros_do_mcmeta(MCMETA) != {0, 1, 2, 3} or quadros_do_mcmeta({"animation": {"frames": [{"index": 5, "time": 2}, 1]}}) != {5, 1} or quadros_do_mcmeta({}) != set():
            erros.append("quadros_do_mcmeta")

        # extras e variações com textura animada: o .mcmeta vem junto, e problemas são explicados
        pilha().save(tmp / "prismarine.png")
        pilha().save(tmp / "sujo.png")
        Image.new("RGBA", (16, 20)).save(tmp / "torta.png")
        Image.new("RGBA", (16, 16)).save(tmp / "lisa.png")
        (tmp / "prismarine.png.mcmeta").write_text("s" + json.dumps(MCMETA))
        novos, problemas = carregar_extras([str(tmp / "prismarine.png"), str(tmp / "torta.png"), str(tmp / "lisa.png")], "A", [])
        if [x["nome"] for x in novos] != ["prismarine", "lisa"]:
            erros.append(f"extras animados: {[x['nome'] for x in novos]}")
        elif novos[0]["texturas"]["A"].get("mcmeta") != MCMETA or "mcmeta" in novos[1]["texturas"]["A"]:
            erros.append("o .mcmeta deveria vir só no extra animado")
        if not any("torta" in x and "múltipla" in x for x in problemas) or not any("antes do '{'" in x for x in problemas):
            erros.append(f"problemas dos extras: {problemas}")
        novas, _ = carregar_variacoes([str(tmp / "prismarine.png")], ("A",))
        if novas[0]["texturas"]["A"]["imagem"].size != (16, 64) or novas[0]["texturas"]["A"].get("mcmeta") != MCMETA:
            erros.append("variação animada")

        # cópia e JSON do extra levam o .mcmeta
        extra = novos[0]
        copia = copiar_extra(extra)
        copia["texturas"]["A"]["mcmeta"]["animation"]["frametime"] = 1
        if extra["texturas"]["A"]["mcmeta"]["animation"]["frametime"] != 300:
            erros.append("a cópia do extra dividiu o .mcmeta com o original")
        volta = Bloco.de_json(json.loads(json.dumps(Bloco.de_dict(extra).para_json({"A": "0"}))), {"0": "B"}).para_dict()
        if volta["texturas"]["B"].get("mcmeta") != MCMETA or volta["texturas"]["B"]["imagem"].size != (16, 64):
            erros.append("ida e volta do extra animado pelo JSON")

        # escritor
        pack = tmp / "pack"
        bases = pack / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        for b in ("block", "slab", "stairs"):
            (bases / f"{b}.json").write_text("{}")
        relevo = nova_grade()
        relevo[3][3] = 1.0
        faces = {f: "A" for f in FACES}
        textura = {"nome": "prismarine", "imagem": pilha(), "relevo": relevo, "mcmeta": MCMETA}
        r = escrever_bloco("prismarine", [FORMAS["cubo"], FORMAS["slab"]], faces, {"A": textura}, {"versao": 5}, pack)
        png = pack / "assets/minecraft/textures/block/prismarine.png"
        anim = pack / "assets/minecraft/textures/block/prismarine.png.mcmeta"
        if not png.exists() or Image.open(png).size != (16, 64):
            erros.append("o PNG animado não foi gravado inteiro")
        if not anim.exists() or json.loads(anim.read_text()) != MCMETA:
            erros.append("o .mcmeta não foi gravado ao lado do PNG")
        if r.avisos:
            erros.append(f"avisos inesperados: {r.avisos}")
        modelo = json.loads((pack / "assets/minecraft/models/block/prismarine.json").read_text())
        if modelo["textures"] != {"all": "minecraft:block/prismarine"}:
            erros.append(f"model do jogo: {modelo}")
        # os UVs do template continuam 0..16 (o jogo anima dentro do quadro)
        template = json.loads((pack / "assets/model_templates/models/block/prismarine/v1/block.json").read_text())
        uvs = [c["uv"] for el in template["elements"] for c in el["faces"].values()]
        if any(max(uv) > 16 or min(uv) < 0 for uv in uvs):
            erros.append("UV fora de 0..16 num template de textura animada")
        # avisos: quadro que não existe, e pilha sem .mcmeta
        ruim = {"animation": {"frames": [0, 1, 7]}}
        r = escrever_bloco("prisma_b", [FORMAS["cubo"]], faces, {"A": {**textura, "nome": "prisma_b", "mcmeta": ruim}}, {}, pack)
        if not any("quadro 7" in a for a in r.avisos):
            erros.append(f"aviso do quadro inexistente: {r.avisos}")
        sem = {k: v for k, v in textura.items() if k != "mcmeta"}
        r = escrever_bloco("prisma_c", [FORMAS["cubo"]], faces, {"A": {**sem, "nome": "prisma_c"}}, {}, pack)
        if not any("nenhum .mcmeta" in a for a in r.avisos):
            erros.append(f"aviso da pilha sem .mcmeta: {r.avisos}")
        # textura de tamanho torto: erro claro, sem gravar
        try:
            escrever_bloco("torta", [FORMAS["cubo"]], faces, {"A": {"nome": "torta", "imagem": Image.new("RGBA", (16, 20)), "relevo": relevo}}, {}, pack)
            erros.append("textura 16x20 deveria dar erro")
        except ValueError as erro:
            if "16x20" not in str(erro):
                erros.append(f"mensagem do tamanho: {erro}")
        # um extra animado e uma variação com a mesma textura em duas versões: o .mcmeta de cada uma
        extra = {"nome": "dark_prismarine", "prefixo": "", "peso": 1, "texturas": {"A": {"nome": "dark_prismarine", "imagem": pilha(2), "mcmeta": {"animation": {"frametime": 20}}}}, "variacoes": []}
        escrever_bloco("prismarine", [FORMAS["cubo"]], faces, {"A": textura}, {}, pack, extras=[extra])
        if json.loads((pack / "assets/minecraft/textures/block/dark_prismarine.png.mcmeta").read_text()) != {"animation": {"frametime": 20}}:
            erros.append("o .mcmeta do extra animado")

        # o JSON do projeto leva o .mcmeta e os quadros, e volta igual
        proj = Projeto("prismarine", molde=Molde("", ["cubo"], {f: "A" for f in FACES}, {"A": Textura.de_dict({**textura, "relevo": relevo})}))
        p = de_json(json.loads(json.dumps(para_json(proj)))).argumentos()
        t = next(iter(p["texturas"].values()))
        if t.get("mcmeta") != MCMETA or t["imagem"].size != (16, 64):
            erros.append("o projeto perdeu o .mcmeta ou os quadros")

    if erros:
        print("FALHOU:")
        for x in erros:
            print(" -", x)
        return 1
    print("OK: texturas animadas (quadros, .mcmeta, extras, projeto e escritor).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
