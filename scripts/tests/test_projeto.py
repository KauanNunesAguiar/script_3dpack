"""Confere a leitura dos projetos gravados e o "regerar projetos": o JSON volta a ser
argumentos do escritor, a listagem, a regeração de vários projetos, os arquivos antigos do lote.
Rode: python tests/test_projeto.py"""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from PIL import Image

from formas.registro import FORMAS
from nucleo.grade import nova_grade
from nucleo.imagens import png_em_base64
from nucleo.minecraft import FACES
from pack.caminhos import pasta_projetos
from pack.escritor import escrever_bloco
from projeto.arquivo import (
    VERSAO_ATUAL, abrir, antigos_do_lote, de_json, listar_projetos, migrar, para_json, regerar_projeto,
    regerar_projetos, salvar,
)
from projeto.dados import Projeto


def projeto_de_json(dados):
    return de_json(dados).argumentos()


def dados_do_projeto(nome, molde="", formas=("cubo", "slab"), cor=(90, 90, 90, 255)):
    relevo = nova_grade()
    relevo[2][2] = 1.0
    relevo[8][8] = -0.5
    return {
        "versao": 5, "nome": nome, "prefixo": "", "molde": molde, "formas": list(formas),
        "peso": 1, "variacoes": [], "extras": [],
        "faces": {f: "0" for f in FACES},
        "texturas": {"0": {"nome": nome, "relevo": relevo, "png": png_em_base64(Image.new("RGBA", (16, 16), cor))}},
    }


def gravar(raiz, dados):
    """Gera o bloco de verdade (como a interface faz) e devolve o caminho do projeto."""
    projeto = de_json(dados)
    p = projeto.argumentos()
    escrever_bloco(
        p["nome"], [FORMAS[f] for f in p["formas"]], p["faces"], p["texturas"], para_json(projeto), raiz,
        prefixo=p["prefixo"], molde=p["molde"], extras=p["extras"], peso=p["peso"], variacoes=p["variacoes"],
    )
    return pasta_projetos(raiz) / f"{p['nome']}.json"


def main():
    erros = []

    # leitura do JSON
    p = projeto_de_json(dados_do_projeto("oak_planks", molde="planks"))
    if p["nome"] != "oak_planks" or p["molde"] != "planks" or p["formas"] != ["cubo", "slab"]:
        erros.append(f"projeto_de_json: {p['nome']} {p['molde']} {p['formas']}")
    if set(p["faces"]) != set(FACES) or len(set(p["faces"].values())) != 1:
        erros.append("projeto_de_json: faces")
    textura = next(iter(p["texturas"].values()))
    if textura["relevo"][2][2] != 1.0 or textura["imagem"].size != (16, 16):
        erros.append("projeto_de_json: textura")
    antigo = {"gerador_dados": dados_do_projeto("velho")}
    if projeto_de_json(antigo)["nome"] != "velho":
        erros.append("JSON antigo com gerador_dados")
    for ruim in ({}, [], {"gerador_dados": None}, {"nada": 1}):
        try:
            projeto_de_json(ruim)
            erros.append(f"{ruim!r} deveria dar erro")
        except ValueError as erro:
            if "dados do gerador" not in str(erro):
                erros.append(f"mensagem: {erro}")
    quebrado = dados_do_projeto("x")
    del quebrado["faces"]["up"]
    try:
        projeto_de_json(quebrado)
        erros.append("projeto sem uma face deveria dar erro")
    except ValueError as erro:
        if "incompletos" not in str(erro):
            erros.append(f"mensagem do projeto incompleto: {erro}")
    if projeto_de_json({**dados_do_projeto("a"), "formas": ["nao_existe"]})["formas"] != ["cubo"]:
        erros.append("forma desconhecida deveria virar cubo")


    # migração e versões
    m = migrar({"texturas": {}, "forma": "slab"})
    if m["formas"] != ["slab"] or "forma" in m or m["versao"] != VERSAO_ATUAL or m["nome"] != "bloco" or m["extras"] != []:
        erros.append(f"migrar (versão 1): {m}")
    if migrar({"texturas": {}})["formas"] != ["cubo"]:
        erros.append("migrar: projeto sem forma deveria ser um cubo")
    if migrar({"gerador_dados": {"texturas": {}, "versao": 3}})["versao"] != VERSAO_ATUAL:
        erros.append("migrar: gerador_dados")
    try:
        migrar({"texturas": {}, "versao": VERSAO_ATUAL + 1})
        erros.append("versão mais nova deveria dar erro")
    except ValueError as erro:
        if "mais nova" not in str(erro):
            erros.append(f"mensagem da versão nova: {erro}")
    sem_relevo = dados_do_projeto("x")
    del sem_relevo["texturas"]["0"]["relevo"]
    try:
        de_json(sem_relevo)
        erros.append("textura do molde sem relevo deveria dar erro")
    except ValueError as erro:
        if "incompletos" not in str(erro):
            erros.append(f"mensagem do relevo ausente: {erro}")

    # ida e volta: Projeto -> JSON -> Projeto -> argumentos
    pr = de_json(dados_do_projeto("oak_planks", molde="planks"))
    j = para_json(pr)
    if j["versao"] != VERSAO_ATUAL or list(j["texturas"]) != ["0"] or set(j["faces"].values()) != {"0"}:
        erros.append(f"para_json: {j['versao']} {list(j['texturas'])}")
    if "gerados" in j:
        erros.append("para_json não deve levar o manifesto")
    a1, a2 = pr.argumentos(), de_json(json.loads(json.dumps(j))).argumentos()
    if (a1["nome"], a1["molde"], a1["formas"], a1["peso"]) != (a2["nome"], a2["molde"], a2["formas"], a2["peso"]):
        erros.append("ida e volta do projeto: campos")
    t1, t2 = next(iter(a1["texturas"].values())), next(iter(a2["texturas"].values()))
    if t1["relevo"] != t2["relevo"] or t1["imagem"].tobytes() != t2["imagem"].tobytes():
        erros.append("ida e volta do projeto: textura")
    if not isinstance(Projeto.de_argumentos(**a1), Projeto):
        erros.append("Projeto.de_argumentos")

    with tempfile.TemporaryDirectory() as tmp_a:
        arq = Path(tmp_a) / "teste.json"
        arq.write_text(json.dumps({**dados_do_projeto("velho"), "gerados": {"cubo": ["a/b.json"]}, "versao": 2}), encoding="utf-8")
        p_velho = abrir(arq)
        salvar(p_velho, arq)
        salvo = json.loads(arq.read_text(encoding="utf-8"))
        if salvo["versao"] != VERSAO_ATUAL or salvo.get("gerados") != {"cubo": ["a/b.json"]}:
            erros.append(f"salvar: versão ou manifesto ({salvo.get('versao')} {salvo.get('gerados')})")
        arq.write_text("isso não é json", encoding="utf-8")
        try:
            abrir(arq)
            erros.append("abrir um arquivo quebrado deveria dar erro")
        except ValueError as erro:
            if "Não consegui ler" not in str(erro):
                erros.append(f"mensagem de abrir: {erro}")

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        bases = raiz / "assets/model_templates/models/block/_bases"
        bases.mkdir(parents=True)
        for b in ("block", "slab", "stairs"):
            (bases / f"{b}.json").write_text("{}")

        a = gravar(raiz, dados_do_projeto("oak_planks", molde="planks"))
        b = gravar(raiz, dados_do_projeto("stone", formas=("cubo",), cor=(1, 2, 3, 255)))
        (pasta_projetos(raiz) / "lixo.json").write_text("{\"nada\": 1}")
        (pasta_projetos(raiz) / "quebrado.json").write_text("isso não é json")

        lista = listar_projetos(raiz)
        if [(x["nome"], x["molde"], x["formas"]) for x in lista] != [
            ("oak_planks", "planks", ["cubo", "slab"]), ("stone", "stone", ["cubo"]),
        ]:
            erros.append(f"listar_projetos: {[(x['nome'], x['molde'], x['formas']) for x in lista]}")

        # apaga tudo que foi gerado (menos os projetos) e regera: tem de voltar igual
        antes = {
            p.relative_to(raiz).as_posix(): p.read_bytes()
            for p in (raiz / "assets").rglob("*") if p.is_file() and "_bases" not in p.parts
        }
        for pasta in ("assets/minecraft", "assets/model_templates/models/block/planks", "assets/model_templates/models/block/stone"):
            shutil.rmtree(raiz / pasta)
        andamentos = []
        resultados = regerar_projetos([a, b], raiz, lambda *args: andamentos.append(args))
        if [r.nome for r in resultados] != ["oak_planks", "stone"] or any(r.erro for r in resultados):
            erros.append(f"regerar: {[(r.nome, r.erro) for r in resultados]}")
        depois = {
            p.relative_to(raiz).as_posix(): p.read_bytes()
            for p in (raiz / "assets").rglob("*") if p.is_file() and "_bases" not in p.parts
        }
        if depois != antes:
            faltando, sobrando = sorted(set(antes) - set(depois)), sorted(set(depois) - set(antes))
            diferentes = sorted(k for k in antes if k in depois and antes[k] != depois[k])
            erros.append(f"regerar não reproduziu os arquivos: faltam {faltando[:3]}, sobram {sobrando[:3]}, diferentes {diferentes[:3]}")
        if not andamentos or andamentos[-1][0] != 2 or andamentos[-1][1] != 2:
            erros.append(f"andamento: {andamentos[-1:] }")
        if antigos_do_lote(resultados):
            erros.append(f"nada deveria ser antigo: {antigos_do_lote(resultados)}")
        # o projeto continua legível e com o manifesto
        g = json.loads(a.read_text(encoding="utf-8"))
        if "gerados" not in g or g["nome"] != "oak_planks":
            erros.append("o projeto regerado perdeu dados")

        # um projeto com erro não derruba os outros
        ruim = pasta_projetos(raiz) / "ruim.json"
        ruim.write_text(json.dumps(dados_do_projeto("Nome Inválido!")))
        r = regerar_projeto(ruim, raiz)
        if r.resultado is not None or "inválido" not in r.erro.lower():
            erros.append(f"projeto com nome inválido: {r.erro!r}")
        r = regerar_projeto(pasta_projetos(raiz) / "lixo.json", raiz)
        if r.resultado is not None or not r.erro:
            erros.append("projeto sem dados do gerador deveria dar erro")
        ruim.unlink()

        # arquivos antigos: um arquivo que o próprio lote regravou não é antigo
        class Falso:
            def __init__(self, arquivos, antigos):
                self.arquivos, self.antigos = arquivos, antigos

        class R:
            def __init__(self, resultado):
                self.resultado = resultado

        lote = [R(Falso(["x/novo.json", "x/comum.json"], ["x/velho.json", "x/outro.json"])), R(Falso(["x/outro.json"], ["x/comum.json"])), R(None)]
        if antigos_do_lote(lote) != ["x/velho.json"]:
            erros.append(f"antigos_do_lote: {antigos_do_lote(lote)}")

    if erros:
        print("FALHOU:")
        for e in erros:
            print(" -", e)
        return 1
    print("OK: projetos gravados (ler, listar, regerar em lote, erros e arquivos antigos).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
