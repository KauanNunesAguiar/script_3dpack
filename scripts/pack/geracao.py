"""Gera os templates de várias partes, em paralelo quando compensa.

Cada parte é independente das outras (escada: 24 partes, ~1 s cada), então elas rodam em
processos separados, um por núcleo do processador. Se não for possível criar processos,
cai para o modo serial, que dá exatamente o mesmo resultado.
"""

import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

from nucleo.ajuste import aplicar, faces_sem_relevo
from nucleo.modelo import gerar_modelo

MIN_PARA_PARALELO = 4  # com menos partes, criar processos custa mais do que ajuda


def _gerar(tarefa):
    faces, relevos, parte, parent, credito, sem_relevo = tarefa
    return parte.id, gerar_modelo(faces, relevos, parte, parent, credito, sem_relevo)


def _em_paralelo(tarefas, partes, progresso):
    resultados = {}
    trabalhadores = min(os.cpu_count() or 1, len(tarefas))
    # "spawn" em qualquer sistema: fork com o Tk carregado pode travar no macOS e no Linux
    with ProcessPoolExecutor(
        max_workers=trabalhadores, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        futuros = {pool.submit(_gerar, t): p for t, (_, p) in zip(tarefas, partes)}
        for futuro in as_completed(futuros):
            pid, modelo = futuro.result()
            resultados[pid] = modelo
            if progresso:
                progresso(len(resultados), len(tarefas), futuros[futuro].nome)
    return resultados


def gerar_templates(faces, texturas, partes, credito=None, progresso=None, ajustes=None, relevo_da_forma=True):
    """partes = [(forma, parte)]. Devolve {id da parte: template}, na ordem de partes.
    progresso(feitas, total, nome) é chamado a cada parte pronta.
    ajustes = {id da forma: ajuste} (nucleo/ajuste.py): cada forma recebe o relevo com o ajuste dela.
    relevo_da_forma=False ignora o relevo próprio das formas (as variações com model próprio)."""
    relevos = {c: {"relevo": t["relevo"]} for c, t in texturas.items()}  # só isso é usado
    ajustes = ajustes or {}
    por_forma = {}  # o ajuste é feito uma vez por forma, não por parte
    for forma, _ in partes:
        if forma.id not in por_forma:
            ajuste = ajustes.get(forma.id)
            por_forma[forma.id] = (
                aplicar(relevos, ajuste, relevo_da_forma) if ajuste else relevos,
                faces_sem_relevo(ajuste),
            )
    tarefas = [
        (faces, por_forma[forma.id][0], parte, forma.parent, credito, por_forma[forma.id][1])
        for forma, parte in partes
    ]

    resultados = None
    if len(tarefas) >= MIN_PARA_PARALELO and (os.cpu_count() or 1) > 1:
        try:
            resultados = _em_paralelo(tarefas, partes, progresso)
        except (OSError, ImportError, BrokenProcessPool):
            resultados = None  # sem processos neste ambiente: faz em série
    if resultados is None:
        resultados = {}
        for tarefa, (_, parte) in zip(tarefas, partes):
            pid, modelo = _gerar(tarefa)
            resultados[pid] = modelo
            if progresso:
                progresso(len(resultados), len(tarefas), parte.nome)
    return {parte.id: resultados[parte.id] for _, parte in partes}
