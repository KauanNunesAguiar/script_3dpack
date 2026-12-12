"""Constantes da interface: tamanho da tela, limites do relevo e valores padrão."""

ESCALA = 24  # tamanho de cada pixel na tela (16 * 24 = 384 px)
RELEVO_MAX = 1.5  # relevo máximo em px (1 bloco = 16 px), para fora e para dentro
PASSO_RELEVO = 0.05  # resolução do slider
DESFAZER_MAX = 50  # quantas ações ficam guardadas para desfazer
PADRAO = "__padrao__"  # textura cinza das faces que ainda não têm textura
