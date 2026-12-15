"""
Acceso mínimo a la API WinRT de Windows con ctypes, sin paquetes externos.

Por qué: los paquetes `winrt`/`winsdk` traen un .pyd sin firmar que el
"Control inteligente de aplicaciones" de Windows 11 puede bloquear. Con
ctypes solo se cargan DLL del propio Windows (combase, shcore), firmadas
por Microsoft, y el _ctypes de Python, firmado por la PSF.

Las interfaces COM se llaman por su posición en la tabla de métodos
(vtable). Los identificadores (IID) y el orden de los métodos se han
copiado de las definiciones oficiales generadas a partir de los metadatos
de Windows (crate `windows` de Microsoft, versión 0.58).
"""
import ctypes
import time
import uuid
from ctypes import wintypes

combase = ctypes.WinDLL("combase")
shcore = ctypes.WinDLL("shcore")

HRESULT = ctypes.c_long
combase.RoInitialize.argtypes = [ctypes.c_int]
combase.RoInitialize.restype = HRESULT
combase.WindowsCreateString.argtypes = [wintypes.LPCWSTR, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
combase.WindowsCreateString.restype = HRESULT
combase.WindowsDeleteString.argtypes = [ctypes.c_void_p]
combase.WindowsGetStringRawBuffer.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
combase.WindowsGetStringRawBuffer.restype = ctypes.c_void_p
combase.RoGetActivationFactory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
combase.RoGetActivationFactory.restype = HRESULT
shcore.CreateStreamOverRandomAccessStream.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
shcore.CreateStreamOverRandomAccessStream.restype = HRESULT

# Índices en la vtable: IUnknown ocupa 0-2 e IInspectable 3-5
QUERY_INTERFACE, RELEASE = 0, 2
PRIMERO = 6


class GUID(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_byte * 16)]

    @classmethod
    def de(cls, texto: str) -> "GUID":
        g = cls()
        ctypes.memmove(g.bytes, uuid.UUID(texto).bytes_le, 16)
        return g


IID_IASYNCINFO = GUID.de("00000036-0000-0000-c000-000000000046")
IID_ISTREAM = GUID.de("0000000c-0000-0000-c000-000000000046")


class ErrorWinRT(OSError):
    pass


def _comprobar(hr: int, que: str) -> None:
    if hr < 0:
        raise ErrorWinRT(f"{que} falló (HRESULT {hr & 0xFFFFFFFF:#010x})")


def inicializar_hilo() -> None:
    """Llamar una vez en cada hilo que use WinRT (modo multihilo)."""
    hr = combase.RoInitialize(1)
    # S_FALSE (1) o RPC_E_CHANGED_MODE ya inicializado: aceptable
    if hr < 0 and (hr & 0xFFFFFFFF) != 0x80010106:
        _comprobar(hr, "RoInitialize")


class Objeto:
    """Puntero a una interfaz COM/WinRT; se libera solo al destruirse."""

    def __init__(self, puntero: int | None):
        if not puntero:
            raise ErrorWinRT("puntero nulo")
        self.p = ctypes.c_void_p(puntero)

    def __del__(self):
        if self.p:
            try:
                self._fn(RELEASE, ctypes.c_ulong)(self.p)
            except Exception:  # noqa: BLE001 - al cerrar Python puede no haber ctypes
                pass
            self.p = None

    def _fn(self, indice: int, restype, *argtypes):
        vtable = ctypes.cast(self.p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        prototipo = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
        return prototipo(vtable[indice])

    def llamar(self, indice: int, *args, argtypes=()) -> None:
        _comprobar(self._fn(indice, HRESULT, *argtypes)(self.p, *args), f"método {indice}")

    # Lectores de propiedades habituales
    def objeto(self, indice: int) -> "Objeto | None":
        salida = ctypes.c_void_p()
        self.llamar(indice, ctypes.byref(salida), argtypes=(ctypes.POINTER(ctypes.c_void_p),))
        return Objeto(salida.value) if salida.value else None

    def cadena(self, indice: int) -> str:
        h = ctypes.c_void_p()
        self.llamar(indice, ctypes.byref(h), argtypes=(ctypes.POINTER(ctypes.c_void_p),))
        return leer_hstring(h)

    def valor(self, indice: int, tipo):
        salida = tipo()
        self.llamar(indice, ctypes.byref(salida), argtypes=(ctypes.POINTER(tipo),))
        return salida.value

    def consultar(self, iid: GUID) -> "Objeto":
        salida = ctypes.c_void_p()
        self.llamar(QUERY_INTERFACE, ctypes.byref(iid), ctypes.byref(salida),
                    argtypes=(ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)))
        return Objeto(salida.value)


def hstring(texto: str) -> ctypes.c_void_p:
    h = ctypes.c_void_p()
    _comprobar(combase.WindowsCreateString(texto, len(texto), ctypes.byref(h)), "WindowsCreateString")
    return h


def leer_hstring(h: ctypes.c_void_p) -> str:
    if not h.value:
        return ""
    largo = ctypes.c_uint32()
    buf = combase.WindowsGetStringRawBuffer(h, ctypes.byref(largo))
    texto = ctypes.wstring_at(buf, largo.value) if buf else ""
    combase.WindowsDeleteString(h)
    return texto


def fabrica(clase: str, iid: GUID) -> Objeto:
    """Interfaz estática (fábrica de activación) de una clase WinRT."""
    nombre = hstring(clase)
    try:
        salida = ctypes.c_void_p()
        _comprobar(combase.RoGetActivationFactory(nombre, ctypes.byref(iid), ctypes.byref(salida)),
                   f"RoGetActivationFactory({clase})")
        return Objeto(salida.value)
    finally:
        combase.WindowsDeleteString(nombre)


def esperar(operacion: Objeto, limite_s: float = 5.0) -> Objeto | None:
    """
    Espera una IAsyncOperation<T> (sondeando su estado) y devuelve el resultado.
    GetResults es el tercer método propio de IAsyncOperation (índice 8).
    """
    info = operacion.consultar(IID_IASYNCINFO)
    fin = time.monotonic() + limite_s
    while True:
        estado = info.valor(PRIMERO + 1, ctypes.c_int)  # Status: 0 en curso, 1 hecho, 2 cancelado, 3 error
        if estado == 1:
            break
        if estado in (2, 3):
            raise ErrorWinRT(f"operación asíncrona terminada con estado {estado}")
        if time.monotonic() > fin:
            info.llamar(PRIMERO + 3)  # Cancel
            raise ErrorWinRT("operación asíncrona sin respuesta")
        time.sleep(0.005)
    return operacion.objeto(PRIMERO + 2)


def esperar_valor(operacion: Objeto, tipo=ctypes.c_int32, limite_s: float = 5.0):
    """Como esperar(), para IAsyncOperation de un valor simple (enum, número)."""
    info = operacion.consultar(IID_IASYNCINFO)
    fin = time.monotonic() + limite_s
    while True:
        estado = info.valor(PRIMERO + 1, ctypes.c_int)
        if estado == 1:
            return operacion.valor(PRIMERO + 2, tipo)
        if estado in (2, 3) or time.monotonic() > fin:
            raise ErrorWinRT(f"operación asíncrona no completada (estado {estado})")
        time.sleep(0.005)


def vector(vista: Objeto | None) -> list[Objeto]:
    """Elementos de un IVectorView<T> de objetos (GetAt = 6, Size = 7)."""
    if vista is None:
        return []
    elementos = []
    for i in range(vista.valor(PRIMERO + 1, ctypes.c_uint32)):
        salida = ctypes.c_void_p()
        vista.llamar(PRIMERO, ctypes.c_uint32(i), ctypes.byref(salida),
                     argtypes=(ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)))
        if salida.value:
            elementos.append(Objeto(salida.value))
    return elementos


def esperar_bool(operacion: Objeto, limite_s: float = 5.0) -> bool:
    """Como esperar(), para IAsyncOperation<bool>."""
    info = operacion.consultar(IID_IASYNCINFO)
    fin = time.monotonic() + limite_s
    while info.valor(PRIMERO + 1, ctypes.c_int) == 0:
        if time.monotonic() > fin:
            return False
        time.sleep(0.005)
    try:
        return bool(operacion.valor(PRIMERO + 2, ctypes.c_bool))
    except ErrorWinRT:
        return False


def leer_flujo(flujo_winrt: Objeto, maximo: int = 8 * 1024 * 1024) -> bytes:
    """Lee entero un IRandomAccessStream convirtiéndolo en un IStream clásico."""
    salida = ctypes.c_void_p()
    _comprobar(shcore.CreateStreamOverRandomAccessStream(flujo_winrt.p, ctypes.byref(IID_ISTREAM),
                                                         ctypes.byref(salida)),
               "CreateStreamOverRandomAccessStream")
    flujo = Objeto(salida.value)
    leer = flujo._fn(3, HRESULT, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong))
    partes, total = [], 0
    buf = ctypes.create_string_buffer(65536)
    leidos = ctypes.c_ulong()
    while total < maximo:
        hr = leer(flujo.p, buf, len(buf), ctypes.byref(leidos))
        if hr < 0 or leidos.value == 0:
            break
        partes.append(buf.raw[: leidos.value])
        total += leidos.value
    return b"".join(partes)
