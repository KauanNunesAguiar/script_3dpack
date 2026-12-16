"""Os dados de um projeto, como o programa os entende (sem tkinter e sem arquivos):

  Textura   uma imagem (16x16, ou uma pilha de quadros se animada) com nome e, nas texturas do
            molde, o relevo (grade 16x16) e o .mcmeta
  Variacao  outra textura para o mesmo bloco, com peso, molde de outro projeto ou relevo próprio
  Bloco     um bloco extra que reaproveita os templates do molde (textura da base e variações)
  Molde     o que é compartilhado: as formas geradas, que textura vai em cada face e o relevo
  Projeto   o bloco principal + o molde + os blocos extras

O editor e o escritor (pack/escritor.py) trabalham com dicionários simples; cada classe converte
de e para eles (de_dict / para_dict). O arquivo em disco, as versões e a migração ficam em
projeto/arquivo.py. As imagens e grades não são copiadas nas conversões: copie antes de editar.
"""

from dataclasses import dataclass, field

from nucleo.imagens import png_de_base64, png_em_base64


def _grade(grade):
    return [[float(v) for v in linha] for linha in grade]


@dataclass
class Textura:
    nome: str
    imagem: object  # PIL.Image: 16x16, ou 16 x (16 * quadros) em texturas animadas
    relevo: list | None = None  # só nas texturas do molde
    mcmeta: dict | None = None  # animação (o <png>.mcmeta)

    @classmethod
    def de_dict(cls, d):
        return cls(d["nome"], d["imagem"], d.get("relevo"), d.get("mcmeta"))

    def para_dict(self):
        d = {"nome": self.nome, "imagem": self.imagem}
        if self.relevo is not None:
            d["relevo"] = self.relevo
        if self.mcmeta is not None:
            d["mcmeta"] = self.mcmeta
        return d

    def para_json(self):
        d = {"nome": self.nome, "png": png_em_base64(self.imagem)}
        if self.relevo is not None:
            d["relevo"] = self.relevo
        if self.mcmeta is not None:
            d["mcmeta"] = self.mcmeta
        return d

    @classmethod
    def de_json(cls, d):
        relevo = _grade(d["relevo"]) if d.get("relevo") is not None else None
        return cls(d["nome"], png_de_base64(d["png"]), relevo, d.get("mcmeta"))


def _texturas_de_dicts(dicts):
    return {k: Textura.de_dict(t) for k, t in dicts.items()}


def _texturas_para_json(texturas, indices):
    return {indices[k]: t.para_json() for k, t in texturas.items() if k in indices}


@dataclass
class Variacao:
    """Uma variação (2, 3...) do bloco. `relevo` = {chave da textura: grade}, só nas variações
    do bloco principal que têm model próprio (v2, v3... do molde); molde = vazio usa o do projeto."""

    peso: int = 1
    molde: str = ""
    texturas: dict = field(default_factory=dict)  # {chave da textura do molde: Textura}
    relevo: dict | None = None

    @classmethod
    def de_dict(cls, d):
        return cls(d.get("peso", 1), d.get("molde", ""), _texturas_de_dicts(d["texturas"]), d.get("relevo") or None)

    def para_dict(self):
        d = {"peso": self.peso, "molde": self.molde, "texturas": {k: t.para_dict() for k, t in self.texturas.items()}}
        if self.relevo:
            d["relevo"] = self.relevo
        return d

    def para_json(self, indices):
        d = {"peso": self.peso, "molde": self.molde, "texturas": _texturas_para_json(self.texturas, indices)}
        if self.relevo:
            d["relevo"] = {indices[k]: g for k, g in self.relevo.items() if k in indices}
        return d

    @classmethod
    def de_json(cls, d, mapa):
        relevo = {mapa[k]: _grade(g) for k, g in d["relevo"].items()} if d.get("relevo") else None
        texturas = {mapa[k]: Textura.de_json(t) for k, t in d["texturas"].items()}
        return cls(int(d.get("peso", 1)), d.get("molde", ""), texturas, relevo)


@dataclass
class Bloco:
    """Um bloco extra: usa os templates do molde com outras texturas. `texturas` e `peso` são os
    da variação 1 (a base); `variacoes` são as 2, 3..."""

    nome: str
    prefixo: str = ""
    peso: int = 1
    texturas: dict = field(default_factory=dict)
    variacoes: list = field(default_factory=list)

    @classmethod
    def de_dict(cls, d):
        return cls(
            d["nome"], d.get("prefixo", ""), d.get("peso", 1), _texturas_de_dicts(d["texturas"]),
            [Variacao.de_dict(v) for v in d.get("variacoes", [])],
        )

    def para_dict(self):
        return {
            "nome": self.nome, "prefixo": self.prefixo, "peso": self.peso,
            "texturas": {k: t.para_dict() for k, t in self.texturas.items()},
            "variacoes": [v.para_dict() for v in self.variacoes],
        }

    def para_json(self, indices):
        return {
            "nome": self.nome, "prefixo": self.prefixo, "peso": self.peso,
            "texturas": _texturas_para_json(self.texturas, indices),
            "variacoes": [v.para_json(indices) for v in self.variacoes],
        }

    @classmethod
    def de_json(cls, d, mapa):
        return cls(
            d["nome"], d.get("prefixo", ""), int(d.get("peso", 1)),
            {mapa[k]: Textura.de_json(t) for k, t in d["texturas"].items()},
            [Variacao.de_json(v, mapa) for v in d.get("variacoes", [])],
        )


@dataclass
class Molde:
    """O que os blocos do projeto compartilham. `nome` vazio = o nome do bloco principal."""

    nome: str = ""
    formas: list = field(default_factory=lambda: ["cubo"])  # ids das formas (formas/registro.py)
    faces: dict = field(default_factory=dict)  # {face: chave da textura}
    texturas: dict = field(default_factory=dict)  # {chave: Textura, com relevo}
    # ajustes de relevo por forma, {id da forma: ajuste} (nucleo/ajuste.py); só as formas ajustadas
    ajustes: dict = field(default_factory=dict)


@dataclass
class Projeto:
    nome: str = "bloco"
    prefixo: str = ""  # vazio = automático (oak_planks -> oak)
    peso: int = 1  # o da variação 1 do bloco principal
    molde: Molde = field(default_factory=Molde)
    variacoes: list = field(default_factory=list)  # as variações 2, 3... do bloco principal
    extras: list = field(default_factory=list)  # list[Bloco]

    @classmethod
    def de_argumentos(cls, nome, prefixo, molde, formas, peso, faces, texturas, extras, variacoes, ajustes=None):
        """A partir dos dicionários do editor e do escritor (veja escrever_bloco)."""
        return cls(
            nome, prefixo, peso,
            Molde(molde, list(formas), dict(faces), _texturas_de_dicts(texturas), dict(ajustes or {})),
            [Variacao.de_dict(v) for v in variacoes],
            [Bloco.de_dict(e) for e in extras],
        )

    def argumentos(self):
        """Os argumentos de escrever_bloco (e o estado do editor): dicionários simples."""
        return {
            "nome": self.nome,
            "prefixo": self.prefixo,
            "molde": self.molde.nome,
            "formas": list(self.molde.formas),
            "peso": self.peso,
            "faces": dict(self.molde.faces),
            "texturas": {k: t.para_dict() for k, t in self.molde.texturas.items()},
            "extras": [e.para_dict() for e in self.extras],
            "variacoes": [v.para_dict() for v in self.variacoes],
            "ajustes": dict(self.molde.ajustes),
        }
