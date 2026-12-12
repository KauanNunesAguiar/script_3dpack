"""Imagens PNG em base64 (usadas para guardar as texturas dentro do JSON do projeto)."""

import base64
import io

from PIL import Image


def png_em_base64(imagem):
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def png_de_base64(texto):
    return Image.open(io.BytesIO(base64.b64decode(texto))).convert("RGBA")
