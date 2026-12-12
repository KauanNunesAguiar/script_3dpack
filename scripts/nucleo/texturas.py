"""Quais texturas o model usa e como cada uma se chama no pack."""

import re

from nucleo.minecraft import FACES


def texturas_usadas(faces):
    return list(dict.fromkeys(faces[f] for f in FACES))


def nomes_das_texturas(usados, texturas):
    """Nome curto, único, em minúsculas e sem espaços para cada textura usada."""
    nomes, ocupados = {}, set()
    for chave in usados:
        base = re.sub(r"[^a-z0-9_]", "_", texturas[chave]["nome"].lower()) or "textura"
        nome, i = base, 2
        while nome in ocupados:
            nome, i = f"{base}_{i}", i + 1
        ocupados.add(nome)
        nomes[chave] = nome
    return nomes


def nomes_dos_slots(usados):
    """Variável de textura de cada textura usada, na ordem de uso: all, tex1, tex2...
    A primeira é "all" porque é o que os parents (bases/block e bases/slab) usam na partícula."""
    return {chave: ("all" if i == 0 else f"tex{i}") for i, chave in enumerate(usados)}
