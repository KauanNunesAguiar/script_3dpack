"""Contrato de uma forma de bloco (cubo, slab, escada, e no futuro parede e cerca)."""

from dataclasses import dataclass

from nucleo.parte import Parte


@dataclass(frozen=True)
class Forma:
    id: str  # chave interna, também gravada no projeto
    nome: str  # como aparece na interface
    parent: str  # parent dos templates gerados
    partes: tuple[Parte, ...]  # um template e um model do jogo por parte
    bloco: str = ""  # sufixo do id do bloco: "" (cobblestone), "_slab", "_stairs"
    # slab, escada, parede e cerca usam o prefixo (oak_slab); o cubo usa o nome (oak_planks)
    usa_prefixo: bool = False
    # blockstate: pares (estado, id da parte). A parte pode ser de outra forma
    # (o slab duplo usa o cubo). Ex.: ("type=bottom", "slab_baixo")
    estados: tuple[tuple[str, str], ...] = ()
    # blockstate multipart (cerca, parede): lista de (condição, id da parte). A condição é uma tupla
    # de pares (propriedade, valor), todos precisando valer; vazia = sempre. Ex.: ((("north", "true"),), "cerca_lado_north").
    # Uma forma usa "estados" OU "multipart", nunca os dois.
    multipart: tuple[tuple[tuple[tuple[str, str], ...], str], ...] = ()
    # rotação (x, y), em graus, que o blockstate aplica ao model de um estado: pares
    # (estado, (x, y)). O pilar usa o mesmo model horizontal nos eixos x e z, girado.
    rotacoes: tuple[tuple[str, tuple[int, int]], ...] = ()
    # giro aleatório (stone, dirt, sand...): cada opção do blockstate vira quatro, com y 0, 90, 180 e 270,
    # todas com o mesmo peso, e o jogo sorteia uma. Soma-se à rotação do estado, se houver.
    giro_aleatorio: bool = False
    # parte que o item mostra no inventário e na mão. O item usa o model <bloco><sufixo da forma>
    # (ex.: block/cobblestone_stairs); se nenhuma parte tem esse nome, ele é gerado.
    item: str = ""
