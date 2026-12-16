"""Grava blocos no pack: templates (uma vez por molde), models do jogo, model do item,
blockstates, texturas e o projeto para reimportar. Não usa janela (nada de tkinter),
então dá para testar com uma pasta temporária."""

import json
import posixpath
from dataclasses import dataclass, field

from formas.registro import FORMA_DA_PARTE, PARTES
from nucleo.ajuste import normalizar as normalizar_ajuste, resumo as resumo_do_ajuste
from nucleo.imagens import n_quadros, quadros_do_mcmeta, tamanho_valido
from nucleo.minecraft import TAMANHO
from nucleo.texturas import nomes_das_texturas, nomes_dos_slots, texturas_usadas
from pack import caminhos
from pack.blockstate import Opcao, modelos_referenciados, montar_blockstate
from pack.caminhos import CREDITO, MARCA, NS_JOGO, PREFIXO_TEXTURA, nome_de_recurso
from pack.geracao import gerar_templates
from pack.nomes import NomesDoBloco, prefixo_automatico


@dataclass
class Resultado:
    arquivos: list = field(default_factory=list)  # caminhos gravados, relativos à raiz do pack
    por_categoria: dict = field(default_factory=dict)
    por_forma: dict = field(default_factory=dict)  # id da forma -> JSONs gravados (o manifesto)
    blocos: list = field(default_factory=list)  # "oak_planks (prefixo oak, 2 variações)"
    avisos: list = field(default_factory=list)
    antigos: list = field(default_factory=list)  # gerados antes por este projeto, fora dele agora
    elementos: dict = field(default_factory=dict)  # nome da parte -> quantos elementos o template tem
    ajustes: dict = field(default_factory=dict)  # nome da forma -> resumo do ajuste de relevo aplicado

    def adicionar(self, categoria, caminho, forma=None):
        self.arquivos.append(caminho)
        self.por_categoria.setdefault(categoria, []).append(caminho)
        if forma is not None:
            self.por_forma.setdefault(forma, []).append(caminho)

    def resumo(self):
        linhas = [f"{len(self.arquivos)} arquivos gravados:"]
        for categoria, caminhos_ in self.por_categoria.items():
            if len(caminhos_) == 1:
                linhas.append(f"  {categoria}: {caminhos_[0]}")
            else:
                linhas.append(f"  {len(caminhos_)} {categoria}  ({posixpath.commonpath(caminhos_)}/)")
        if self.elementos:
            contagens = self.elementos
            if len(contagens) <= 4:
                linhas.append("Elementos: " + ", ".join(f"{q} em {n}" for n, q in contagens.items()))
            else:
                maior = max(contagens, key=contagens.get)
                linhas.append(
                    f"Elementos: {sum(contagens.values())} em {len(contagens)} templates "
                    f"(de {min(contagens.values())} a {contagens[maior]}, o maior é {maior})"
                )
        if self.ajustes:
            linhas.append("Ajustes de relevo: " + "; ".join(f"{forma} ({texto})" for forma, texto in self.ajustes.items()))
        if self.blocos:
            linhas.append("Blocos: " + ", ".join(self.blocos))
        return "\n".join(linhas)


def modelo_do_jogo(nomes, parte, slots, nomes_png, molde=None, versao=1):
    """O model que o jogo usa: aponta para o template (<molde>/v<versao>/..., do molde do
    projeto ou de outro molde) e define as texturas."""
    return {
        "parent": nomes.template(parte, molde, versao),
        "textures": {slots[c]: PREFIXO_TEXTURA + nomes_png[c] for c in slots},
        "credit": CREDITO,
    }


def opcoes_dos_modelos(nomes, pesos=(1,)):
    """Opções de model de cada parte, para os blockstates: uma por variação, com o peso dela.
    Vale para todas as partes registradas: o slab duplo usa o cubo, mesmo que o cubo não
    esteja sendo gerado agora (o arquivo é conferido no fim)."""
    return {
        pid: [
            Opcao(nomes.modelo_do_jogo(FORMA_DA_PARTE[pid], parte, k), peso)
            for k, peso in enumerate(pesos, start=1)
        ]
        for pid, parte in PARTES.items()
    }


def _grade_valida(grade):
    return (
        isinstance(grade, (list, tuple))
        and len(grade) == TAMANHO
        and all(isinstance(linha, (list, tuple)) and len(linha) == TAMANHO for linha in grade)
    )


def _validar(blocos, formas, usados, slots):
    principal = blocos[0][0].nome
    for bi, (nomes, variacoes) in enumerate(blocos):
        for texto in (nomes.nome, nomes.prefixo, nomes.molde):
            if texto != nome_de_recurso(texto):
                raise ValueError(f"Nome inválido para o Minecraft: '{texto}'.")
        for k, v in enumerate(variacoes, start=1):
            quem = f"o bloco '{nomes.nome}'" if k == 1 else f"a variação {k} do bloco '{nomes.nome}'"
            if v.get("relevo") and bi > 0:
                raise ValueError(
                    f"{quem.capitalize()} tem relevo próprio, mas o relevo de uma variação pertence ao "
                    f"molde e todos os blocos dele o usam. Defina-o na variação {k} do bloco "
                    f"principal ('{principal}')."
                )
            if not isinstance(v["peso"], int) or v["peso"] < 1:
                raise ValueError(f"O peso d{quem} precisa ser um número inteiro de 1 em diante.")
            if v["molde"] and v["molde"] != nome_de_recurso(v["molde"]):
                raise ValueError(f"Molde inválido em {quem}: '{v['molde']}'.")
            for c in usados:
                if c not in v["texturas"]:
                    raise ValueError(f"{quem.capitalize()} não tem imagem para a textura '{slots[c]}'.")
                imagem = v["texturas"][c]["imagem"]
                if not tamanho_valido(imagem):
                    raise ValueError(
                        f"A textura '{v['texturas'][c]['nome']}' d{quem} tem {imagem.width}x{imagem.height}: "
                        f"precisa ser {TAMANHO}x{TAMANHO} ou uma pilha de quadros ({TAMANHO} de largura, "
                        f"altura múltipla de {TAMANHO})."
                    )
            if v.get("relevo"):
                if v["molde"]:
                    raise ValueError(
                        f"{quem.capitalize()} tem relevo próprio e também um molde de outro projeto "
                        f"('{v['molde']}'). Escolha um dos dois."
                    )
                for c in usados:
                    if c not in v["relevo"]:
                        raise ValueError(f"{quem.capitalize()} não tem relevo para a textura '{slots[c]}'.")
                    if not _grade_valida(v["relevo"][c]):
                        raise ValueError(
                            f"O relevo d{quem} precisa ser uma grade {TAMANHO}x{TAMANHO}."
                        )
    for nomes, _ in blocos:  # formas diferentes não podem gravar o mesmo bloco (cubo e pilar: oak_log)
        por_id = {}
        for forma in formas:
            por_id.setdefault(nomes.id_do_bloco(forma), []).append(forma.nome)
        for id_do_bloco, quais in por_id.items():
            if len(quais) > 1:
                raise ValueError(
                    f"As formas {' e '.join(quais)} gerariam o mesmo bloco ({id_do_bloco}). "
                    "Marque só uma delas: cada uma substitui o cubo comum."
                )
    for forma in formas:
        ids = [n.id_do_bloco(forma) for n, _ in blocos]
        repetidos = sorted({i for i in ids if ids.count(i) > 1})
        if repetidos:
            raise ValueError(
                "Mais de um bloco geraria o mesmo id: " + ", ".join(repetidos)
                + ". Ajuste o prefixo de algum deles."
            )


def _validar_ajustes(ajustes, formas, texturas):
    """Os ajustes das formas que estão sendo geradas, normalizados (o das outras formas é ignorado).
    Levanta ValueError se algum estiver errado."""
    saida = {}
    for forma in formas:
        try:
            ajuste = normalizar_ajuste((ajustes or {}).get(forma.id))
        except ValueError as erro:
            raise ValueError(f"Ajuste de relevo da forma {forma.nome}: {erro}") from erro
        desconhecidas = [c for c in ajuste.get("relevo", {}) if c not in texturas]
        if desconhecidas:
            raise ValueError(f"Ajuste de relevo da forma {forma.nome}: relevo próprio de uma textura que o bloco não usa.")
        if ajuste:
            saida[forma.id] = ajuste
    return saida


def _relativo(caminho, raiz):
    return caminho.relative_to(raiz).as_posix()


def _gravar_json(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arq:
        json.dump(dados, arq, indent=2, ensure_ascii=False)
        arq.write("\n")


def _gerado_por_nos(caminho):
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(dados, dict) and dados.get(MARCA[0]) == MARCA[1]


def _variaveis_do_template(caminho):
    """Variáveis de textura (#all, #tex1...) que um template usa; None se não der para ler."""
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return {
        cara["texture"].lstrip("#")
        for el in dados.get("elements", [])
        for cara in el.get("faces", {}).values()
        if isinstance(cara.get("texture"), str) and cara["texture"].startswith("#")
    }


# ----- manifesto: o que este projeto gravou, por forma, na última geração -----


def _ler_manifesto(caminho):
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    gerados = dados.get("gerados") if isinstance(dados, dict) else None
    if not isinstance(gerados, dict):
        return {}
    return {f: [p for p in lista if isinstance(p, str)] for f, lista in gerados.items() if isinstance(lista, list)}


def _antigos(anterior, atual, formas, raiz):
    """Arquivos que as formas gravadas agora tinham na geração anterior e não têm mais
    (uma variação removida, um prefixo trocado...). Formas que não foram geradas agora não
    entram: gerar só a escada nunca mexe no cubo. Texturas nunca entram (podem ser de outro bloco)."""
    agora = {p for lista in atual.values() for p in lista}
    antigos = []
    for forma in formas:
        for rel in anterior.get(forma.id, []):
            if rel in agora or rel in antigos:
                continue
            if not rel.startswith("assets/") or ".." in rel.split("/"):
                continue
            arquivo = raiz / rel
            if not arquivo.is_file():
                continue
            if "/blockstates/" in rel and not _gerado_por_nos(arquivo):
                continue  # alguém assumiu o blockstate à mão: não é mais nosso
            antigos.append(rel)
    return sorted(antigos)


def apagar_antigos(raiz, relativos):
    """Apaga os arquivos de Resultado.antigos e as pastas que ficarem vazias.
    Só mexe dentro de assets/. Devolve quantos arquivos apagou."""
    base = (raiz / "assets").resolve()
    apagados = 0
    for rel in relativos:
        arquivo = (raiz / rel).resolve()
        if base not in arquivo.parents or not arquivo.is_file():
            continue
        arquivo.unlink()
        apagados += 1
        pasta = arquivo.parent
        while pasta.name not in ("block", "blockstates", "models") and not any(pasta.iterdir()):
            pasta.rmdir()
            pasta = pasta.parent
    return apagados


def escrever_bloco(
    nome, formas, faces, texturas, projeto, raiz=caminhos.RAIZ, progresso=None,
    prefixo="", molde="", extras=(), peso=1, variacoes=(), ajustes=None,
):
    """Grava o bloco principal e os extras que usam o mesmo molde, com as variações de cada um.

    nome, prefixo e molde já devem ser nomes válidos (caminhos.nome_de_recurso). Prefixo vazio =
    palpite automático (oak_planks -> oak); molde vazio = o nome do bloco principal.
    texturas = {chave: {"nome", "imagem", "relevo"}} do bloco principal; é a variação 1 dele,
    com o peso `peso`. Os templates ficam em <molde>/v1 (a base). Uma variação 2, 3... do
    principal com "relevo" próprio ({chave: grade}) ganha o model <molde>/v2, v3...; todos os
    blocos do molde (extras inclusive) usam esse model na variação de mesmo número, e as
    demais variações usam o v1 (ver pack/blocos.py).
    variacoes = as variações 2, 3... do principal.
    extras = blocos que reaproveitam o molde (ver pack/blocos.py para o formato).
    ajustes = {id da forma: ajuste} com o que muda o relevo de uma forma só (nucleo/ajuste.py): escala,
    tetos, faces sem relevo e relevo próprio. O relevo próprio vale no model v1; as variações com
    model próprio (v2, v3...) mantêm o relevo delas, e escala, tetos e faces valem em todos.
    projeto = dados do gerador (relevo e PNG em base64); ganha a lista "gerados" (o manifesto).
    progresso(feitas, total, nome_da_parte) é chamado enquanto os templates são gerados."""
    resultado = Resultado()
    usados = texturas_usadas(faces)
    slots = nomes_dos_slots(usados)
    molde = molde or nome

    def variacao_base(tex, p):
        return {"peso": p, "molde": "", "texturas": tex}

    blocos = [
        (
            NomesDoBloco(nome, prefixo or prefixo_automatico(nome), molde),
            [variacao_base(texturas, peso), *variacoes],
        )
    ]
    for extra in extras:
        nomes_extra = NomesDoBloco(
            extra["nome"], extra.get("prefixo") or prefixo_automatico(extra["nome"]), molde
        )
        blocos.append(
            (
                nomes_extra,
                [variacao_base(extra["texturas"], extra.get("peso", 1)), *extra.get("variacoes", [])],
            )
        )
    _validar(blocos, formas, usados, slots)
    ajustes = _validar_ajustes(ajustes, formas, texturas)
    principal = blocos[0][0]
    for forma in formas:
        if forma.id in ajustes:
            resultado.ajustes[forma.nome] = resumo_do_ajuste(ajustes[forma.id])

    for forma in formas:
        parent = caminhos.caminho_do_modelo(forma.parent, raiz)
        if not parent.exists():
            resultado.avisos.append("Parent não encontrado: " + _relativo(parent, raiz))

    # templates: o relevo é do molde, então são gerados uma vez só
    partes = [(forma, parte) for forma in formas for parte in forma.partes]
    templates = gerar_templates(faces, texturas, partes, CREDITO, progresso, ajustes)
    for forma, parte in partes:
        resultado.elementos[parte.nome] = len(templates[parte.id]["elements"])
        destino = caminhos.caminho_do_modelo(principal.template(parte), raiz)
        _gravar_json(destino, templates[parte.id])
        resultado.adicionar("templates", _relativo(destino, raiz), forma.id)

    # variações com relevo próprio (só as do principal): um model por número de variação, em
    # <molde>/v2, v3..., que todos os blocos do molde usam nessa variação
    versoes_proprias = set()
    for k, v in enumerate(blocos[0][1], start=1):
        if not v.get("relevo"):
            continue
        versoes_proprias.add(k)
        relevos = {c: {"relevo": v["relevo"][c]} for c in usados}
        modelos = gerar_templates(faces, relevos, partes, CREDITO, progresso, ajustes, relevo_da_forma=False)
        for forma, parte in partes:
            resultado.elementos[f"{parte.nome} v{k}"] = len(modelos[parte.id]["elements"])
            destino = caminhos.caminho_do_modelo(principal.template(parte, versao=k), raiz)
            _gravar_json(destino, modelos[parte.id])
            resultado.adicionar("templates", _relativo(destino, raiz), forma.id)

    referenciados, texturas_vistas = [], {}
    pasta_png = caminhos.pasta_texturas(raiz)
    pasta_png.mkdir(parents=True, exist_ok=True)
    for nomes, variantes in blocos:
        extras_do_bloco = f", {len(variantes)} variações" if len(variantes) > 1 else ""
        resultado.blocos.append(f"{nomes.nome} (prefixo {nomes.prefixo}{extras_do_bloco})")

        for k, v in enumerate(variantes, start=1):
            if v["molde"]:  # molde de outro projeto: sempre a v1 dele
                molde_v, versao_v = v["molde"], 1
            else:  # o model v<k> do molde, se o principal deu relevo próprio à variação k; senão a base
                molde_v, versao_v = nomes.molde, (k if k in versoes_proprias else 1)
            nomes_png = nomes_das_texturas(usados, v["texturas"])

            if v["molde"] and v["molde"] != nomes.molde:  # molde de outro projeto: confere se serve
                faltando, variaveis_erradas = [], False
                for forma, parte in partes:
                    arquivo = caminhos.caminho_do_modelo(nomes.template(parte, molde_v), raiz)
                    if not arquivo.exists():
                        faltando.append(_relativo(arquivo, raiz))
                    else:
                        variaveis = _variaveis_do_template(arquivo)
                        variaveis_erradas |= variaveis is not None and variaveis != set(slots.values())
                if faltando:
                    resultado.avisos.append(
                        f"Variação {k} de {nomes.nome}: {len(faltando)} template(s) do molde "
                        f"'{molde_v}' não encontrado(s), por exemplo {faltando[0]}"
                    )
                if variaveis_erradas:
                    resultado.avisos.append(
                        f"Variação {k} de {nomes.nome}: o molde '{molde_v}' usa outras variáveis de "
                        f"textura ({', '.join(sorted(slots.values()))} esperadas)"
                    )

            for forma, parte in partes:
                destino = caminhos.caminho_do_modelo(nomes.modelo_do_jogo(forma, parte, k), raiz)
                _gravar_json(destino, modelo_do_jogo(nomes, parte, slots, nomes_png, molde_v, versao_v))
                resultado.adicionar("models do jogo", _relativo(destino, raiz), forma.id)

            if k == 1:
                for forma in formas:  # model do item (inventário, mão, item no chão)
                    localizacao = f"{NS_JOGO}:block/{nomes.id_do_bloco(forma)}"
                    if not forma.item or localizacao in {
                        nomes.modelo_do_jogo(forma, p) for p in forma.partes
                    }:
                        continue  # sem item, ou o model de uma das partes já é o do item
                    destino = caminhos.caminho_do_modelo(localizacao, raiz)
                    _gravar_json(destino, modelo_do_jogo(nomes, PARTES[forma.item], slots, nomes_png, molde_v, versao_v))
                    resultado.adicionar("models do jogo", _relativo(destino, raiz), forma.id)

            for c in usados:
                arquivo, imagem = nomes_png[c], v["texturas"][c]["imagem"]
                mcmeta = v["texturas"][c].get("mcmeta")
                assinatura = (imagem.size, imagem.tobytes(), json.dumps(mcmeta, sort_keys=True))
                visto = texturas_vistas.get(arquivo)
                if visto is not None and visto[1] == assinatura:
                    continue  # a mesma imagem já foi gravada (variações que repetem a textura)
                if visto is not None:
                    resultado.avisos.append(
                        f"Duas imagens diferentes usam o nome de textura '{arquivo}' "
                        f"({visto[0]} e {nomes.nome}); vale a última gravada."
                    )
                texturas_vistas[arquivo] = (nomes.nome, assinatura)
                destino = pasta_png / f"{arquivo}.png"
                imagem.save(destino)
                resultado.adicionar("texturas", _relativo(destino, raiz))
                animacao = destino.with_name(destino.name + ".mcmeta")
                if mcmeta is not None:  # textura animada: o .mcmeta vai ao lado do PNG
                    _gravar_json(animacao, mcmeta)
                    resultado.adicionar("texturas", _relativo(animacao, raiz))
                    fora = sorted(q for q in quadros_do_mcmeta(mcmeta) if q >= n_quadros(imagem))
                    if fora:
                        resultado.avisos.append(
                            f"{arquivo}.png.mcmeta usa o quadro {fora[0]}, mas a textura tem só {n_quadros(imagem)} quadro(s)"
                        )
                elif n_quadros(imagem) > 1:
                    resultado.avisos.append(
                        f"{arquivo}.png tem {n_quadros(imagem)} quadros e nenhum .mcmeta: o jogo vai animar com as "
                        "configurações padrão. Coloque o .mcmeta ao lado do PNG de origem para ele ir junto."
                    )
                elif animacao.exists():  # a textura deixou de ser animada: o .mcmeta velho atrapalharia
                    resultado.avisos.append(f"{_relativo(animacao, raiz)} sobrou de uma versão animada; apague-o se não for mais usado")

        opcoes = opcoes_dos_modelos(nomes, [v["peso"] for v in variantes])
        for forma in formas:
            destino = caminhos.caminho_do_blockstate(nomes.id_do_bloco(forma), raiz)
            if destino.exists() and not _gerado_por_nos(destino):
                resultado.avisos.append(
                    f"Blockstate não sobrescrito (não foi gerado por este script): "
                    f"{_relativo(destino, raiz)}. Apague o arquivo para o script assumir."
                )
                continue
            blockstate = montar_blockstate(forma, opcoes)
            _gravar_json(destino, blockstate)
            resultado.adicionar("blockstates", _relativo(destino, raiz), forma.id)
            referenciados += [m for m in modelos_referenciados(blockstate) if m not in referenciados]

    for localizacao in referenciados:  # o blockstate só funciona se todos os models existirem
        arquivo = caminhos.caminho_do_modelo(localizacao, raiz)
        if not arquivo.exists():
            resultado.avisos.append(f"Blockstate usa um model que não existe: {_relativo(arquivo, raiz)}")

    destino = caminhos.arquivo_do_projeto(nome, raiz)
    anterior = _ler_manifesto(destino)
    atual = {f.id: list(resultado.por_forma.get(f.id, [])) for f in formas}
    resultado.antigos = _antigos(anterior, atual, formas, raiz)
    _gravar_json(destino, {**projeto, "gerados": {**anterior, **atual}})
    resultado.adicionar("projeto", _relativo(destino, raiz))
    return resultado
