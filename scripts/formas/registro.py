"""Formas disponíveis. Para criar uma forma nova: um arquivo em formas/ e uma linha aqui."""

from formas.cubo import CUBO
from formas.escada import ESCADA
from formas.pilar import PILAR
from formas.slab import SLAB

FORMAS = {f.id: f for f in (CUBO, SLAB, ESCADA, PILAR)}

# todas as partes de todas as formas, por id (o blockstate pode apontar para qualquer uma)
PARTES = {p.id: p for f in FORMAS.values() for p in f.partes}
FORMA_DA_PARTE = {p.id: f for f in FORMAS.values() for p in f.partes}
