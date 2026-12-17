"""
Apps ancladas a la barra de Windows: los accesos directos (.lnk) de
%AppData%\\Microsoft\\Internet Explorer\\Quick Launch\\User Pinned\\TaskBar

Para saber a qué programa apunta cada acceso directo se lee la ruta dentro
del propio archivo .lnk (formato documentado [MS-SHLLINK]), sin COM ni
PowerShell (que el Control inteligente de aplicaciones puede restringir).
Los accesos a apps de la Tienda no tienen ruta: se abren igual, pero no se
pueden emparejar con su ventana.
"""
import os
import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Anclado:
    nombre: str       # nombre del acceso directo, sin .lnk
    lnk: str          # ruta del .lnk (para abrirlo y sacar su icono)
    destino: str      # ejecutable al que apunta ("" si no se sabe)
    aumid: str = ""   # AppUserModelID (identificador de app de Windows)
    exe_real: str = ""  # nombre del .exe que abre de verdad si es un lanzador (Update.exe --processStart X.exe)

    def coincide(self, ventana, aumid_ventana: str) -> bool:
        """¿Esta ventana es de esta app anclada? (mismo criterio que Windows, más algunos atajos)"""
        if self.aumid and aumid_ventana and self.aumid.lower() == aumid_ventana.lower():
            return True
        if not ventana.exe:
            return False
        exe = normalizar(ventana.exe)
        if self.destino and normalizar(self.destino) == exe:
            return True
        nombre = os.path.basename(exe)
        if self.exe_real and self.exe_real.lower() == nombre:
            return True
        if self.destino and os.path.basename(normalizar(self.destino)) == nombre:
            return True
        return self.aumid.lower() == "microsoft.windows.explorer" and nombre == "explorer.exe"


def normalizar(ruta: str) -> str:
    return os.path.normcase(os.path.normpath(os.path.expandvars(ruta))) if ruta else ""


def carpeta() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Internet Explorer" / "Quick Launch" / \
        "User Pinned" / "TaskBar"


def destino_lnk(ruta: str) -> str:
    """Ruta local a la que apunta un .lnk (o "")."""
    try:
        datos = Path(ruta).read_bytes()
    except OSError:
        return ""
    if len(datos) < 0x4C or struct.unpack_from("<I", datos, 0)[0] != 0x4C:
        return ""
    banderas = struct.unpack_from("<I", datos, 0x14)[0]
    pos = 0x4C
    if banderas & 0x1:  # HasLinkTargetIDList: se salta
        pos += 2 + struct.unpack_from("<H", datos, pos)[0]
    if not banderas & 0x2:  # sin LinkInfo: no hay ruta local
        return ""
    info = pos
    cabecera = struct.unpack_from("<I", datos, info + 4)[0]
    banderas_info = struct.unpack_from("<I", datos, info + 8)[0]
    if not banderas_info & 0x1:  # VolumeIDAndLocalBasePath
        return ""

    def cadena(desde: int, unicode: bool) -> str:
        if unicode:
            fin = desde
            while fin + 1 < len(datos) and datos[fin:fin + 2] != b"\x00\x00":
                fin += 2
            return datos[desde:fin].decode("utf-16-le", "replace")
        fin = datos.index(b"\x00", desde)
        return datos[desde:fin].decode("mbcs" if os.name == "nt" else "latin-1", "replace")

    if cabecera >= 0x24:  # hay versión Unicode de las rutas
        base = cadena(info + struct.unpack_from("<I", datos, info + 0x1C)[0], True)
        sufijo = cadena(info + struct.unpack_from("<I", datos, info + 0x20)[0], True)
    else:
        base = cadena(info + struct.unpack_from("<I", datos, info + 0x10)[0], False)
        sufijo = cadena(info + struct.unpack_from("<I", datos, info + 0x18)[0], False)
    return os.path.normpath(base + sufijo) if base else ""


def listar() -> list[Anclado]:
    c = carpeta()
    if not c.is_dir():
        return []
    anclados = []
    for lnk in sorted(c.glob("*.lnk"), key=lambda p: p.stat().st_mtime):
        destino, aumid, args = destino_lnk(str(lnk)), "", ""
        if os.name == "nt":
            try:
                from taskbar import propiedades
                aumid, destino_shell, args = propiedades.datos_lnk(str(lnk))
                if not destino and destino_shell and os.path.isabs(destino_shell):
                    destino = destino_shell
            except OSError:
                pass
        exe_real = ""
        partes = args.split()
        if "--processStart" in partes:  # lanzadores tipo Squirrel (Discord, Slack...)
            i = partes.index("--processStart")
            if i + 1 < len(partes):
                exe_real = partes[i + 1].strip('"').lower()
        anclados.append(Anclado(lnk.stem, str(lnk), destino, aumid, exe_real))
    return anclados
