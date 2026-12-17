"""
Propiedades del shell de Windows por ctypes (IPropertyStore):
- AppUserModelID de una ventana o de un acceso directo: es lo que usa Windows
  para saber que una ventana "es" una app anclada.
- Destino y argumentos de un acceso directo (también los que no tienen ruta
  local, como el del Explorador).
"""
import ctypes
import uuid
from ctypes import wintypes

VT_LPWSTR = 31


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


def _guid(texto: str) -> _GUID:
    u = uuid.UUID(texto)
    return _GUID(u.fields[0], u.fields[1], u.fields[2], (ctypes.c_ubyte * 8)(*u.bytes[8:]))


class _PKEY(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("valor", ctypes.c_void_p), ("extra", ctypes.c_void_p)]


IID_IPropertyStore = _guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99")
PKEY_AUMID = _PKEY(_guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), 5)
PKEY_DESTINO = _PKEY(_guid("B9B4B3FC-2B51-4A42-B5D8-324146AFCF25"), 2)     # System.Link.TargetParsingPath
PKEY_ARGUMENTOS = _PKEY(_guid("436F2667-14E2-4FEB-B30A-146C53B5B674"), 100)  # System.Link.Arguments


def _metodo(obj, indice, *tipos):
    vt = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(vt[indice])


def _leer(almacen, clave: _PKEY) -> str:
    pv = _PROPVARIANT()
    if _metodo(almacen, 5, ctypes.POINTER(_PKEY), ctypes.POINTER(_PROPVARIANT))(
            almacen, ctypes.byref(clave), ctypes.byref(pv)) != 0:
        return ""
    try:
        return ctypes.wstring_at(pv.valor) if pv.vt == VT_LPWSTR and pv.valor else ""
    finally:
        ctypes.windll.ole32.PropVariantClear(ctypes.byref(pv))


def _con_almacen(obtener, claves: list[_PKEY]) -> list[str]:
    almacen = ctypes.c_void_p()
    try:
        if obtener(ctypes.byref(almacen)) != 0 or not almacen.value:
            return [""] * len(claves)
        return [_leer(almacen, c) for c in claves]
    except OSError:
        return [""] * len(claves)
    finally:
        if almacen.value:
            _metodo(almacen, 2)(almacen)


def aumid_ventana(hwnd: int) -> str:
    """AppUserModelID explícito de una ventana ("" si no tiene)."""
    f = ctypes.windll.shell32.SHGetPropertyStoreForWindow
    f.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p]
    return _con_almacen(lambda p: f(hwnd, ctypes.byref(IID_IPropertyStore), p), [PKEY_AUMID])[0]


def datos_lnk(ruta: str) -> tuple[str, str, str]:
    """(AppUserModelID, destino, argumentos) de un acceso directo."""
    ctypes.windll.ole32.CoInitializeEx(None, 0x2)
    f = ctypes.windll.shell32.SHGetPropertyStoreFromParsingName
    f.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    aumid, destino, args = _con_almacen(lambda p: f(ruta, None, 0, ctypes.byref(IID_IPropertyStore), p),
                                        [PKEY_AUMID, PKEY_DESTINO, PKEY_ARGUMENTOS])
    return aumid, destino, args
