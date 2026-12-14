"""Nomes e caminhos do resource pack.

Estrutura esperada (a raiz do pack fica uma pasta acima de scripts/):

  assets/minecraft/models/block/<bloco>.json                     models que o jogo usa
  assets/minecraft/textures/block/<textura>.png
  assets/model_templates/models/block/_bases/                     parents (block.json, slab.json...)
  assets/model_templates/models/block/<molde>/v1/block.json      templates gerados, uma pasta por versão
  assets/model_templates/models/block/<molde>/v2/block.json      do model (v1 = base, v2 = variação 2...)
  scripts/models/<bloco>.json                                    projeto (relevo e texturas) para reimportar
"""

import re
from pathlib import Path

# scripts/pack/caminhos.py -> parents[1] = scripts/, parents[2] = raiz do pack
RAIZ = Path(__file__).resolve().parents[2]
NOME_PASTA_SCRIPTS = Path(__file__).resolve().parents[1].name

NS_JOGO = "minecraft"
NS_TEMPLATES = "model_templates"
PREFIXO_TEXTURA = f"{NS_JOGO}:block/"
CREDITO = "Made by Kafei :3"

PARENT_MODELO = f"{NS_TEMPLATES}:block/_bases/block"
PARENT_SLAB = f"{NS_TEMPLATES}:block/_bases/slab"


def nome_de_recurso(texto, padrao="bloco"):
    """Nome válido para arquivo/pasta do Minecraft: minúsculas, só a-z, 0-9 e _."""
    return re.sub(r"[^a-z0-9_]", "_", texto.strip().lower()) or padrao


def caminho_do_modelo(localizacao, raiz=RAIZ):
    """'model_templates:block/cobblestone/v1/block'
    -> <raiz>/assets/model_templates/models/block/cobblestone/v1/block.json"""
    ns, _, caminho = localizacao.partition(":")
    return raiz / "assets" / ns / "models" / Path(*(caminho + ".json").split("/"))


def pasta_texturas(raiz=RAIZ):
    return raiz / "assets" / NS_JOGO / "textures" / "block"


def pasta_projetos(raiz=RAIZ):
    return raiz / NOME_PASTA_SCRIPTS / "models"


def arquivo_do_projeto(nome, raiz=RAIZ):
    return pasta_projetos(raiz) / f"{nome}.json"


PARENT_ESCADA = f"{NS_TEMPLATES}:block/_bases/stairs"

# marca gravada nos blockstates gerados: o script só sobrescreve arquivos que ele mesmo gerou
MARCA = ("generator", "gerador de relevo")


def caminho_do_blockstate(id_bloco, raiz=RAIZ):
    return raiz / "assets" / NS_JOGO / "blockstates" / f"{id_bloco}.json"
