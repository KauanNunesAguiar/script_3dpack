"""Confere as ferramentas novas (pincel, deslocar, bisel, ruído, mosaico, mapa de alturas),
o palpite de molde e a busca do PNG irmão. Não precisa de janela.
Rode: python tests/test_ferramentas.py"""

import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from nucleo.grade import nova_grade
from nucleo.imagens import irma_da_textura
from pack.nomes import molde_sugerido, nome_do_bloco_do_png
from ui.ferramentas import (
    biselar,
    camada_do_relevo,
    deslocar,
    mapa_para_relevo,
    montar_mosaico,
    pixels_do_pincel,
    relevo_para_mapa,
    ruido,
)


def main():
    erros = []

    # pincel: quadrado em volta do clique, cortado nas bordas da textura
    if pixels_do_pincel(5, 5, 1) != [(5, 5)]:
        erros.append("pincel 1")
    if sorted(pixels_do_pincel(5, 5, 3)) != sorted((5 + a, 5 + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
        erros.append("pincel 3")
    p2 = pixels_do_pincel(5, 5, 2)
    if len(p2) != 4 or (5, 5) not in p2:
        erros.append(f"pincel 2: {p2}")
    canto = pixels_do_pincel(0, 15, 3)
    if len(canto) != 4 or any(not (0 <= x < 16 and 0 <= z < 16) for x, z in canto):
        erros.append(f"pincel no canto: {canto}")

    # deslocar: o relevo e a imagem andam juntos, e o que sai volta pelo outro lado
    g = nova_grade()
    g[2][1] = 1.0
    g[0][15] = 0.5
    imagem = Image.new("RGBA", (16, 16), (0, 0, 0, 255))
    imagem.putpixel((1, 2), (255, 0, 0, 255))
    imagem.putpixel((15, 0), (0, 255, 0, 255))
    ng, ni = deslocar(g, imagem, 3, 1)
    if ng[3][4] != 1.0 or ni.getpixel((4, 3)) != (255, 0, 0, 255):
        erros.append("deslocar (3, 1): o pixel (1,2) deveria ir para (4,3)")
    if ng[1][2] != 0.5 or ni.getpixel((2, 1)) != (0, 255, 0, 255):
        erros.append("deslocar: o pixel (15,0) deveria voltar em (2,1)")
    voltou, vi = deslocar(*deslocar(g, imagem, 5, -7), -5, 7)
    if voltou != g or vi.tobytes() != imagem.tobytes():
        erros.append("deslocar e voltar deveria dar o original")
    if g[2][1] != 1.0:
        erros.append("deslocar não pode mexer na grade original")

    # bisel: a borda do platô desce, o miolo fica; a do poço sobe; nada passa do zero
    g = nova_grade()
    for z in range(4, 9):
        for x in range(4, 9):
            g[z][x] = 1.0
    g[12][12] = -1.0
    g[12][13] = -1.0
    g[1][1] = 0.25
    mudou = biselar(g, 0.5)
    if g[6][6] != 1.0 or g[4][4] != 0.5 or g[4][6] != 0.5 or g[8][8] != 0.5:
        erros.append(f"bisel do platô: miolo {g[6][6]}, bordas {g[4][4]} {g[4][6]} {g[8][8]}")
    if g[5][5] != 1.0:
        erros.append("bisel: o segundo anel não pode descer")
    if g[12][12] != -0.5 or g[12][13] != -0.5:
        erros.append(f"bisel do poço: {g[12][12]} {g[12][13]}")
    if g[1][1] != 0.0:
        erros.append(f"bisel: 0,25 menos 0,5 não pode passar do zero ({g[1][1]})")
    if mudou != 16 + 2 + 1:
        erros.append(f"bisel mudou {mudou} pixels (esperado 19)")
    # platô encostado na borda da textura: o lado da borda não é chanfrado
    g = nova_grade()
    for z in range(0, 3):
        for x in range(0, 3):
            g[z][x] = 1.0
    biselar(g, 0.5)
    if g[0][0] != 1.0 or g[0][1] != 1.0 or g[2][2] != 0.5 or g[1][2] != 0.5:
        erros.append(f"bisel na borda da textura: {g[0][0]} {g[0][1]} {g[2][2]} {g[1][2]}")

    # ruído: a mesma semente dá o mesmo resultado, a densidade vale, e não pisa no que já existe
    a, b = nova_grade(), nova_grade()
    na, nb = ruido(a, 0.5, 0.25, 42), ruido(b, 0.5, 0.25, 42)
    if a != b or na != nb:
        erros.append("ruído: a mesma semente deveria dar o mesmo resultado")
    if not 30 <= na <= 100:
        erros.append(f"ruído: {na} pixels com densidade 25% (de 256)")
    c = nova_grade()
    ruido(c, 0.5, 0.25, 43)
    if c == a:
        erros.append("ruído: sementes diferentes deveriam dar resultados diferentes")
    d = nova_grade()
    d[0][0] = -1.0
    ruido(d, 0.5, 1.0, 1)
    if d[0][0] != -1.0 or sum(1 for linha in d for h in linha if h == 0.5) != 255:
        erros.append("ruído com so_zeros: não pode apagar o relevo existente")
    e = nova_grade()
    e[0][0] = -1.0
    ruido(e, 0.5, 1.0, 1, so_zeros=False)
    if e[0][0] != 0.5:
        erros.append("ruído sem so_zeros deveria sobrescrever")

    # mosaico: 3x3 repetições, com o relevo por cima
    g = nova_grade()
    g[1][1] = 1.0
    imagem = Image.new("RGBA", (16, 16), (10, 20, 30, 255))
    m = montar_mosaico(imagem, g, 3)
    if m.size != (48, 48):
        erros.append(f"mosaico: tamanho {m.size}")
    if m.getpixel((1, 1)) != m.getpixel((17, 1)) or m.getpixel((1, 1)) != m.getpixel((33, 33)):
        erros.append("mosaico: as peças deveriam ser iguais")
    if m.getpixel((1, 1)) == m.getpixel((2, 2)):
        erros.append("mosaico: o relevo deveria aparecer por cima da textura")
    if montar_mosaico(imagem, g, 2, so_relevo=True).getpixel((5, 5)) != (200, 200, 200, 255):
        erros.append("mosaico só do relevo")
    if camada_do_relevo(g).getpixel((1, 1))[:3] != (255, 0, 0):
        erros.append("camada do relevo: positivo é vermelho")

    # mapa de alturas: ida e volta exata para múltiplos do passo (0,05), neutro = 128
    g = nova_grade()
    for i, h in enumerate((1.5, -1.5, 1.0, -0.55, 0.05, -0.05, 0.25, 1.35)):
        g[0][i] = h
    mapa = relevo_para_mapa(g)
    if mapa.mode != "L" or mapa.size != (16, 16) or mapa.getpixel((9, 9)) != 128:
        erros.append("mapa: formato ou neutro")
    if mapa.getpixel((0, 0)) != 255 or mapa.getpixel((1, 0)) != 1:
        erros.append(f"mapa: extremos {mapa.getpixel((0, 0))} {mapa.getpixel((1, 0))}")
    if mapa_para_relevo(mapa) != g:
        erros.append("mapa: ida e volta não deu o original")
    # a ida e volta vale para qualquer múltiplo de 0,05 entre -1,5 e 1,5
    g = nova_grade()
    valores = [round(i * 0.05, 2) for i in range(-30, 31)]  # os 61 valores possíveis
    for k, h in enumerate(valores):
        g[k // 16][k % 16] = h
    if mapa_para_relevo(relevo_para_mapa(g)) != g:
        erros.append("mapa: ida e volta falhou para algum múltiplo de 0,05")
    # um PNG colorido e com transparência também vira altura (transparente = neutro)
    colorido = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    colorido.putpixel((0, 0), (255, 255, 255, 255))
    colorido.putpixel((1, 0), (0, 0, 0, 255))
    r = mapa_para_relevo(colorido)
    if r[0][0] != 1.5 or r[0][1] != -1.5 or r[5][5] != 0.0:
        erros.append(f"mapa colorido: {r[0][0]} {r[0][1]} {r[5][5]}")
    try:
        mapa_para_relevo(Image.new("L", (32, 32)))
        erros.append("mapa de 32x32 deveria dar erro")
    except ValueError:
        pass

    # palpite do molde
    esperado = {
        "oak_planks": "planks", "stone_bricks": "bricks", "oak_log": "log", "oak_wood": "wood",
        "stripped_oak_log": "stripped_log", "cobblestone": "", "quartz_block": "block",
    }
    for nome, molde in esperado.items():
        if molde_sugerido(nome) != molde:
            erros.append(f"molde de {nome}: {molde_sugerido(nome)!r} (esperado {molde!r})")

    # nome do bloco a partir do PNG
    for arquivo, nome in {"oak_log_top": "oak_log", "grass_block_side": "grass_block", "oak_planks": "oak_planks", "_top": "_top", "x_bottom": "x"}.items():
        if nome_do_bloco_do_png(arquivo) != nome:
            erros.append(f"nome do bloco de {arquivo}: {nome_do_bloco_do_png(arquivo)!r}")

    # PNG irmão
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for nome in ("oak_log", "oak_log_top", "bone_block_side", "bone_block_end", "grass_block_side", "grass_block_top", "grass_block_bottom"):
            Image.new("RGBA", (16, 16)).save(tmp / f"{nome}.png")
        achou = lambda c, s: (irma_da_textura(str(tmp / c), s) or "").replace(str(tmp) + os.sep, "")
        if achou("oak_log.png", ("_top", "_end")) != "oak_log_top.png":
            erros.append("irmã do oak_log")
        if achou("bone_block_side.png", ("_top", "_end")) != "bone_block_end.png":
            erros.append("irmã do bone_block_side")
        if achou("grass_block_side.png", ("_bottom",)) != "grass_block_bottom.png":
            erros.append("irmã de baixo do grass_block")
        if irma_da_textura(str(tmp / "oak_log_top.png"), ("_end",)) is not None:
            erros.append("não deveria achar irmã inexistente")

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: pincel, deslocar, bisel, ruído, mosaico, mapa de alturas, palpite de molde e PNG irmão.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
