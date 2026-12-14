"""Confere blocos extras e variações: carregar PNGs, copiar e ida e volta pelo JSON do projeto.
Rode: python tests/test_blocos.py"""

import json
import os
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from pack.blocos import (
    carregar_extras,
    carregar_variacoes,
    copiar_extra,
)
from projeto.dados import Bloco, Variacao


def main():
    erros = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def png(nome, tamanho=(16, 16), cor=(10, 20, 30, 255)):
            Image.new("RGBA", tamanho, cor).save(tmp / f"{nome}.png")
            return str(tmp / f"{nome}.png")

        boa, outra, grande = png("spruce_planks"), png("Birch Planks"), png("grande", (32, 32))
        (tmp / "quebrado.png").write_text("não é uma imagem")

        # blocos extras: o nome vem do arquivo, e problemas são explicados sem derrubar o resto
        novos, problemas = carregar_extras(
            [boa, outra, grande, str(tmp / "quebrado.png"), png("oak_planks")], "A", ["oak_planks"]
        )
        if [e["nome"] for e in novos] != ["spruce_planks", "birch_planks"]:
            erros.append(f"extras: {[e['nome'] for e in novos]}")
        if len(problemas) != 3 or not any("32x32" in p for p in problemas) or not any("já existe" in p for p in problemas):
            erros.append(f"extras: problemas {problemas}")
        e0 = novos[0]
        if e0["peso"] != 1 or e0["variacoes"] != [] or e0["prefixo"] != "" or "A" not in e0["texturas"]:
            erros.append(f"extras: formato {e0.keys()}")

        # variações: uma por PNG, peso 1, molde do projeto
        variacoes, problemas = carregar_variacoes([boa, grande], "A")
        if len(variacoes) != 1 or len(problemas) != 1:
            erros.append(f"variações: {len(variacoes)} novas, problemas {problemas}")
        if variacoes[0] != {"peso": 1, "molde": "", "texturas": {"A": {"nome": "spruce_planks", "imagem": variacoes[0]["texturas"]["A"]["imagem"]}}}:
            erros.append("variações: formato")

        # cópia: editar a cópia (espelhar, girar) não pode mexer no original
        e0["variacoes"] = [{"peso": 2, "molde": "planks_b", "texturas": variacoes[0]["texturas"]}]
        copia = copiar_extra(e0)
        copia["variacoes"][0]["texturas"]["A"]["imagem"].putpixel((0, 0), (255, 0, 0, 255))
        if e0["variacoes"][0]["texturas"]["A"]["imagem"].getpixel((0, 0)) == (255, 0, 0, 255):
            erros.append("cópia: a imagem não foi copiada")
        if copia["variacoes"][0]["peso"] != 2 or copia["variacoes"][0]["molde"] != "planks_b":
            erros.append("cópia: peso/molde")

        # ida e volta pelo JSON: as texturas são identificadas pelo índice
        indices, mapa = {"A": "0"}, {"0": "chave_nova"}
        e0["peso"] = 3
        e0["prefixo"] = "spruce"
        ida = json.loads(json.dumps(Bloco.de_dict(e0).para_json(indices)))  # tem de ser JSON de verdade
        volta = Bloco.de_json(ida, mapa).para_dict()
        if volta["nome"] != "spruce_planks" or volta["prefixo"] != "spruce" or volta["peso"] != 3:
            erros.append(f"json: {volta['nome']} {volta['prefixo']} {volta['peso']}")
        if list(volta["texturas"]) != ["chave_nova"] or volta["texturas"]["chave_nova"]["nome"] != "spruce_planks":
            erros.append("json: textura base")
        v = volta["variacoes"][0]
        if v["peso"] != 2 or v["molde"] != "planks_b" or v["texturas"]["chave_nova"]["imagem"].size != (16, 16):
            erros.append("json: variação")
        if volta["texturas"]["chave_nova"]["imagem"].tobytes() != e0["texturas"]["A"]["imagem"].tobytes():
            erros.append("json: a imagem mudou na ida e volta")

        # formato antigo (sem peso, sem variações, sem molde) ainda é lido
        antigo = {"nome": "x", "texturas": {"0": {"nome": "x", "png": ida["texturas"]["0"]["png"]}}}
        lido = Bloco.de_json(antigo, mapa).para_dict()
        if lido["peso"] != 1 or lido["variacoes"] != [] or lido["prefixo"] != "":
            erros.append("json: projeto antigo")
        v2 = Variacao.de_json(Variacao.de_dict(variacoes[0]).para_json(indices), mapa).para_dict()
        if v2["peso"] != 1 or v2["molde"] != "":
            erros.append("json: variação simples")

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: blocos extras e variações (carregar, copiar, JSON do projeto).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
