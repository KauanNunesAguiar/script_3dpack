"""Motor: transforma os relevos das faces em elementos (caixas) do model.
Base com recessos vazios + relevo positivo de cada face."""

from nucleo.ajustes import FRACAO_MIN_BASE, PASSO_RECESSO, SALTO_MIN_BASE
from nucleo.geometria import girar_uv_180
from nucleo.grade import girar_180, nova_grade, parte_negativa, parte_positiva, recortar_mascara
from nucleo.minecraft import FACES, NOMES_FACE
from nucleo.parte import CUBO_INTEIRO
from nucleo.recesso import caixa_do_recesso, decompor_base, elemento_base
from nucleo.relevo import caixa_do_relevo, elemento_relevo
from nucleo.retangulos import agrupar_retangulos
from nucleo.volume import patches_do_volume


def volume_da_caixa(de, para):
    return (para[0] - de[0]) * (para[1] - de[1]) * (para[2] - de[2])


def quantas_na_base(base):
    """Quantas das maiores caixas vão para "Base". Procura a maior queda de volume entre
    caixas seguidas (ignorando as minúsculas) e corta ali. Sem queda clara, só a maior.
    """
    vols = [
        volume_da_caixa(d, p) for d, p, _ in base
    ]  # base já ordenada, da maior para a menor
    corte, melhor = 1, 0.0
    for i in range(len(vols) - 1):
        if vols[i] < FRACAO_MIN_BASE * vols[0]:
            break
        salto = vols[i] / vols[i + 1] if vols[i + 1] > 0 else float("inf")
        if salto > melhor:
            melhor, corte = salto, i + 1
    return corte if melhor >= SALTO_MIN_BASE else 1


def gerar_elementos(faces, texturas, tex_de_face, parte=CUBO_INTEIRO, sem_relevo=()):
    """Devolve (elementos, pastas) de uma parte. Base em caixas (com recessos vazios)
    e relevo positivo. Cada face da textura vale para as superfícies (patches) que o
    volume da parte expõe naquela direção: só os pixels da máscara do patch contam, e o
    relevo sai do plano do patch. As faces em sem_relevo são tratadas como lisas (ajuste da forma)."""
    patches = patches_do_volume(parte.volume)
    giradas = set(parte.faces_giradas)

    def relevo_da_face(f):
        """Relevo na posição em que ele aparece no model: numa face com a textura girada
        180°, o pixel (x, z) da textura aparece em (15 - x, 15 - z)."""
        if f in sem_relevo:
            return nova_grade()
        grade = texturas[faces[f]]["relevo"]
        return girar_180(grade) if f in giradas else grade

    recessos = []
    for f in FACES:
        grade = relevo_da_face(f)
        for patch in patches[f]:
            recorte = recortar_mascara(grade, patch.mascara)
            for u0, v0, u1, v1, d in agrupar_retangulos(
                parte_negativa(recorte, PASSO_RECESSO)
            ):
                de, para = caixa_do_recesso(f, u0, v0, u1, v1, d, patch.plano)
                recessos.append((de, para, f))

    base = decompor_base(recessos, parte.volume)
    n_principal = quantas_na_base(base)
    elementos, pastas = [], {"Base": [], "Base2": []}
    for i, (de, para, lados) in enumerate(base, start=1):
        if i <= n_principal:
            grupo, nome = "Base", f"base_{i:03d}"
        else:
            grupo, nome = "Base2", f"base2_{i - n_principal:03d}"
        elementos.append(elemento_base(nome, de, para, lados, tex_de_face, giradas))
        pastas[grupo].append(nome)

    for f in FACES:
        pasta = pastas.setdefault(NOMES_FACE[f], [])
        numero = 0
        for patch in patches[f]:
            grade = parte_positiva(recortar_mascara(relevo_da_face(f), patch.mascara))
            for u0, v0, u1, v1, h in agrupar_retangulos(grade):
                numero += 1
                nome = f"{NOMES_FACE[f].lower()}_{numero:03d}"
                de, para = caixa_do_relevo(f, u0, v0, u1, v1, h, patch.plano)
                elemento = elemento_relevo(
                    f, de, para, tex_de_face[f], (u0, v0, u1, v1), nome, grade, patch.plano
                )
                if f in giradas:
                    for cara in elemento["faces"].values():
                        cara["uv"] = girar_uv_180(cara["uv"])
                elementos.append(elemento)
                pasta.append(nome)
    return elementos, pastas
