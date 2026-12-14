"""Imagens PNG em base64 (usadas para guardar as texturas dentro do JSON do projeto)."""

import base64
import io
import json
import os

from PIL import Image

from nucleo.minecraft import TAMANHO


def png_em_base64(imagem):
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def png_de_base64(texto):
    return Image.open(io.BytesIO(base64.b64decode(texto))).convert("RGBA")


def irma_da_textura(caminho, sufixos):
    """Caminho do PNG "irmão" ao lado de `caminho` (oak_log.png -> oak_log_top.png), com o
    primeiro dos sufixos que existir. O de lado também pode se chamar x_side.png. None se
    nenhum existir."""
    pasta, arquivo = os.path.split(caminho)
    base = os.path.splitext(arquivo)[0]
    if base.endswith("_side"):
        base = base[: -len("_side")]
    for sufixo in sufixos:
        candidato = os.path.join(pasta, f"{base}{sufixo}.png")
        if os.path.isfile(candidato):
            return candidato
    return None


# ----- texturas animadas: vários quadros 16x16 empilhados num PNG 16 x (16 * n) -----


def tamanho_valido(imagem):
    """Uma textura é um quadro 16x16 ou uma pilha de quadros (16 de largura, altura múltipla de 16)."""
    return imagem.width == TAMANHO and imagem.height >= TAMANHO and imagem.height % TAMANHO == 0


def n_quadros(imagem):
    return max(1, imagem.height // TAMANHO)


def quadro(imagem, indice=0):
    """O quadro 16x16 de número `indice` (começando em 0; passa do fim, volta ao primeiro)."""
    i = indice % n_quadros(imagem)
    return imagem.crop((0, i * TAMANHO, TAMANHO, (i + 1) * TAMANHO))


def por_quadro(imagem, funcao):
    """Aplica `funcao` (de um quadro 16x16 para outro) a cada quadro e empilha de novo."""
    if n_quadros(imagem) == 1:
        return funcao(imagem)
    saida = Image.new(imagem.mode, imagem.size)
    for i in range(n_quadros(imagem)):
        saida.paste(funcao(quadro(imagem, i)), (0, i * TAMANHO))
    return saida


def ler_mcmeta(caminho_png):
    """O arquivo <png>.mcmeta ao lado do PNG. Devolve (dados, aviso): dados é o dict, ou None se
    não existe (aviso vazio) ou não dá para ler (aviso explica). Lixo antes do primeiro "{" é
    ignorado e avisado: o jogo não aceitaria o arquivo assim."""
    caminho = caminho_png + ".mcmeta"
    if not os.path.isfile(caminho):
        return None, ""
    try:
        with open(caminho, encoding="utf-8") as arq:
            texto = arq.read()
    except OSError as erro:
        return None, f"não consegui ler {os.path.basename(caminho)} ({erro})"
    aviso = ""
    try:
        dados = json.loads(texto)
    except ValueError:
        inicio = texto.find("{")
        try:
            dados = json.loads(texto[inicio:]) if inicio > 0 else None
        except ValueError:
            dados = None
        if not isinstance(dados, dict):
            return None, f"{os.path.basename(caminho)} não é um JSON válido"
        aviso = f"{os.path.basename(caminho)} tinha {inicio} caractere(s) antes do '{{', ignorado(s) (o jogo não leria o arquivo assim)"
    if not isinstance(dados, dict):
        return None, f"{os.path.basename(caminho)} precisa ser um objeto JSON"
    return dados, aviso


def quadros_do_mcmeta(dados):
    """Números de quadro que a animação do .mcmeta usa (vazio se ela usa todos, em ordem)."""
    frames = ((dados or {}).get("animation") or {}).get("frames") or []
    return {f["index"] if isinstance(f, dict) else f for f in frames if isinstance(f, (int, dict))}
