"""
UI Automation por ctypes (sin comtypes/pywin32) para pulsar botones de la barra
de Windows aunque esté oculta: p. ej. la flecha de "Mostrar iconos ocultos",
que abre el menú de Windows con los iconos de la bandeja de otras apps.
"""
import ctypes
import logging
from ctypes import wintypes

log = logging.getLogger(__name__)

UIA_INVOKE = 10000           # UIA_InvokePatternId
TREE_DESCENDIENTES = 4       # TreeScope_Descendants


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


def _guid(texto: str) -> _GUID:
    import uuid
    u = uuid.UUID(texto)
    return _GUID(u.fields[0], u.fields[1], u.fields[2], (ctypes.c_ubyte * 8)(*u.bytes[8:]))


CLSID_CUIAutomation = _guid("ff48dba4-60ef-4201-aa87-54103eef594e")
IID_IUIAutomation = _guid("30cbe57d-d9d0-452a-ab13-7ac5ac4825ee")


def _metodo(obj, indice, *tipos):
    vt = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(vt[indice])


def _soltar(obj) -> None:
    if obj:
        _metodo(obj, 2)(obj)


def _texto(elemento, indice: int) -> str:
    bstr = ctypes.c_void_p()
    if _metodo(elemento, indice, ctypes.POINTER(ctypes.c_void_p))(elemento, ctypes.byref(bstr)) != 0 or not bstr.value:
        return ""
    try:
        return ctypes.wstring_at(bstr.value)
    finally:
        ctypes.windll.oleaut32.SysFreeString(bstr)


class Elemento:
    def __init__(self, ptr):
        self.ptr = ptr
        self.nombre = _texto(ptr, 23)       # CurrentName
        self.id = _texto(ptr, 29)           # CurrentAutomationId
        self.clase = _texto(ptr, 30)        # CurrentClassName

    def invocar(self) -> bool:
        patron = ctypes.c_void_p()
        if _metodo(self.ptr, 16, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(
                self.ptr, UIA_INVOKE, ctypes.byref(patron)) != 0 or not patron.value:
            return False
        try:
            return _metodo(patron, 3)(patron) == 0
        finally:
            _soltar(patron)

    def __repr__(self):
        return f"<{self.clase} id={self.id!r} nombre={self.nombre!r}>"


def elementos(hwnd: int) -> list[Elemento]:
    """Todos los elementos dentro de una ventana (hay que soltar con soltar_todos)."""
    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx(None, 0x2)  # si ya estaba iniciado, da igual
    uia = ctypes.c_void_p()
    ole32.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    if ole32.CoCreateInstance(ctypes.byref(CLSID_CUIAutomation), None, 1, ctypes.byref(IID_IUIAutomation),
                              ctypes.byref(uia)) != 0:
        return []
    raiz = cond = lista = ctypes.c_void_p()
    raiz, cond, lista = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    salida: list[Elemento] = []
    try:
        if _metodo(uia, 6, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(uia, hwnd, ctypes.byref(raiz)) != 0:
            return []
        _metodo(uia, 21, ctypes.POINTER(ctypes.c_void_p))(uia, ctypes.byref(cond))
        if _metodo(raiz, 6, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
                raiz, TREE_DESCENDIENTES, cond, ctypes.byref(lista)) != 0 or not lista.value:
            return []
        n = ctypes.c_int()
        _metodo(lista, 3, ctypes.POINTER(ctypes.c_int))(lista, ctypes.byref(n))
        for i in range(n.value):
            e = ctypes.c_void_p()
            if _metodo(lista, 4, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(lista, i, ctypes.byref(e)) == 0 and e.value:
                salida.append(Elemento(e))
    except Exception:  # noqa: BLE001
        log.exception("UI Automation falló")
    finally:
        for o in (lista, cond, raiz, uia):
            _soltar(o)
    return salida


def soltar_todos(lista: list[Elemento]) -> None:
    for e in lista:
        _soltar(e.ptr)
