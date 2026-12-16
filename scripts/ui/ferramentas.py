"""Ferramentas de edição sobre a textura e o relevo: balde, pincel, preencher, inverter,
espelhar, girar, deslocar, retângulo, bisel, ruído, mosaico e o mapa de alturas em PNG.
Nada aqui usa janela (tkinter), então tudo dá para testar."""

import random

from PIL import Image, ImageChops

from nucleo.imagens import n_quadros, por_quadro, quadro
from nucleo.minecraft import TAMANHO

RELEVO_MAX = 1.5  # o mesmo limite do controle de relevo da interface (ui/constantes.py)
PASSO_RELEVO = 0.05
CINZA_NEUTRO = 128  # no mapa de alturas em PNG, o cinza médio é "sem relevo"


def alvos_do_balde(imagem, x, z, contiguo):
    """Pixels com a mesma cor do clicado. Contíguo = só os que estão ligados ao clique."""
    pixels = imagem.load()
    cor = pixels[x, z]
    if not contiguo:
        return [
            (a, b)
            for b in range(TAMANHO)
            for a in range(TAMANHO)
            if pixels[a, b] == cor
        ]
    pilha, visto, saida = [(x, z)], {(x, z)}, []
    while pilha:
        a, b = pilha.pop()
        saida.append((a, b))
        for na, nb in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
            if (
                0 <= na < TAMANHO
                and 0 <= nb < TAMANHO
                and (na, nb) not in visto
                and pixels[na, nb] == cor
            ):
                visto.add((na, nb))
                pilha.append((na, nb))
    return saida


def preencher(grade, valor):
    """Altera a grade in place: todos os pixels recebem o mesmo valor."""
    for z in range(TAMANHO):
        for x in range(TAMANHO):
            grade[z][x] = valor


def inverter(grade):
    """Altera a grade in place: troca positivo por negativo."""
    for z in range(TAMANHO):
        for x in range(TAMANHO):
            grade[z][x] = -grade[z][x]


def espelhar_imagem(imagem, horizontal):
    """Espelha cada quadro (numa textura animada a ordem dos quadros não muda)."""
    lado = Image.Transpose.FLIP_LEFT_RIGHT if horizontal else Image.Transpose.FLIP_TOP_BOTTOM
    return por_quadro(imagem, lambda q: q.transpose(lado))


def girar_imagem(imagem):
    return por_quadro(imagem, lambda q: q.transpose(Image.Transpose.ROTATE_270))


def espelhar(grade, imagem, horizontal):
    """Devolve (nova_grade, nova_imagem) espelhadas na horizontal ou na vertical."""
    if horizontal:
        nova = [linha[::-1] for linha in grade]
    else:
        nova = [linha[:] for linha in grade[::-1]]
    return nova, espelhar_imagem(imagem, horizontal)


def girar(grade, imagem):
    """Gira 90° no sentido horário. Devolve (nova_grade, nova_imagem)."""
    n = TAMANHO
    nova = [[grade[n - 1 - x][z] for x in range(n)] for z in range(n)]
    return nova, girar_imagem(imagem)


def preencher_retangulo(grade, x0, z0, x1, z1, valor):
    """Pinta o retângulo entre dois pixels (incluídos). Devolve True se algo mudou."""
    xa, xb = sorted((x0, x1))
    za, zb = sorted((z0, z1))
    mudou = False
    for z in range(za, zb + 1):
        for x in range(xa, xb + 1):
            if grade[z][x] != valor:
                grade[z][x] = valor
                mudou = True
    return mudou


def pixels_do_pincel(x, z, tamanho):
    """Pixels que o pincel cobre: um quadrado tamanho x tamanho em volta do clicado (em
    tamanho par, o pixel clicado fica no canto de baixo e da direita do centro). Só os que
    estão dentro da textura."""
    inicio = -((tamanho - 1) // 2)
    faixa = range(inicio, inicio + tamanho)
    return [
        (x + dx, z + dz)
        for dz in faixa
        for dx in faixa
        if 0 <= x + dx < TAMANHO and 0 <= z + dz < TAMANHO
    ]


def deslocar_imagem(imagem, dx, dz):
    """Só a imagem, deslocada como em deslocar() (as texturas das variações acompanham a base)."""
    return por_quadro(imagem, lambda q: ImageChops.offset(q, dx % TAMANHO, dz % TAMANHO))


def deslocar(grade, imagem, dx, dz):
    """Move a textura e o relevo dx pixels para a direita e dz para baixo, e o que sai por um
    lado volta pelo outro (como o "Deslocar" dos editores de imagem: serve para achar e
    esconder emendas num mosaico). Devolve (nova_grade, nova_imagem)."""
    n = TAMANHO
    nova = [[grade[(z - dz) % n][(x - dx) % n] for x in range(n)] for z in range(n)]
    return nova, deslocar_imagem(imagem, dx, dz)


def biselar(grade, degrau):
    """Chanfro, no lugar: a borda de cada platô que sai da peça desce `degrau` e a borda de cada
    poço sobe `degrau` (sem passar do zero). Borda = pixel com um vizinho (dentro da textura) que
    sai menos da superfície. Devolve quantos pixels mudaram."""
    n, original, mudou = TAMANHO, [linha[:] for linha in grade], 0
    for z in range(n):
        for x in range(n):
            h = original[z][x]
            if h == 0:
                continue
            vizinhos = [
                original[b][a]
                for a, b in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))
                if 0 <= a < n and 0 <= b < n
            ]
            if h > 0 and any(v < h for v in vizinhos):
                novo = max(round(h - degrau, 4), 0.0)
            elif h < 0 and any(v > h for v in vizinhos):
                novo = min(round(h + degrau, 4), 0.0)
            else:
                continue
            if novo != h:
                grade[z][x] = novo
                mudou += 1
    return mudou


def ruido(grade, valor, densidade, semente, so_zeros=True):
    """Espalha `valor` em pixels sorteados (densidade de 0 a 1), no lugar. A mesma semente dá
    sempre o mesmo resultado. Com so_zeros, não mexe no que já tem relevo. Devolve quantos
    pixels mudaram."""
    sorteio, mudou = random.Random(semente), 0
    for z in range(TAMANHO):
        for x in range(TAMANHO):
            sorteado = sorteio.random() < densidade
            if sorteado and (not so_zeros or grade[z][x] == 0) and grade[z][x] != valor:
                grade[z][x] = valor
                mudou += 1
    return mudou


# ----- como o relevo aparece na tela -----


def filtrar_relevo(relevo, modo):
    """O relevo só com o que sai ("fora") ou só com o que entra ("dentro"); "tudo" devolve o mesmo.
    É só para a vista: não mexe no relevo de verdade."""
    if modo == "fora":
        return [[h if h > 0 else 0.0 for h in linha] for linha in relevo]
    if modo == "dentro":
        return [[h if h < 0 else 0.0 for h in linha] for linha in relevo]
    return relevo


def camada_do_relevo(relevo, maximo=RELEVO_MAX):
    """Imagem RGBA 16x16 com o relevo por cima da textura: vermelho sai, azul entra."""
    camada = Image.new("RGBA", (TAMANHO, TAMANHO), (0, 0, 0, 0))
    for z in range(TAMANHO):
        for x in range(TAMANHO):
            h = relevo[z][x]
            if h != 0:
                t = min(abs(h) / maximo, 1)
                cor = (255, 0, 0) if h > 0 else (0, 160, 255)
                camada.putpixel((x, z), (*cor, int(80 + 175 * t)))
    return camada


def montar_mosaico(imagem, relevo, n=3, so_relevo=False, maximo=RELEVO_MAX, indice_do_quadro=0):
    """A textura com o relevo repetida n x n vezes, para ver se ela emenda com ela mesma.
    Numa textura animada, usa o quadro `indice_do_quadro`."""
    base = Image.new("RGBA", (TAMANHO, TAMANHO), (200, 200, 200, 255)) if so_relevo else quadro(imagem, indice_do_quadro)
    peca = Image.alpha_composite(base.convert("RGBA"), camada_do_relevo(relevo, maximo))
    mosaico = Image.new("RGBA", (TAMANHO * n, TAMANHO * n))
    for i in range(n):
        for j in range(n):
            mosaico.paste(peca, (i * TAMANHO, j * TAMANHO))
    return mosaico


# ----- mapa de alturas em PNG (para pintar o relevo em outro editor de imagem) -----


def relevo_para_mapa(grade, maximo=RELEVO_MAX):
    """Imagem em tons de cinza 16x16: cinza médio (128) = sem relevo, mais claro = sai da peça,
    mais escuro = entra. O relevo máximo (para fora ou para dentro) vira branco ou preto."""
    mapa = Image.new("L", (TAMANHO, TAMANHO))
    for z in range(TAMANHO):
        for x in range(TAMANHO):
            h = max(-maximo, min(maximo, grade[z][x]))
            mapa.putpixel((x, z), CINZA_NEUTRO + round(h / maximo * (255 - CINZA_NEUTRO)))
    return mapa


def mapa_para_relevo(imagem, maximo=RELEVO_MAX, passo=PASSO_RELEVO):
    """O contrário de relevo_para_mapa: cada cinza vira uma altura (arredondada para múltiplos
    de `passo`). Pixels transparentes valem "sem relevo". Exige imagem 16x16."""
    if imagem.size != (TAMANHO, TAMANHO):
        raise ValueError(f"O mapa de alturas precisa ser {TAMANHO}x{TAMANHO} px ({imagem.width}x{imagem.height}).")
    fundo = Image.new("RGBA", imagem.size, (CINZA_NEUTRO,) * 3 + (255,))
    cinzas = Image.alpha_composite(fundo, imagem.convert("RGBA")).convert("L")
    grade = []
    for z in range(TAMANHO):
        linha = []
        for x in range(TAMANHO):
            h = (cinzas.getpixel((x, z)) - CINZA_NEUTRO) / (255 - CINZA_NEUTRO) * maximo
            linha.append(round(round(h / passo) * passo, 4) + 0.0)
        grade.append(linha)
    return grade
