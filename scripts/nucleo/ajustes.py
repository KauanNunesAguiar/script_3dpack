"""Parâmetros de ajuste do algoritmo que monta o model. Mexa aqui se o resultado
tiver peças demais, frestas ou o pisca (z-fighting) nas bordas."""

EPS_BORDA = 0.02  # afastamento (em px) das bordas do relevo que tocam a borda do bloco
SALTO_MIN_BASE = (
    2.0  # queda mínima de volume entre duas caixas seguidas para separar Base de Base2
)
FRACAO_MIN_BASE = (
    0.01  # só considera cortes entre caixas com pelo menos 1% do volume da maior
)
PASSO_RECESSO = None  # ex.: 0.1 arredonda a profundidade dos recessos para múltiplos de 0,1 (menos peças)
TOLERANCIA_ROTULO_MISTO = 0.02  # fração máxima da área visível de uma face que pode ter rótulo diferente do dominante
