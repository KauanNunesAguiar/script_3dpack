"""Relevo positivo (para fora): placas finas que saem de cada face da peça."""

from nucleo.ajustes import EPS_RELEVO
from nucleo.geometria import arredonda, pontos_da_face
from nucleo.grade import altura_em
from nucleo.minecraft import EIXO_DO_LADO, FACES, OPOSTA, PLANO_DA_FACE, PROJECAO


def caixa_do_relevo(face, u0, v0, u1, v1, h, plano=None):
    """Caixa que sai da superfície: começa nela (no plano) e vai até h px para fora.
    Sem plano, a superfície é a borda do bloco."""
    p = PLANO_DA_FACE[face] if plano is None else plano
    if face == "north":
        return [16 - u1, 16 - v1, p - h], [16 - u0, 16 - v0, p]
    if face == "south":
        return [u0, 16 - v1, p], [u1, 16 - v0, p + h]
    if face == "west":
        return [p - h, 16 - v1, u0], [p, 16 - v0, u1]
    if face == "east":
        return [p, 16 - v1, 16 - u1], [p + h, 16 - v0, 16 - u0]
    if face == "up":
        return [u0, p, v0], [u1, p + h, v1]
    return [u0, p - h, 16 - v1], [u1, p, 16 - v0]  # down


def uv_do_lado(face, lado, de, para, regiao):
    """UV de uma face da caixa. A face de fora usa o retângulo pintado;
    as laterais usam só a borda desse retângulo (1 px de largura)."""
    u0, v0, u1, v1 = regiao
    pontos = [PROJECAO[face](*p) for p in pontos_da_face(lado, de, para)]
    us = [p[0] for p in pontos]
    vs = [p[1] for p in pontos]
    ulo, uhi, vlo, vhi = min(us), max(us), min(vs), max(vs)
    if uhi == ulo:  # lateral perpendicular ao eixo u
        ulo, uhi = (u0, u0 + 1) if ulo == u0 else (u1 - 1, u1)
    if vhi == vlo:  # lateral perpendicular ao eixo v
        vlo, vhi = (v0, v0 + 1) if vlo == v0 else (v1 - 1, v1)
    return [ulo, vlo, uhi, vhi]


def vizinhos_do_lado(face, lado, de, para, regiao):
    """Pixels da textura que ficam do outro lado de uma parede lateral da caixa."""
    u0, v0, u1, v1 = regiao
    pontos = [PROJECAO[face](*p) for p in pontos_da_face(lado, de, para)]
    us = [p[0] for p in pontos]
    vs = [p[1] for p in pontos]
    if max(us) - min(us) < 1e-9:  # parede em u constante
        c = us[0]
        coluna = c - 1 if abs(c - u0) < 1e-9 else c
        return [(coluna, v) for v in range(v0, v1)]
    linha = vs[0] - 1 if abs(vs[0] - v0) < 1e-9 else vs[0]  # parede em v constante
    return [(u, linha) for u in range(u0, u1)]


def _afasta_bordas(de, para, face):
    """Encolhe a caixa do relevo (EPS_RELEVO do eixo da face) nos eixos paralelos à face. Assim
    a peça não fica no mesmo plano das faces do bloco vizinho (a borda, o topo de um slab, o degrau
    de uma escada) nem das de um relevo de outra face que cai na mesma coluna de pixels, que é o
    que causa o pisca.
    """
    normal = EIXO_DO_LADO[face]
    eps = EPS_RELEVO[normal]
    novo_de, novo_para = list(de), list(para)
    for eixo in range(3):
        if eixo == normal:  # o eixo que sai do bloco fica como está
            continue
        novo_de[eixo] = de[eixo] + eps
        novo_para[eixo] = para[eixo] - eps
    return novo_de, novo_para


def elemento_relevo(face, de, para, tex, regiao, nome, grade, plano=None):
    """Caixa de relevo. Inclui a face encostada no cubo (senão aparece fresta por baixo).
    Não gera paredes laterais que encostam em outro pedaço do mesmo relevo.
    As UVs são calculadas com as coordenadas originais; só as coordenadas emitidas são recuadas.
    """
    h = grade[regiao[1]][regiao[0]]
    saida = {}
    for lado in FACES:
        if lado not in (face, OPOSTA[face]):
            vizinhos = vizinhos_do_lado(face, lado, de, para, regiao)
            if all(altura_em(grade, x, z) == h for x, z in vizinhos):
                continue  # parede interna: fica escondida entre dois pedaços do relevo
        cara = {"uv": uv_do_lado(face, lado, de, para, regiao), "texture": tex}
        if lado == face:  # face de fora: some quando o vizinho é cheio
            # superfície no meio do bloco (degrau da escada, slab) não tem vizinho para esconder
            p = PLANO_DA_FACE[face] if plano is None else plano
            if p in (0, 16):
                cara["cullface"] = face
        saida[lado] = cara
    de_emitido, para_emitido = _afasta_bordas(de, para, face)
    return {
        "name": nome,
        "from": arredonda(de_emitido),
        "to": arredonda(para_emitido),
        "faces": saida,
    }
