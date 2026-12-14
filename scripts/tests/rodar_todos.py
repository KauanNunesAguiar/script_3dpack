"""Roda todos os testes da pasta, um por vez, e mostra um resumo.
Rode: python tests/rodar_todos.py   (em Linux sem tela: xvfb-run python tests/rodar_todos.py)"""

import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def main():
    testes = sorted(p for p in AQUI.glob("test_*.py"))
    falhas = []
    for teste in testes:
        inicio = time.time()
        r = subprocess.run([sys.executable, str(teste)], capture_output=True, text=True)
        saida = (r.stdout + r.stderr).strip().splitlines()
        situacao = "OK    " if r.returncode == 0 and saida and not saida[-1].startswith("FALHOU") else "FALHOU"
        if saida and saida[0].startswith("PULADO"):
            situacao = "PULADO"
        print(f"{situacao}  {teste.name:<28} {time.time() - inicio:5.1f}s  {saida[-1] if saida else ''}"[:150])
        if situacao == "FALHOU":
            falhas.append(teste.name)
            print("\n".join("    " + linha for linha in saida[:30]))
    print()
    if falhas:
        print(f"{len(falhas)} de {len(testes)} testes falharam: {', '.join(falhas)}")
        return 1
    print(f"Todos os {len(testes)} testes passaram.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
