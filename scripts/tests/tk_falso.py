"""Um tkinter de mentira, só para testar a interface onde não há tkinter nem tela.

Ele não desenha nada, mas é rígido nos erros que o Tk de verdade acusa e que costumam passar
despercebidos até alguém abrir a janela:
  - opção que o widget não tem (Frame(command=...), Label(comand=...));
  - pack e grid no mesmo pai ("cannot use geometry manager grid inside ... which already has slaves
    managed by pack");
  - método que o widget não tem;
  - widget usado depois de destruído.
Não valida aparência nem eventos reais: para isso existe o test_interface.py, que usa o Tk de verdade.

Uso: from tk_falso import instalar; instalar()   (antes de importar ui.editor)
"""

import sys
import types


class TclError(Exception):
    pass


_COMUNS = {
    "bg", "background", "fg", "foreground", "font", "relief", "bd", "borderwidth", "width", "height",
    "padx", "pady", "cursor", "takefocus", "highlightthickness", "highlightbackground", "highlightcolor", "name",
}
_TEXTO = {
    "text", "textvariable", "image", "compound", "anchor", "justify", "wraplength", "state", "underline",
    "activebackground", "activeforeground", "disabledforeground", "bitmap",
}
_BOTAO = _TEXTO | {"command", "default", "overrelief", "repeatdelay", "repeatinterval"}
OPCOES = {
    "Frame": _COMUNS | {"class_", "container", "colormap", "visual"},
    "Toplevel": _COMUNS | {"class_", "container", "menu", "screen", "use", "colormap", "visual"},
    "LabelFrame": _COMUNS | {"text", "labelanchor", "labelwidget", "class_", "container"},
    "Label": _COMUNS | _TEXTO,
    "Button": _COMUNS | _BOTAO,
    "Checkbutton": _COMUNS | _BOTAO | {"variable", "onvalue", "offvalue", "indicatoron", "selectcolor", "selectimage", "tristatevalue"},
    "Radiobutton": _COMUNS | _BOTAO | {"variable", "value", "indicatoron", "selectcolor", "selectimage", "tristatevalue"},
    "Scale": _COMUNS | {
        "from_", "to", "resolution", "orient", "variable", "label", "command", "length", "showvalue", "tickinterval",
        "sliderlength", "digits", "bigincrement", "troughcolor", "state", "repeatdelay", "repeatinterval",
        "activebackground", "sliderrelief",
    },
    "Entry": _COMUNS | {"textvariable", "show", "state", "justify", "validate", "validatecommand", "exportselection", "insertbackground"},
    "Spinbox": _COMUNS | {"from_", "to", "increment", "values", "textvariable", "command", "wrap", "state", "format", "justify"},
    "Canvas": _COMUNS | {"scrollregion", "confine", "closeenough"},
    "Notebook": {"width", "height", "padding", "style", "cursor", "takefocus", "class_", "name"},
}
OPCOES_PACK = {"side", "fill", "expand", "padx", "pady", "ipadx", "ipady", "anchor", "in_", "before", "after"}
OPCOES_GRID = {"row", "column", "rowspan", "columnspan", "sticky", "padx", "pady", "ipadx", "ipady", "in_"}
MODOS_FILL = {"none", "x", "y", "both"}
LADOS_PACK = {"top", "bottom", "left", "right"}


class Variavel:
    def __init__(self, master=None, value=None, name=None):
        self._valor = self._padrao() if value is None else value
        self._tracos = []

    def get(self):
        return self._valor

    def set(self, valor):
        self._valor = self._converter(valor)
        for _, cb in list(self._tracos):
            cb("fake", "", "write")

    def trace_add(self, modo, cb):
        self._tracos.append((modo, cb))
        return str(len(self._tracos))

    def trace_remove(self, modo, nome):
        pass

    trace = trace_variable = trace_add


class StringVar(Variavel):
    _padrao = staticmethod(lambda: "")
    _converter = staticmethod(str)


class IntVar(Variavel):
    _padrao = staticmethod(lambda: 0)

    @staticmethod
    def _converter(v):
        try:
            return int(float(v))
        except (TypeError, ValueError) as erro:
            raise TclError(f'expected integer but got "{v}"') from erro

    def get(self):
        return self._valor


class DoubleVar(Variavel):
    _padrao = staticmethod(lambda: 0.0)
    _converter = staticmethod(float)


class BooleanVar(Variavel):
    _padrao = staticmethod(lambda: False)
    _converter = staticmethod(bool)


class Widget:
    _classe = "Frame"
    _metodos_extras = ()

    def __init__(self, master=None, cnf=None, **opcoes):
        self.master = master
        self.filhos = []
        self.destruido = False
        self._geom = None  # gerenciador de geometria usado pelos filhos deste widget
        self._gerenciado = None  # como este widget foi posicionado no pai
        self._opcoes = {}
        self._binds = {}
        self._validar_opcoes(opcoes)
        self._opcoes.update(opcoes)
        if master is not None:
            master._checar_vivo()
            master.filhos.append(self)

    # --- validação
    def _validar_opcoes(self, opcoes):
        validas = OPCOES[self._classe]
        for nome in opcoes:
            if nome not in validas:
                raise TclError(f'unknown option "-{nome}" ({self._classe})')

    def _checar_vivo(self):
        if self.destruido:
            raise TclError(f'bad window path name (widget destruído: {self._classe})')

    # --- geometria
    def _gerenciar(self, gerenciador, opcoes, validas):
        self._checar_vivo()
        for nome in opcoes:
            if nome not in validas:
                raise TclError(f'bad option "-{nome}" no {gerenciador}')
        if self.master is None:
            raise TclError("can't pack a toplevel")
        mestre = self.master
        if self._gerenciado not in (None, gerenciador):
            self._esquecer()
        if mestre._geom not in (None, gerenciador):
            raise TclError(
                f"cannot use geometry manager {gerenciador} inside {mestre._classe} which already has slaves managed by {mestre._geom}"
            )
        mestre._geom = gerenciador
        self._gerenciado = gerenciador

    def _esquecer(self):
        self._gerenciado = None
        if self.master is not None and not any(f._gerenciado for f in self.master.filhos if not f.destruido):
            self.master._geom = None

    def pack(self, cnf=None, **opcoes):
        if "side" in opcoes and opcoes["side"] not in LADOS_PACK:
            raise TclError(f'bad side "{opcoes["side"]}"')
        if "fill" in opcoes and opcoes["fill"] not in MODOS_FILL:
            raise TclError(f'bad fill style "{opcoes["fill"]}"')
        self._gerenciar("pack", opcoes, OPCOES_PACK)

    pack_configure = pack

    def pack_forget(self):
        self._checar_vivo()
        if self._gerenciado == "pack":
            self._esquecer()

    def grid(self, cnf=None, **opcoes):
        self._gerenciar("grid", opcoes, OPCOES_GRID)

    grid_configure = grid

    def grid_forget(self):
        self._checar_vivo()
        if self._gerenciado == "grid":
            self._esquecer()

    def place(self, **opcoes):
        self._gerenciar("place", opcoes, {"x", "y", "relx", "rely", "anchor", "width", "height", "relwidth", "relheight", "in_"})

    def columnconfigure(self, indice, **opcoes):
        pass

    rowconfigure = grid_columnconfigure = grid_rowconfigure = columnconfigure

    def pack_propagate(self, valor=None):
        pass

    grid_propagate = pack_propagate

    # --- configuração
    def configure(self, cnf=None, **opcoes):
        self._checar_vivo()
        if cnf is not None and not opcoes:
            return self._opcoes.get(cnf)
        self._validar_opcoes(opcoes)
        self._opcoes.update(opcoes)

    config = configure

    def cget(self, nome):
        return self._opcoes.get(nome)

    __getitem__ = cget

    def __setitem__(self, nome, valor):
        self.configure(**{nome: valor})

    def keys(self):
        return list(OPCOES[self._classe])

    # --- árvore
    def winfo_children(self):
        return [f for f in self.filhos if not f.destruido]

    def winfo_manager(self):
        """"pack", "grid" ou "" (não posicionado), como o Tk de verdade."""
        return self._gerenciado or ""

    def winfo_exists(self):
        return 0 if self.destruido else 1

    def winfo_toplevel(self):
        w = self
        while w.master is not None:
            w = w.master
        return w

    def winfo_width(self):
        return 100

    winfo_height = winfo_reqwidth = winfo_reqheight = winfo_width

    def destroy(self):
        if self.destruido:
            return
        for f in list(self.filhos):
            f.destroy()
        self.destruido = True
        if self.master is not None:
            self._esquecer()

    # --- eventos e utilidades
    def bind(self, sequencia, func=None, add=None):
        self._checar_vivo()
        if not (sequencia.startswith("<") and sequencia.endswith(">")):
            raise TclError(f'bad event pattern "{sequencia}"')
        self._binds.setdefault(sequencia, []).append(func)

    bind_all = bind_class = bind

    def unbind(self, sequencia, funcid=None):
        self._binds.pop(sequencia, None)

    def event_generate(self, sequencia, **kw):
        for func in self._binds.get(sequencia, []):
            func(types.SimpleNamespace(widget=self, **kw))

    def update_idletasks(self):
        pass

    update = update_idletasks

    def after(self, ms, func=None, *args):
        if func:
            func(*args)
        return "after#1"

    def after_cancel(self, id_):
        pass

    def focus_set(self):
        pass

    focus = focus_force = lift = tkraise = grab_set = grab_release = bell = focus_set

    def title(self, texto=None):
        pass

    def geometry(self, texto=None):
        return "1x1+0+0"

    def minsize(self, *a):
        pass

    maxsize = resizable = withdraw = deiconify = iconify = protocol = attributes = transient = minsize

    def wait_window(self, janela=None):
        pass

    def mainloop(self, n=0):
        pass

    def option_add(self, *a):
        pass

    def clipboard_clear(self):
        pass

    def clipboard_append(self, texto):
        pass


class Tk(Widget):
    _classe = "Toplevel"

    def __init__(self, *a, **kw):
        super().__init__(None)


class Toplevel(Widget):
    _classe = "Toplevel"

    def __init__(self, master=None, **kw):
        super().__init__(master or _raiz(), **kw)


def _raiz():
    return Tk()


class Frame(Widget):
    _classe = "Frame"


class LabelFrame(Widget):
    _classe = "LabelFrame"


class Label(Widget):
    _classe = "Label"


class Button(Widget):
    _classe = "Button"

    def invoke(self):
        if self._opcoes.get("command"):
            self._opcoes["command"]()

    flash = lambda self: None


class Checkbutton(Button):
    _classe = "Checkbutton"

    def invoke(self):
        var = self._opcoes.get("variable")
        if var is not None:
            var.set(not var.get())
        super().invoke()

    select = deselect = toggle = lambda self: None


class Radiobutton(Button):
    _classe = "Radiobutton"

    def invoke(self):
        var = self._opcoes.get("variable")
        if var is not None:
            var.set(self._opcoes.get("value"))
        super().invoke()

    select = deselect = lambda self: None


class Scale(Widget):
    _classe = "Scale"

    def get(self):
        var = self._opcoes.get("variable")
        return var.get() if var is not None else self._opcoes.get("from_", 0)

    def set(self, valor):
        var = self._opcoes.get("variable")
        if var is not None:
            var.set(valor)
        if self._opcoes.get("command"):
            self._opcoes["command"](valor)


class Entry(Widget):
    _classe = "Entry"

    def get(self):
        var = self._opcoes.get("textvariable")
        return var.get() if var is not None else ""

    def insert(self, indice, texto):
        pass

    delete = select_range = icursor = insert


class Spinbox(Entry):
    _classe = "Spinbox"


class Canvas(Widget):
    _classe = "Canvas"

    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.itens = {}
        self._n = 0

    def _novo(self, tipo, coords, kw):
        self._n += 1
        tags = kw.get("tags", ())
        self.itens[self._n] = {"tipo": tipo, "coords": coords, "opcoes": dict(kw), "tags": {tags} if isinstance(tags, str) else set(tags)}
        return self._n

    def create_image(self, x, y, **kw):
        return self._novo("image", (x, y), kw)

    def create_line(self, *coords, **kw):
        return self._novo("line", coords, kw)

    def create_rectangle(self, *coords, **kw):
        return self._novo("rectangle", coords, kw)

    def create_text(self, x, y, **kw):
        return self._novo("text", (x, y), kw)

    def _alvos(self, ident):
        if isinstance(ident, int):
            return [ident] if ident in self.itens else []
        return [i for i, item in self.itens.items() if ident == "all" or ident in item["tags"]]

    def delete(self, *idents):
        for ident in idents:
            for i in self._alvos(ident):
                del self.itens[i]

    def itemconfigure(self, ident, **kw):
        for i in self._alvos(ident):
            self.itens[i]["opcoes"].update(kw)

    itemconfig = itemconfigure

    def coords(self, ident, *coords):
        for i in self._alvos(ident):
            self.itens[i]["coords"] = coords

    def tag_raise(self, ident, acima=None):
        pass

    tag_lower = tag_raise

    def find_withtag(self, tag):
        return self._alvos(tag)

    def canvasx(self, x):
        return x

    canvasy = canvasx


class Notebook(Widget):
    _classe = "Notebook"

    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.abas = []

    def add(self, filho, **opcoes):
        if filho.master is not self:
            raise TclError(f"{filho._classe} não é filho deste Notebook")
        if filho in [a for a, _ in self.abas]:
            raise TclError("already managed")
        self.abas.append((filho, opcoes))

    def tabs(self):
        return [a for a, _ in self.abas]

    def select(self, aba=None):
        pass

    def tab(self, aba, option=None, **kw):
        pass

    def index(self, aba):
        return 0


class OptionMenu(Widget):
    _classe = "Button"

    def __init__(self, master, variable, value, *values, command=None):
        super().__init__(master)
        self.variable, self.valores, self.comando = variable, (value, *values), command
        if variable.get() not in self.valores and variable.get() != "":
            pass  # o Tk de verdade aceita: só mostra o valor da variável

    def escolher(self, valor):
        self.variable.set(valor)
        if self.comando:
            self.comando(valor)


# --- caixas de diálogo (os testes trocam estas funções)
class _Dialogo(types.ModuleType):
    def __init__(self, nome, **funcoes):
        super().__init__(nome)
        self.__dict__.update(funcoes)


def _levanta(nome):
    def f(*a, **kw):
        raise AssertionError(f"caixa de diálogo '{nome}' aberta sem resposta preparada: {a} {kw}")

    return f


def instalar():
    """Põe o tkinter falso (e o PIL.ImageTk falso) em sys.modules."""
    tk = types.ModuleType("tkinter")
    tk.TclError = TclError
    for nome, valor in dict(
        Tk=Tk, Toplevel=Toplevel, Frame=Frame, LabelFrame=LabelFrame, Label=Label, Button=Button, Checkbutton=Checkbutton,
        Radiobutton=Radiobutton, Scale=Scale, Entry=Entry, Spinbox=Spinbox, Canvas=Canvas, OptionMenu=OptionMenu,
        StringVar=StringVar, IntVar=IntVar, DoubleVar=DoubleVar, BooleanVar=BooleanVar, Widget=Widget,
        END="end", LEFT="left", RIGHT="right", TOP="top", BOTTOM="bottom", X="x", Y="y", BOTH="both", W="w", E="e", N="n", S="s",
    ).items():
        setattr(tk, nome, valor)
    filedialog = _Dialogo(
        "tkinter.filedialog",
        askopenfilename=_levanta("askopenfilename"), askopenfilenames=_levanta("askopenfilenames"),
        asksaveasfilename=_levanta("asksaveasfilename"), askdirectory=_levanta("askdirectory"),
    )
    messagebox = _Dialogo(
        "tkinter.messagebox",
        showinfo=_levanta("showinfo"), showwarning=_levanta("showwarning"), showerror=_levanta("showerror"),
        askyesno=_levanta("askyesno"), askokcancel=_levanta("askokcancel"),
    )
    simpledialog = _Dialogo("tkinter.simpledialog", askfloat=_levanta("askfloat"), askinteger=_levanta("askinteger"), askstring=_levanta("askstring"))
    ttk = _Dialogo("tkinter.ttk", Notebook=Notebook, Frame=Frame, Label=Label, Button=Button)
    tk.filedialog, tk.messagebox, tk.simpledialog, tk.ttk = filedialog, messagebox, simpledialog, ttk
    sys.modules.update({
        "tkinter": tk, "tkinter.filedialog": filedialog, "tkinter.messagebox": messagebox,
        "tkinter.simpledialog": simpledialog, "tkinter.ttk": ttk,
    })

    class PhotoImage:
        def __init__(self, imagem=None, **kw):
            self.imagem = imagem

        def paste(self, imagem):
            self.imagem = imagem

    imagetk = types.ModuleType("PIL.ImageTk")
    imagetk.PhotoImage = PhotoImage
    sys.modules["PIL.ImageTk"] = imagetk
    import PIL

    PIL.ImageTk = imagetk
    return tk
