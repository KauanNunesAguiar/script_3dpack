"""Janelas auxiliares do programa."""

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

from nucleo.minecraft import FACES, NOMES_FACE
from pack.blocos import carregar_extras, carregar_variacoes, dar_relevo_proprio, tirar_relevo_proprio
from pack.caminhos import nome_de_recurso
from pack.nomes import prefixo_automatico


def escolher_faces(pai, titulo, marcadas):
    """Janela com uma caixa por face. Devolve a lista de faces escolhidas, ou None se cancelar."""
    janela = tk.Toplevel(pai)
    janela.title(titulo)
    janela.transient(pai)
    variaveis = {}
    corpo = tk.Frame(janela)
    corpo.pack(padx=12, pady=8)
    for f in FACES:
        var = tk.BooleanVar(value=f in marcadas)
        variaveis[f] = var
        tk.Checkbutton(corpo, text=NOMES_FACE[f], variable=var).pack(anchor="w")

    resultado = {"valor": None}

    def confirmar():
        resultado["valor"] = [f for f in FACES if variaveis[f].get()]
        janela.destroy()

    def marcar_todas():
        for var in variaveis.values():
            var.set(True)

    botoes = tk.Frame(janela)
    botoes.pack(fill="x", padx=12, pady=(0, 10))
    tk.Button(botoes, text="Todas", command=marcar_todas).pack(side="left")
    tk.Button(botoes, text="Cancelar", command=janela.destroy).pack(side="right")
    tk.Button(botoes, text="OK", command=confirmar).pack(side="right", padx=4)
    pai.wait_window(janela)
    return resultado["valor"]


def janela_blocos(pai, nome_principal, peso, variacoes, extras, chave, relevo_base):
    """Janela dos blocos que usam o mesmo molde e das variações de cada um. Cada variação é
    outra textura que o jogo sorteia, na proporção dos pesos. Ela pode usar o relevo do molde
    (o padrão), os templates de outro molde já gerado, ou ter um relevo (model) só dela.
    chave = textura do molde que cada PNG substitui. relevo_base = grade de relevo dessa textura
    (ponto de partida de um relevo próprio). Devolve (peso do principal, variações do
    principal, extras), ou None se cancelar."""
    janela = tk.Toplevel(pai)
    janela.title("Blocos e variações")
    janela.transient(pai)
    # trabalha em cópias: cancelar não pode alterar os originais
    blocos = [{"nome": nome_principal, "prefixo": "", "peso": peso, "texturas": None,
               "variacoes": [dict(v) for v in variacoes]}]
    for e in extras:
        blocos.append(dict(e, peso=e.get("peso", 1), variacoes=[dict(v) for v in e.get("variacoes", [])]))
    linhas = []  # (índice do bloco, índice da variação ou None = a base) de cada linha da lista

    tk.Label(
        janela,
        text="O principal é o que você pinta. Cada variação é uma textura a mais para o mesmo bloco;\n"
        "o jogo escolhe entre a base e as variações de acordo com o peso.\n"
        "Com \"Relevo próprio\", a variação ganha um model só dela (você pinta o relevo na janela principal).",
        anchor="w",
        justify="left",
    ).pack(fill="x", padx=12, pady=(10, 2))
    lista = tk.Listbox(janela, width=72, height=14)
    lista.pack(padx=12, pady=4)

    def redesenhar(selecionar=None):
        lista.delete(0, "end")
        linhas.clear()
        for bi, b in enumerate(blocos):
            if bi == 0:
                rotulo = f"{b['nome']}  [principal]"
            else:
                rotulo = f"{b['nome']}   (prefixo: {b['prefixo'] or 'auto: ' + prefixo_automatico(b['nome'])})"
            lista.insert("end", f"{rotulo}   peso {b['peso']}")
            linhas.append((bi, None))
            for vi, v in enumerate(b["variacoes"]):
                imagem = next(iter(v["texturas"].values()))["nome"] if v["texturas"] else "?"
                molde = f"   molde: {v['molde']}" if v["molde"] else ""
                proprio = "   [relevo próprio]" if v.get("relevo") else ""
                lista.insert("end", f"      v{vi + 2}: {imagem}   peso {v['peso']}{molde}{proprio}")
                linhas.append((bi, vi))
        if selecionar is not None and selecionar < len(linhas):
            lista.selection_set(selecionar)

    def selecionado():
        escolha = lista.curselection()
        return (escolha[0], *linhas[escolha[0]]) if escolha else None

    def avisar(texto):
        messagebox.showinfo("Blocos e variações", texto, parent=janela)

    def adicionar_blocos():
        arquivos = filedialog.askopenfilenames(
            parent=janela, filetypes=[("PNG", "*.png"), ("Todos os arquivos", "*.*")]
        )
        novos, problemas = carregar_extras(arquivos, chave, [b["nome"] for b in blocos])
        blocos.extend(novos)
        if problemas:
            messagebox.showwarning("Alguns arquivos não entraram", "\n".join(problemas), parent=janela)
        redesenhar()

    def adicionar_variacoes():
        escolha = selecionado()
        if escolha is None:
            avisar("Selecione o bloco que vai ganhar as variações.")
            return
        linha, bi, _ = escolha
        arquivos = filedialog.askopenfilenames(
            parent=janela, filetypes=[("PNG", "*.png"), ("Todos os arquivos", "*.*")]
        )
        novas, problemas = carregar_variacoes(arquivos, chave)
        blocos[bi]["variacoes"].extend(novas)
        if problemas:
            messagebox.showwarning("Alguns arquivos não entraram", "\n".join(problemas), parent=janela)
        redesenhar(linha)

    def mudar_peso():
        escolha = selecionado()
        if escolha is None:
            return
        linha, bi, vi = escolha
        alvo = blocos[bi] if vi is None else blocos[bi]["variacoes"][vi]
        novo = simpledialog.askinteger(
            "Peso",
            "Peso (a chance de ser escolhida é o peso dividido pela soma dos pesos):",
            initialvalue=alvo["peso"],
            minvalue=1,
            maxvalue=1000,
            parent=janela,
        )
        if novo is not None:
            alvo["peso"] = novo
            redesenhar(linha)

    def mudar_molde():
        escolha = selecionado()
        if escolha is None or escolha[2] is None:
            avisar("O molde se escolhe numa variação (a base usa o molde deste projeto).")
            return
        linha, bi, vi = escolha
        if blocos[bi]["variacoes"][vi].get("relevo"):
            avisar("Esta variação tem relevo próprio, que não combina com o molde de outro projeto. "
                   "Use \"Relevo próprio\" de novo para desfazer o relevo dela.")
            return
        texto = simpledialog.askstring(
            "Molde da variação",
            "Molde de outro projeto, já gerado (vazio = o molde deste projeto):",
            initialvalue=blocos[bi]["variacoes"][vi]["molde"],
            parent=janela,
        )
        if texto is not None:
            blocos[bi]["variacoes"][vi]["molde"] = nome_de_recurso(texto, padrao="") if texto.strip() else ""
            redesenhar(linha)

    def alternar_relevo_proprio():
        escolha = selecionado()
        if escolha is None or escolha[2] is None:
            avisar("Selecione uma variação (v2, v3...). O relevo da base é o do molde, que se pinta "
                   "na janela principal.")
            return
        linha, bi, vi = escolha
        v = blocos[bi]["variacoes"][vi]
        if v.get("relevo"):
            if messagebox.askyesno(
                "Relevo próprio",
                "Voltar esta variação para o relevo do molde? O relevo que você pintou nela será perdido.",
                parent=janela,
            ):
                tirar_relevo_proprio(v)
                redesenhar(linha)
            return
        if not dar_relevo_proprio(v, chave, relevo_base):
            avisar("Esta variação usa o molde de outro projeto. Deixe o molde vazio antes de dar a ela "
                   "um relevo próprio.")
            return
        redesenhar(linha)
        avisar("Pronto: a variação começa com uma cópia do relevo da base.\n"
               "Clique em OK e, na janela principal, escolha ela em \"Editando\" para pintar o relevo dela.")

    def mudar_prefixo():
        escolha = selecionado()
        if escolha is None:
            return
        linha, bi, _ = escolha
        if bi == 0:
            avisar("O prefixo do bloco principal fica no campo Prefixo da janela principal.")
            return
        texto = simpledialog.askstring(
            "Prefixo",
            f"Prefixo de {blocos[bi]['nome']} (vazio = automático):",
            initialvalue=blocos[bi]["prefixo"],
            parent=janela,
        )
        if texto is not None:
            blocos[bi]["prefixo"] = nome_de_recurso(texto, padrao="") if texto.strip() else ""
            redesenhar(linha)

    def remover():
        escolha = selecionado()
        if escolha is None:
            return
        _, bi, vi = escolha
        if vi is not None:
            del blocos[bi]["variacoes"][vi]
        elif bi > 0:
            del blocos[bi]
        else:
            avisar("O bloco principal não pode ser removido (as variações dele, sim).")
            return
        redesenhar()

    resultado = {"valor": None}

    def confirmar():
        extras_novos = [
            {k: b[k] for k in ("nome", "prefixo", "peso", "texturas", "variacoes")} for b in blocos[1:]
        ]
        resultado["valor"] = (blocos[0]["peso"], blocos[0]["variacoes"], extras_novos)
        janela.destroy()

    linha1 = tk.Frame(janela)
    linha1.pack(fill="x", padx=12)
    tk.Button(linha1, text="Adicionar blocos...", command=adicionar_blocos).pack(side="left")
    tk.Button(linha1, text="Adicionar variações...", command=adicionar_variacoes).pack(side="left", padx=4)
    tk.Button(linha1, text="Remover", command=remover).pack(side="left")
    linha2 = tk.Frame(janela)
    linha2.pack(fill="x", padx=12, pady=(4, 0))
    tk.Button(linha2, text="Peso...", command=mudar_peso).pack(side="left")
    tk.Button(linha2, text="Molde...", command=mudar_molde).pack(side="left", padx=4)
    tk.Button(linha2, text="Relevo próprio", command=alternar_relevo_proprio).pack(side="left")
    tk.Button(linha2, text="Prefixo...", command=mudar_prefixo).pack(side="left", padx=4)
    botoes = tk.Frame(janela)
    botoes.pack(fill="x", padx=12, pady=(8, 10))
    tk.Button(botoes, text="Cancelar", command=janela.destroy).pack(side="right")
    tk.Button(botoes, text="OK", command=confirmar).pack(side="right", padx=4)
    redesenhar()
    pai.wait_window(janela)
    return resultado["valor"]
