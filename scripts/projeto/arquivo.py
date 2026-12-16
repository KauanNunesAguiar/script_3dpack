"""O projeto em disco (scripts/models/<bloco>.json): abrir, salvar, migrar versões antigas,
listar e regerar projetos gravados. Não usa janela (tkinter).

Versões do arquivo (o campo "versao"):
  1 (sem o campo)  projeto de uma forma só ("forma"), texturas e relevo; às vezes dentro de "gerador_dados"
  2-4              várias formas ("formas"), peso, variações e blocos extras
  5                variações com relevo próprio ("relevo")
  6                texturas com "mcmeta" (animação) e texturas em pilha de quadros
  7                "ajustes": ajustes de relevo por forma (escala, tetos, faces sem relevo, relevo próprio)
Cada passo é só um campo a mais, então migrar() completa o que falta; abrir() sempre devolve um Projeto
completo, e salvar() grava a versão atual. Um arquivo de versão MAIS NOVA que a deste programa não é aberto
(para não perder campos que ele não conhece).
"""

import json
from dataclasses import dataclass
from pathlib import Path

from formas.registro import FORMAS
from nucleo.ajuste import normalizar as normalizar_ajuste
from nucleo.minecraft import FACES
from pack.caminhos import pasta_projetos
from pack.escritor import escrever_bloco
from projeto.dados import Bloco, Molde, Projeto, Textura, Variacao

VERSAO_ATUAL = 7

SEM_DADOS = (
    "Este JSON não tem os dados do gerador. Importe um arquivo da pasta scripts/models "
    "(ou um JSON antigo gerado por este script). Models editados no Blockbench não "
    "servem para importar."
)


def dados_do_gerador(dados):
    """Os dados do gerador dentro de um JSON de projeto (o próprio JSON, ou o campo
    "gerador_dados" dos JSONs antigos). None se não houver."""
    if not isinstance(dados, dict):
        return None
    return dados if "texturas" in dados else dados.get("gerador_dados") or None


def migrar(dados):
    """Os dados do gerador de qualquer versão, completos e na versão atual (uma cópia rasa).
    Levanta ValueError se não for um projeto ou se for de uma versão mais nova."""
    g = dados_do_gerador(dados)
    if not g:
        raise ValueError(SEM_DADOS)
    g = dict(g)
    try:
        versao = int(g.get("versao", 1))
    except (TypeError, ValueError):
        versao = 1
    if versao > VERSAO_ATUAL:
        raise ValueError(
            f"Este projeto é da versão {versao}, mais nova que a deste programa ({VERSAO_ATUAL}). "
            "Atualize o programa para abri-lo."
        )
    if "formas" not in g:  # versão 1: uma forma só; as mais antigas eram cubos
        g["formas"] = [g["forma"]] if "forma" in g else ["cubo"]
    g.pop("forma", None)
    for campo, padrao in (("nome", "bloco"), ("prefixo", ""), ("molde", ""), ("peso", 1), ("extras", []), ("variacoes", []), ("ajustes", {})):
        g.setdefault(campo, padrao)
    g["versao"] = VERSAO_ATUAL
    return g


def _normalizar(id_forma, ajuste):
    try:
        return normalizar_ajuste(ajuste)
    except ValueError as erro:
        nome = FORMAS[id_forma].nome if id_forma in FORMAS else id_forma
        raise ValueError(f"Ajuste de relevo da forma {nome}: {erro}") from erro


def _ajustes_de_json(ajustes, mapa):
    """{id da forma: ajuste} do JSON (o relevo próprio vem por índice de textura). Formas que este
    programa não conhece e ajustes sem efeito são descartados."""
    saida = {}
    for id_forma, ajuste in (ajustes or {}).items():
        if id_forma not in FORMAS:
            continue
        ajuste = dict(ajuste)
        if ajuste.get("relevo"):
            ajuste["relevo"] = {mapa[k]: g for k, g in ajuste["relevo"].items() if k in mapa}
        ajuste = _normalizar(id_forma, ajuste)
        if ajuste:
            saida[id_forma] = ajuste
    return saida


def _ajustes_para_json(ajustes, indices):
    saida = {}
    for id_forma, ajuste in ajustes.items():
        ajuste = _normalizar(id_forma, ajuste)
        if not ajuste:
            continue
        if ajuste.get("relevo"):
            ajuste["relevo"] = {indices[k]: g for k, g in ajuste["relevo"].items() if k in indices}
        saida[id_forma] = ajuste
    return saida


def de_json(dados):
    """O Projeto de um JSON (qualquer versão). As texturas ganham chaves novas ("__importada_0"...).
    Levanta ValueError com uma explicação se o JSON não servir."""
    g = migrar(dados)
    try:
        mapa = {antiga: f"__importada_{i}" for i, antiga in enumerate(g["texturas"])}
        texturas = {mapa[antiga]: Textura.de_json(t) for antiga, t in g["texturas"].items()}
        for t in texturas.values():
            if t.relevo is None:
                raise KeyError("relevo")
        formas = [f for f in g["formas"] if f in FORMAS] or ["cubo"]
        return Projeto(
            g["nome"], g["prefixo"], int(g["peso"]),
            Molde(g["molde"], formas, {f: mapa[g["faces"][f]] for f in FACES}, texturas, _ajustes_de_json(g["ajustes"], mapa)),
            [Variacao.de_json(v, mapa) for v in g["variacoes"]],
            [Bloco.de_json(e, mapa) for e in g["extras"]],
        )
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as erro:
        raise ValueError(f"Os dados do gerador estão incompletos:\n{erro}") from erro


def para_json(projeto):
    """O JSON do projeto (versão atual), sem a lista "gerados": quem grava os arquivos do pack
    (pack/escritor.py) acrescenta o manifesto. As texturas são identificadas pelo índice."""
    indices = {chave: str(i) for i, chave in enumerate(projeto.molde.texturas)}
    return {
        "versao": VERSAO_ATUAL,
        "nome": projeto.nome,
        "prefixo": projeto.prefixo,
        "molde": projeto.molde.nome,
        "formas": list(projeto.molde.formas),
        "peso": projeto.peso,
        "variacoes": [v.para_json(indices) for v in projeto.variacoes],
        "extras": [e.para_json(indices) for e in projeto.extras],
        "faces": {f: indices[projeto.molde.faces[f]] for f in FACES},
        "texturas": {indices[k]: t.para_json() for k, t in projeto.molde.texturas.items()},
        "ajustes": _ajustes_para_json(projeto.molde.ajustes, indices),
    }


def abrir(caminho):
    """Lê um projeto gravado. Levanta ValueError (com a explicação) se não der."""
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError) as erro:
        raise ValueError(f"Não consegui ler o arquivo:\n{erro}") from erro
    return de_json(dados)


def salvar(projeto, caminho):
    """Grava o projeto na versão atual. O manifesto "gerados" que o arquivo já tinha (os arquivos
    que o escritor gravou no pack) é mantido."""
    caminho = Path(caminho)
    dados = para_json(projeto)
    try:
        anterior = json.loads(caminho.read_text(encoding="utf-8"))
        if isinstance(anterior, dict) and isinstance(anterior.get("gerados"), dict):
            dados["gerados"] = anterior["gerados"]
    except (OSError, ValueError):
        pass
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arq:
        json.dump(dados, arq, indent=2, ensure_ascii=False)
        arq.write("\n")


# ----- vários projetos -----


def listar_projetos(raiz):
    """[{"nome", "molde", "formas", "caminho"}] dos projetos de scripts/models, por nome.
    "molde" é o que vale de fato (vazio = o nome do bloco). Arquivos que não são projetos
    do gerador ficam de fora."""
    projetos = []
    pasta = pasta_projetos(raiz)
    for caminho in sorted(pasta.glob("*.json")) if pasta.is_dir() else []:
        try:
            g = dados_do_gerador(json.loads(caminho.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
        if not g or not isinstance(g.get("texturas"), dict):
            continue
        nome = g.get("nome") or caminho.stem
        formas = g.get("formas") or ([g["forma"]] if "forma" in g else ["cubo"])
        projetos.append(
            {
                "nome": nome,
                "molde": g.get("molde") or nome,
                "formas": [f for f in formas if f in FORMAS] or ["cubo"],
                "caminho": caminho,
            }
        )
    return projetos


@dataclass
class ResultadoDoProjeto:
    nome: str
    resultado: object = None  # pack.escritor.Resultado, ou None se deu erro
    erro: str = ""


def regerar_projeto(caminho, raiz, progresso=None):
    """Gera de novo os arquivos de um projeto gravado (e o regrava na versão atual).
    Devolve um ResultadoDoProjeto."""
    caminho = Path(caminho)
    nome = caminho.stem
    try:
        p = abrir(caminho)
        nome = p.nome
        a = p.argumentos()
        resultado = escrever_bloco(
            a["nome"],
            [FORMAS[f] for f in a["formas"]],
            a["faces"],
            a["texturas"],
            para_json(p),
            raiz=raiz,
            progresso=progresso,
            prefixo=a["prefixo"],
            molde=a["molde"],
            extras=a["extras"],
            peso=a["peso"],
            variacoes=a["variacoes"],
            ajustes=a["ajustes"],
        )
    except (OSError, ValueError) as erro:
        return ResultadoDoProjeto(nome, erro=str(erro))
    return ResultadoDoProjeto(nome, resultado)


def regerar_projetos(caminhos, raiz, progresso=None):
    """Regera vários projetos, um depois do outro. progresso(i, total, nome, feitas, partes, parte)
    é chamado a cada parte pronta. Devolve a lista de ResultadoDoProjeto."""
    resultados = []
    for i, caminho in enumerate(caminhos, start=1):

        def andamento(feitas, partes, parte, i=i, nome=Path(caminho).stem):
            if progresso:
                progresso(i, len(caminhos), nome, feitas, partes, parte)

        resultados.append(regerar_projeto(caminho, raiz, andamento))
    return resultados


def antigos_do_lote(resultados):
    """Arquivos que algum projeto do lote gerava antes e nenhum gerou agora. Um arquivo que outro
    projeto do mesmo lote acabou de gravar (templates de um molde compartilhado) não é antigo."""
    gravados = {a for r in resultados if r.resultado for a in r.resultado.arquivos}
    antigos = {a for r in resultados if r.resultado for a in r.resultado.antigos}
    return sorted(antigos - gravados)
