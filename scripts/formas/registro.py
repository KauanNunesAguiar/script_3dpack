"""Formas disponíveis. Para criar uma forma nova: um arquivo em formas/ e uma linha aqui."""

from formas.botao import BOTAO
from formas.cerca import CERCA
from formas.cubo import CUBO
from formas.cubo_direcional import CUBO_DIRECIONAL
from formas.cubo_giro import CUBO_GIRO
from formas.escada import ESCADA
from formas.neve import NEVE
from formas.parede import PAREDE
from formas.pilar import PILAR
from formas.placa_pressao import PLACA_PRESSAO
from formas.portao import PORTAO
from formas.slab import SLAB
from formas.tapete import TAPETE

FORMAS = {f.id: f for f in (CUBO, SLAB, ESCADA, PILAR, PLACA_PRESSAO, BOTAO, CUBO_DIRECIONAL, CUBO_GIRO, CERCA, PORTAO, PAREDE, TAPETE, NEVE)}

# todas as partes de todas as formas, por id (o blockstate pode apontar para qualquer uma)
PARTES = {p.id: p for f in FORMAS.values() for p in f.partes}
FORMA_DA_PARTE = {p.id: f for f in FORMAS.values() for p in f.partes}
