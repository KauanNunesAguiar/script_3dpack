"""Ponto de entrada: abre a janela do gerador. Rode este arquivo para usar o programa."""

if __name__ == "__main__":
    # os imports ficam aqui dentro para que os processos paralelos (pack/geracao.py),
    # que reimportam este arquivo, não carreguem a interface à toa
    import tkinter as tk

    from ui.editor import Editor

    raiz = tk.Tk()
    Editor(raiz)
    raiz.mainloop()
