"""Monta o template de uma parte: elementos do motor e grupos do Blockbench."""

from nucleo.minecraft import FACES, ORDEM_BLOCKBENCH
from nucleo.motor import gerar_elementos
from nucleo.parte import CUBO_INTEIRO
from nucleo.texturas import nomes_dos_slots, texturas_usadas


def gerar_modelo(faces, texturas, parte=CUBO_INTEIRO, parent=None, credito=None, sem_relevo=()):
    """Template de uma parte da forma (cubo, slab...), sem texturas definidas.

    As faces apontam para variáveis (#all, #tex1...) que o model do jogo define,
    e a partícula vem do parent (bases/block e bases/slab usam #all)."""
    usados = texturas_usadas(faces)
    slots = nomes_dos_slots(usados)
    tex_de_face = {f: f"#{slots[faces[f]]}" for f in FACES}
    elementos, pastas = gerar_elementos(faces, texturas, tex_de_face, parte, sem_relevo)
    for el in elementos:
        el["faces"] = {d: el["faces"][d] for d in ORDEM_BLOCKBENCH if d in el["faces"]}

    # posição de cada elemento no array "elements", que é como o Blockbench referencia
    posicao = {el["name"]: i for i, el in enumerate(elementos)}

    grupos = []
    for pasta, nomes_dos_elementos in pastas.items():
        filhos = [posicao[n] for n in nomes_dos_elementos]
        if filhos:  # faces sem relevo não viram grupo
            grupos.append(
                {
                    "name": pasta,
                    "origin": [8, 8, 8],
                    "scope": 0,
                    "color": 0,
                    "children": filhos,
                }
            )

    modelo = {}
    if parent:
        modelo["parent"] = parent
    if credito:
        modelo["credit"] = credito
    modelo["elements"] = elementos
    modelo["groups"] = grupos
    return modelo
