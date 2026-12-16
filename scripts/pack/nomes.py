"""Nomes dos arquivos e dos models de um bloco.

Três nomes mandam em tudo:
  nome     o bloco em si (oak_planks): model do cubo e nome da textura
  prefixo  o que vem antes de _slab, _stairs, _wall... (oak -> oak_slab, oak_stairs)
  molde    a pasta dos templates (planks): vários blocos podem usar o mesmo molde

Dentro da pasta do molde há uma subpasta por versão do model: v1 (a base), v2, v3...
A variação 2 de todos os blocos do molde usa o mesmo v2, e assim por diante.
"""

from dataclasses import dataclass

from pack.caminhos import NS_JOGO, NS_TEMPLATES

# o final do nome do bloco que não entra no nome das variantes (oak_planks -> oak_slab)
_REGRAS = (
    ("_planks", ""), ("_bricks", "_brick"), ("_tiles", "_tile"), ("_block", ""),
    ("_carpet", ""), ("_wool", ""),  # white_wool ou white_carpet -> white_carpet
)
_EXATOS = {"bricks": "brick"}


def prefixo_automatico(nome):
    """Palpite do prefixo no padrão do vanilla. cobblestone -> cobblestone (cobblestone_slab),
    oak_planks -> oak, stone_bricks -> stone_brick, quartz_block -> quartz, white_wool -> white.
    Quando o palpite não serve, é só preencher o prefixo na interface."""
    if nome in _EXATOS:
        return _EXATOS[nome]
    for fim, troca in _REGRAS:
        if nome.endswith(fim) and len(nome) > len(fim):
            return nome[: -len(fim)] + troca
    return nome


SUFIXOS_DE_FACE = ("_top", "_side", "_end", "_bottom")


def nome_do_bloco_do_png(arquivo):
    """Nome do bloco a partir do nome do PNG, sem o sufixo de face: oak_log_top -> oak_log."""
    for sufixo in SUFIXOS_DE_FACE:
        if arquivo.endswith(sufixo) and len(arquivo) > len(sufixo):
            return arquivo[: -len(sufixo)]
    return arquivo


# o final do nome do bloco que dá o molde (oak_planks -> planks, oak_log -> log)
_FINAIS_DO_MOLDE = ("planks", "bricks", "tiles", "block", "log", "wood", "stem", "hyphae")


def molde_sugerido(nome):
    """Palpite do molde para o nome do bloco, ou "" se não houver: oak_planks -> planks,
    stripped_oak_log -> stripped_log. É só uma sugestão: o molde vazio continua valendo o nome."""
    for final in _FINAIS_DO_MOLDE:
        if nome.endswith("_" + final):
            return ("stripped_" if nome.startswith("stripped_") else "") + final
    return ""


@dataclass(frozen=True)
class NomesDoBloco:
    nome: str
    prefixo: str
    molde: str

    def base(self, forma):
        """Cubo usa o nome (oak_planks); slab, escada etc. usam o prefixo (oak)."""
        return self.prefixo if forma.usa_prefixo else self.nome

    def id_do_bloco(self, forma):
        """Id do bloco no jogo, também o nome do blockstate: oak_planks, oak_slab, oak_stairs."""
        return self.base(forma) + forma.bloco

    def modelo_do_jogo(self, forma, parte, variacao=1):
        """A variação 1 mantém os nomes normais (oak_slab); as outras ganham _v2, _v3...
        logo depois da base: oak_v2_slab, oak_v3_stairs/east, oak_planks_v2."""
        base = self.base(forma) + ("" if variacao == 1 else f"_v{variacao}")
        return f"{NS_JOGO}:block/{base}{parte.sufixo}"

    def template(self, parte, molde=None, versao=1):
        """Template da parte: <molde>/v<versao>/<arquivo>. A versão 1 é a base do molde; uma
        variação com model próprio usa a versão do número dela (v2, v3...). Uma variação também
        pode usar o molde de outro projeto, e então vale a v1 dele."""
        return f"{NS_TEMPLATES}:block/{molde or self.molde}/v{versao}/{parte.arquivo}"
