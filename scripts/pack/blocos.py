"""Blocos que reaproveitam os templates (o relevo) de um molde, e as variações de cada um.

Formato (em memória; o arquivo do projeto, em base64, é lido e gravado por projeto/arquivo.py):

  variação = {"peso": 1, "molde": "", "texturas": {chave: {"nome": "oak_planks_b", "imagem": <PIL>}}}
             (um bloco de duas texturas, como o pilar, tem duas chaves: a do lado e a da ponta)
             peso = chance relativa de o jogo escolher esta variação
             molde = vazio usa os templates do próprio projeto; ou o nome de outro molde já gerado
             relevo = (opcional, só nas variações 2, 3... do bloco principal) {chave: grade 16x16}:
                      a variação ganha um relevo, e portanto um model, próprio: <molde>/v2, v3...
                      Esse model pertence ao molde: a variação de mesmo número de todos os blocos
                      dele (extras inclusive) o usa. Não se combina com "molde" (uma variação usa
                      os templates de outro projeto OU o model próprio do molde).

  bloco extra = {"nome": "spruce_planks", "prefixo": "", "peso": 1, "texturas": {...},
                 "variacoes": [variação, ...]}
                "texturas" e "peso" são os da variação 1 (a base); "variacoes" são as 2, 3...
                As variações de um extra não têm "relevo": usam o model v2, v3... do molde.

O bloco principal (o que se pinta) guarda a base em self.texturas, no editor, e só as variações
2, 3... numa lista como esta.
"""

import copy
import os

from PIL import Image

from nucleo.imagens import ler_mcmeta, tamanho_valido
from nucleo.minecraft import TAMANHO
from pack.caminhos import nome_de_recurso


def _ler_png(caminho):
    """Devolve (imagem, None) ou (None, explicação do problema)."""
    arquivo = os.path.splitext(os.path.basename(caminho))[0]
    try:
        imagem = Image.open(caminho).convert("RGBA")
    except OSError as erro:
        return None, f"{arquivo}: não consegui abrir ({erro})"
    if not tamanho_valido(imagem):
        return None, (
            f"{arquivo}: precisa ser {TAMANHO}x{TAMANHO}, ou uma textura animada com {TAMANHO} de largura "
            f"e altura múltipla de {TAMANHO} ({imagem.width}x{imagem.height})"
        )
    return imagem, None


# Blocos de duas texturas (pilar: lado e ponta). Cada PNG de ponta tem o nome do de lado mais
# um destes sufixos: oak_log.png + oak_log_top.png. O de lado também pode terminar em _side.
SUFIXOS_PONTA = ("_top", "_end")
SUFIXO_LADO = "_side"


def _como_tupla(chaves):
    return (chaves,) if isinstance(chaves, str) else tuple(chaves)


def _base_e_papel(arquivo):
    """(nome base, "lado" ou "ponta") de um PNG de bloco com duas texturas."""
    for sufixo in SUFIXOS_PONTA:
        if arquivo.endswith(sufixo) and len(arquivo) > len(sufixo):
            return arquivo[: -len(sufixo)], "ponta"
    if arquivo.endswith(SUFIXO_LADO) and len(arquivo) > len(SUFIXO_LADO):
        return arquivo[: -len(SUFIXO_LADO)], "lado"
    return arquivo, "lado"


def _agrupar_png(caminhos_png, duas):
    """[(nome base, {papel: caminho})] e os problemas. Com uma textura, cada PNG é um grupo;
    com duas, os PNGs de lado e de ponta com o mesmo nome base formam um par."""
    grupos, problemas = {}, []
    for caminho in caminhos_png:
        arquivo = os.path.splitext(os.path.basename(caminho))[0]
        base, papel = _base_e_papel(arquivo) if duas else (arquivo, "lado")
        if papel in grupos.setdefault(base, {}):
            problemas.append(f"{arquivo}: já há outra imagem de {papel} para '{base}'")
            continue
        grupos[base][papel] = caminho
    saida = []
    for base, g in grupos.items():
        if duas and len(g) != 2:
            falta = f"ponta ({base}_top.png)" if "ponta" not in g else f"lado ({base}.png)"
            problemas.append(f"{base}: falta a imagem de {falta}")
        elif g:
            saida.append((base, g))
    return saida, problemas


def _ler_texturas(grupo, chaves, avisos):
    """{chave: {"nome", "imagem", "mcmeta"?}} de um grupo (lado e, se houver, ponta), ou
    (None, problema). chaves = (chave do lado,) ou (chave do lado, chave da ponta). O .mcmeta
    ao lado do PNG (textura animada) vem junto; problemas dele vão para `avisos`."""
    texturas = {}
    for chave, papel in zip(chaves, ("lado", "ponta")):
        caminho = grupo[papel]
        imagem, problema = _ler_png(caminho)
        if problema:
            return None, problema
        texturas[chave] = {"nome": os.path.splitext(os.path.basename(caminho))[0], "imagem": imagem}
        mcmeta, aviso = ler_mcmeta(caminho)
        if mcmeta is not None:
            texturas[chave]["mcmeta"] = mcmeta
        if aviso:
            avisos.append(aviso)
    return texturas, None


def carregar_extras(caminhos_png, chaves, ocupados):
    """Cria um bloco extra por PNG 16x16 (ou por par lado + ponta, em blocos de duas texturas);
    o nome do bloco vem do nome do arquivo. chaves = a textura do molde que a imagem substitui,
    ou (lado, ponta). ocupados = nomes que já existem.
    Devolve (novos, problemas); arquivos com problema são pulados e explicados."""
    chaves = _como_tupla(chaves)
    grupos, problemas = _agrupar_png(caminhos_png, len(chaves) == 2)
    novos, usados = [], set(ocupados)
    for base, grupo in grupos:
        nome = nome_de_recurso(base)
        if nome in usados:
            problemas.append(f"{base}: já existe um bloco com esse nome")
            continue
        texturas, problema = _ler_texturas(grupo, chaves, problemas)
        if problema:
            problemas.append(problema)
            continue
        usados.add(nome)
        novos.append({"nome": nome, "prefixo": "", "peso": 1, "texturas": texturas, "variacoes": []})
    return novos, problemas


def carregar_variacoes(caminhos_png, chaves):
    """Cria uma variação (peso 1, molde do projeto) por PNG 16x16, ou por par lado + ponta.
    Devolve (novas, problemas)."""
    chaves = _como_tupla(chaves)
    grupos, problemas = _agrupar_png(caminhos_png, len(chaves) == 2)
    novas = []
    for _, grupo in grupos:
        texturas, problema = _ler_texturas(grupo, chaves, problemas)
        if problema:
            problemas.append(problema)
            continue
        novas.append({"peso": 1, "molde": "", "texturas": texturas})
    return novas, problemas


# ----- relevo próprio da variação -----


def copiar_relevo(relevo):
    """Cópia de {chave: grade}; as grades são listas de listas e são editadas no lugar."""
    return {k: [linha[:] for linha in grade] for k, grade in relevo.items()}


def dar_relevo_proprio(variacao, relevos_base):
    """A variação passa a ter relevo próprio, começando como cópia do relevo da base.
    relevos_base = {chave: grade} de cada textura que o bloco usa (uma, ou duas no pilar).
    Devolve False (sem mexer) se ela já usa o molde de outro projeto, que não combina com isso."""
    if variacao.get("molde"):
        return False
    variacao["relevo"] = copiar_relevo(relevos_base)
    return True


def tirar_relevo_proprio(variacao):
    """A variação volta a usar o relevo (os templates) do molde do projeto."""
    variacao.pop("relevo", None)


# ----- cópias (o desfazer guarda o estado inteiro, e as imagens são editáveis) -----


def copiar_textura(x):
    """Cópia de {"nome", "imagem", "mcmeta"?} (as imagens são editáveis; o .mcmeta é só lido)."""
    copia = {"nome": x["nome"], "imagem": x["imagem"].copy()}
    if x.get("mcmeta") is not None:
        copia["mcmeta"] = copy.deepcopy(x["mcmeta"])
    return copia


def copiar_skin(texturas):
    return {k: copiar_textura(x) for k, x in texturas.items()}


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
