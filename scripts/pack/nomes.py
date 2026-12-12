"""Nomes dos arquivos e dos models de um bloco.

Três nomes mandam em tudo:
  nome     o bloco em si (oak_planks): model do cubo e nome da textura
  prefixo  o que vem antes de _slab, _stairs, _wall... (oak -> oak_slab, oak_stairs)
  molde    a pasta dos templates (planks): vários blocos podem usar o mesmo molde
"""

from dataclasses import dataclass

from pack.caminhos import NS_JOGO, NS_TEMPLATES

# o final do nome do bloco que não entra no nome das variantes (oak_planks -> oak_slab)
_REGRAS = (("_planks", ""), ("_bricks", "_brick"), ("_tiles", "_tile"), ("_block", ""))
_EXATOS = {"bricks": "brick"}


def prefixo_automatico(nome):
    """Palpite do prefixo no padrão do vanilla. cobblestone -> cobblestone (cobblestone_slab),
    oak_planks -> oak, stone_bricks -> stone_brick, quartz_block -> quartz.
    Quando o palpite não serve, é só preencher o prefixo na interface."""
    if nome in _EXATOS:
        return _EXATOS[nome]
    for fim, troca in _REGRAS:
        if nome.endswith(fim) and len(nome) > len(fim):
            return nome[: -len(fim)] + troca
    return nome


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

    def template(self, parte, molde=None):
        """Template da parte. Uma variação pode usar o molde de outro projeto."""
        return f"{NS_TEMPLATES}:block/{molde or self.molde}/{parte.arquivo}"
