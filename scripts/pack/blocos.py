"""Blocos que reaproveitam os templates (o relevo) de um molde, e as variações de cada um.

Formato (em memória e, com as imagens em base64, no arquivo do projeto):

  variação = {"peso": 1, "molde": "", "texturas": {chave: {"nome": "oak_planks_b", "imagem": <PIL>}}}
             peso = chance relativa de o jogo escolher esta variação
             molde = vazio usa os templates do próprio projeto; ou o nome de outro molde já gerado
             relevo = (opcional) {chave: grade 16x16}: a variação tem o relevo, e portanto o model,
                      só dela. O escritor gera templates próprios para ela. Não se combina com
                      "molde" (uma variação usa os templates de outro projeto OU tem relevo próprio).

  bloco extra = {"nome": "spruce_planks", "prefixo": "", "peso": 1, "texturas": {...},
                 "variacoes": [variação, ...]}
                "texturas" e "peso" são os da variação 1 (a base); "variacoes" são as 2, 3...

O bloco principal (o que se pinta) guarda a base em self.texturas, no editor, e só as variações
2, 3... numa lista como esta.
"""

import os

from PIL import Image

from nucleo.imagens import png_de_base64, png_em_base64
from nucleo.minecraft import TAMANHO
from pack.caminhos import nome_de_recurso


def _ler_png(caminho):
    """Devolve (imagem, None) ou (None, explicação do problema)."""
    arquivo = os.path.splitext(os.path.basename(caminho))[0]
    try:
        imagem = Image.open(caminho).convert("RGBA")
    except OSError as erro:
        return None, f"{arquivo}: não consegui abrir ({erro})"
    if imagem.size != (TAMANHO, TAMANHO):
        return None, f"{arquivo}: precisa ser {TAMANHO}x{TAMANHO} ({imagem.width}x{imagem.height})"
    return imagem, None


def carregar_extras(caminhos_png, chave, ocupados):
    """Cria um bloco extra por PNG 16x16; o nome do bloco vem do nome do arquivo.
    chave = textura do molde que a imagem substitui. ocupados = nomes que já existem.
    Devolve (novos, problemas); arquivos com problema são pulados e explicados."""
    novos, problemas = [], []
    usados = set(ocupados)
    for caminho in caminhos_png:
        arquivo = os.path.splitext(os.path.basename(caminho))[0]
        nome = nome_de_recurso(arquivo)
        if nome in usados:
            problemas.append(f"{arquivo}: já existe um bloco com esse nome")
            continue
        imagem, problema = _ler_png(caminho)
        if problema:
            problemas.append(problema)
            continue
        usados.add(nome)
        novos.append(
            {
                "nome": nome,
                "prefixo": "",
                "peso": 1,
                "texturas": {chave: {"nome": arquivo, "imagem": imagem}},
                "variacoes": [],
            }
        )
    return novos, problemas


def carregar_variacoes(caminhos_png, chave):
    """Cria uma variação (peso 1, molde do projeto) por PNG 16x16. Devolve (novas, problemas)."""
    novas, problemas = [], []
    for caminho in caminhos_png:
        imagem, problema = _ler_png(caminho)
        if problema:
            problemas.append(problema)
            continue
        arquivo = os.path.splitext(os.path.basename(caminho))[0]
        novas.append({"peso": 1, "molde": "", "texturas": {chave: {"nome": arquivo, "imagem": imagem}}})
    return novas, problemas


# ----- relevo próprio da variação -----


def copiar_relevo(relevo):
    """Cópia de {chave: grade}; as grades são listas de listas e são editadas no lugar."""
    return {k: [linha[:] for linha in grade] for k, grade in relevo.items()}


def dar_relevo_proprio(variacao, chave, grade_base):
    """A variação passa a ter relevo próprio, começando como cópia do relevo da base.
    Devolve False (sem mexer) se ela já usa o molde de outro projeto, que não combina com isso."""
    if variacao.get("molde"):
        return False
    variacao["relevo"] = {chave: [linha[:] for linha in grade_base]}
    return True


def tirar_relevo_proprio(variacao):
    """A variação volta a usar o relevo (os templates) do molde do projeto."""
    variacao.pop("relevo", None)


# ----- cópias (o desfazer guarda o estado inteiro, e as imagens são editáveis) -----


def copiar_skin(texturas):
    return {k: {"nome": x["nome"], "imagem": x["imagem"].copy()} for k, x in texturas.items()}


def copiar_variacao(variacao):
    copia = {
        "peso": variacao.get("peso", 1),
        "molde": variacao.get("molde", ""),
        "texturas": copiar_skin(variacao["texturas"]),
    }
    if variacao.get("relevo"):
        copia["relevo"] = copiar_relevo(variacao["relevo"])
    return copia


def copiar_extra(extra):
    return {
        "nome": extra["nome"],
        "prefixo": extra.get("prefixo", ""),
        "peso": extra.get("peso", 1),
        "texturas": copiar_skin(extra["texturas"]),
        "variacoes": [copiar_variacao(v) for v in extra.get("variacoes", [])],
    }


# ----- arquivo do projeto (as texturas são identificadas pelo índice, como em "texturas") -----


def _skin_para_json(texturas, indices):
    return {
        indices[k]: {"nome": x["nome"], "png": png_em_base64(x["imagem"])}
        for k, x in texturas.items()
        if k in indices
    }


def _skin_de_json(dados, mapa):
    return {
        mapa[k]: {"nome": x["nome"], "imagem": png_de_base64(x["png"])} for k, x in dados.items()
    }


def variacao_para_json(variacao, indices):
    dados = {
        "peso": variacao.get("peso", 1),
        "molde": variacao.get("molde", ""),
        "texturas": _skin_para_json(variacao["texturas"], indices),
    }
    if variacao.get("relevo"):
        dados["relevo"] = {indices[k]: grade for k, grade in variacao["relevo"].items() if k in indices}
    return dados


def variacao_de_json(dados, mapa):
    variacao = {
        "peso": int(dados.get("peso", 1)),
        "molde": dados.get("molde", ""),
        "texturas": _skin_de_json(dados["texturas"], mapa),
    }
    if dados.get("relevo"):
        variacao["relevo"] = {
            mapa[k]: [[float(v) for v in linha] for linha in grade] for k, grade in dados["relevo"].items()
        }
    return variacao


def extra_para_json(extra, indices):
    return {
        "nome": extra["nome"],
        "prefixo": extra.get("prefixo", ""),
        "peso": extra.get("peso", 1),
        "texturas": _skin_para_json(extra["texturas"], indices),
        "variacoes": [variacao_para_json(v, indices) for v in extra.get("variacoes", [])],
    }


def extra_de_json(dados, mapa):
    return {
        "nome": dados["nome"],
        "prefixo": dados.get("prefixo", ""),
        "peso": int(dados.get("peso", 1)),
        "texturas": _skin_de_json(dados["texturas"], mapa),
        "variacoes": [variacao_de_json(v, mapa) for v in dados.get("variacoes", [])],
    }
