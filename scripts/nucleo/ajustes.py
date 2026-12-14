"""Parâmetros de ajuste do algoritmo que monta o model. Mexa aqui se o resultado
tiver peças demais, frestas ou o pisca (z-fighting) nas bordas."""

# Quanto (em px) cada caixa de relevo encolhe nas arestas paralelas à face dela, indexado pelo eixo
# da normal (0 = x: leste e oeste; 1 = y: cima e baixo; 2 = z: norte e sul). O relevo das laterais
# de um bloco entra no espaço do vizinho (e o de cima e o de baixo, no bloco de cima ou de baixo).
# Se uma aresta dele ficasse no mesmo plano de uma face do vizinho (a borda do bloco, o topo de um
# slab ou o degrau de uma escada, ou o relevo de outra face que cai na mesma coluna de pixels),
# as duas faces piscariam (z-fighting). Encolher todas as arestas, com um valor diferente em cada
# eixo, tira esses planos de cima um do outro: faces perpendiculares nunca usam o mesmo valor.
EPS_RELEVO = (0.02, 0.03, 0.04)
SALTO_MIN_BASE = (
    2.0  # queda mínima de volume entre duas caixas seguidas para separar Base de Base2
)
FRACAO_MIN_BASE = (
    0.01  # só considera cortes entre caixas com pelo menos 1% do volume da maior
)
PASSO_RECESSO = None  # ex.: 0.1 arredonda a profundidade dos recessos para múltiplos de 0,1 (menos peças)
TOLERANCIA_ROTULO_MISTO = 0.02  # fração máxima da área visível de uma face que pode ter rótulo diferente do dominante
