"""Fatos do Minecraft: faces, direções e como cada face projeta a posição 3D na textura.
Nada aqui é ajuste do programa: se o jogo não mudar, estes valores não mudam."""

TAMANHO = 16  # resolução da textura (16x16)

FACES = ["north", "south", "west", "east", "up", "down"]
# nomes em português: aparecem nos grupos do Blockbench e nos botões da interface
NOMES_FACE = {
    "north": "Norte",
    "south": "Sul",
    "west": "Oeste",
    "east": "Leste",
    "up": "Cima",
    "down": "Baixo",
}
LADOS = ("north", "south", "west", "east")  # faces onde a altura (y) vira linhas da textura
OPOSTA = {
    "north": "south",
    "south": "north",
    "west": "east",
    "east": "west",
    "up": "down",
    "down": "up",
}

# ordem das faces dentro de cada elemento, no estilo do Blockbench
ORDEM_BLOCKBENCH = ["down", "up", "north", "south", "west", "east"]

# vetor para fora da peça em cada face (usado para achar o vizinho de uma célula)
NORMAL = {
    "north": (0, 0, -1),
    "south": (0, 0, 1),
    "west": (-1, 0, 0),
    "east": (1, 0, 0),
    "up": (0, 1, 0),
    "down": (0, -1, 0),
}

# posição da superfície de cada face quando ela está na borda do bloco
PLANO_DA_FACE = {"north": 0, "south": 16, "west": 0, "east": 16, "up": 16, "down": 0}

# eixo (0 = x, 1 = y, 2 = z) de cada lado da caixa
EIXO_DO_LADO = {"west": 0, "east": 0, "down": 1, "up": 1, "north": 2, "south": 2}

# como cada face projeta a posição 3D na textura (u, v)
PROJECAO = {
    "north": lambda x, y, z: (16 - x, 16 - y),
    "south": lambda x, y, z: (x, 16 - y),
    "west": lambda x, y, z: (z, 16 - y),
    "east": lambda x, y, z: (16 - z, 16 - y),
    "up": lambda x, y, z: (x, z),
    "down": lambda x, y, z: (x, 16 - z),
}
