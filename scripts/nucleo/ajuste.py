"""Ajustes de relevo de uma forma (ex.: o botão com o relevo mais baixo que o do cubo).

O relevo pintado é do molde e vale para todas as formas. Um ajuste muda só o que uma forma recebe:

  escala            multiplica a altura de todos os pixels (0,5 = metade; 0 = sem relevo)
  fora, dentro      tetos em px para o relevo que sai e para o que entra (None = sem teto)
  faces_sem_relevo  faces do bloco (north, up...) cujo relevo essa forma ignora
  relevo            relevo só dessa forma, {chave da textura: grade}, no lugar do do molde (só no
                    model v1; uma variação com relevo próprio mantém o dela). Escala, tetos e
                    faces valem por cima dele.

Sem tkinter e sem arquivos. Um ajuste é um dicionário simples; as chaves que valem o padrão
podem faltar, então {} (ou None) é "sem ajuste".
"""

from nucleo.grade import tem_relevo
from nucleo.minecraft import FACES, TAMANHO

PASSO = 0.05  # o relevo ajustado é arredondado para múltiplos do passo do pincel
ESCALA_MAX = 2.0


def _grade_ok(grade):
    return (
        isinstance(grade, (list, tuple))
        and len(grade) == TAMANHO
        and all(isinstance(linha, (list, tuple)) and len(linha) == TAMANHO for linha in grade)
    )


def normalizar(ajuste):
    """O ajuste só com o que foge do padrão, com os tipos certos. Levanta ValueError se estiver
    errado. Devolve {} para "sem ajuste"."""
    if not ajuste:
        return {}
    if not isinstance(ajuste, dict):
        raise ValueError("O ajuste da forma precisa ser um dicionário.")
    saida = {}
    try:
        escala = float(ajuste.get("escala", 1.0))
        fora = None if ajuste.get("fora") is None else float(ajuste["fora"])
        dentro = None if ajuste.get("dentro") is None else float(ajuste["dentro"])
    except (TypeError, ValueError) as erro:
        raise ValueError(f"Valor inválido no ajuste da forma: {erro}") from erro
    if not 0 <= escala <= ESCALA_MAX:
        raise ValueError(f"A escala do relevo precisa ficar entre 0 e {ESCALA_MAX:g} (veio {escala:g}).")
    if (fora is not None and fora < 0) or (dentro is not None and dentro < 0):
        raise ValueError("Os tetos do relevo (fora e dentro) são valores positivos em px.")
    if escala != 1.0:
        saida["escala"] = round(escala, 4)
    if fora is not None:
        saida["fora"] = round(fora, 4)
    if dentro is not None:
        saida["dentro"] = round(dentro, 4)
    faces = ajuste.get("faces_sem_relevo") or []
    ruins = [f for f in faces if f not in FACES]
    if ruins:
        raise ValueError(f"Face desconhecida no ajuste da forma: {ruins[0]}")
    if faces:
        saida["faces_sem_relevo"] = [f for f in FACES if f in faces]  # sem repetidos, na ordem das faces
    relevo = ajuste.get("relevo")
    if relevo:
        if not isinstance(relevo, dict) or not all(_grade_ok(g) for g in relevo.values()):
            raise ValueError(f"O relevo próprio da forma precisa ser uma grade {TAMANHO}x{TAMANHO} por textura.")
        saida["relevo"] = {k: [[float(v) for v in linha] for linha in g] for k, g in relevo.items()}
    return saida


def e_padrao(ajuste):
    return not normalizar(ajuste)


def faces_sem_relevo(ajuste):
    return frozenset((ajuste or {}).get("faces_sem_relevo") or ())


def _passo(v):
    return round(round(v / PASSO) * PASSO, 2)


def ajustar_grade(grade, ajuste):
    """A grade com escala e tetos do ajuste (uma cópia). O que sai fica no teto "fora" e o que entra,
    no teto "dentro"; o resultado vai para múltiplo do passo. A escala vem antes dos tetos."""
    escala = float((ajuste or {}).get("escala", 1.0))
    fora, dentro = (ajuste or {}).get("fora"), (ajuste or {}).get("dentro")
    if escala == 1.0 and fora is None and dentro is None:
        return [list(linha) for linha in grade]
    saida = []
    for linha in grade:
        nova = []
        for h in linha:
            v = h * escala
            if fora is not None and v > fora:
                v = fora
            if dentro is not None and v < -dentro:
                v = -dentro
            nova.append(_passo(v) if v else 0.0)
        saida.append(nova)
    return saida


def aplicar(relevos, ajuste, com_relevo_proprio=True):
    """relevos = {chave: {"relevo": grade}} -> o mesmo formato, com o ajuste aplicado (cópia).
    com_relevo_proprio=False ignora o "relevo" da forma (as variações com model próprio, v2, v3...)."""
    ajuste = ajuste or {}
    proprio = (ajuste.get("relevo") or {}) if com_relevo_proprio else {}
    saida = {}
    for chave, textura in relevos.items():
        grade = proprio.get(chave, textura["relevo"])
        saida[chave] = {**textura, "relevo": ajustar_grade(grade, ajuste)}
    return saida


def resumo(ajuste):
    """Texto curto do que o ajuste faz ("escala 50%, teto fora 0.5 px, sem relevo em Cima"), ou ""."""
    a = normalizar(ajuste)
    partes = []
    if "escala" in a:
        partes.append(f"escala {round(a['escala'] * 100)}%")
    if "fora" in a:
        partes.append(f"teto para fora {a['fora']:g} px")
    if "dentro" in a:
        partes.append(f"teto para dentro {a['dentro']:g} px")
    if a.get("faces_sem_relevo"):
        partes.append(f"{len(a['faces_sem_relevo'])} face(s) sem relevo")
    if a.get("relevo"):
        partes.append("relevo próprio" + ("" if any(tem_relevo(g) for g in a["relevo"].values()) else " (vazio)"))
    return ", ".join(partes)


def copiar(ajustes):
    """Cópia funda de {id da forma: ajuste} (as grades do relevo próprio também), para desfazer."""
    saida = {}
    for id_forma, ajuste in ajustes.items():
        nova = dict(ajuste)
        if ajuste.get("relevo"):
            nova["relevo"] = {c: [linha[:] for linha in g] for c, g in ajuste["relevo"].items()}
        if ajuste.get("faces_sem_relevo"):
            nova["faces_sem_relevo"] = list(ajuste["faces_sem_relevo"])
        saida[id_forma] = nova
    return saida
