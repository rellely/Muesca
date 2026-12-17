"""Diagnóstico: clic derecho en la barra -> Administrador de tareas."""
import os, subprocess, sys, tempfile
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["DIAG_MODO"] = "menu"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = subprocess.Popen([sys.executable, os.path.join(RAIZ, "diag", "barra_app.py"), "12000",
                      "-platform", "windows:fontengine=freetype"],
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
for linea in p.stdout:
    print(linea[:400].rstrip() if not linea.startswith("PNG") else linea.rstrip(), flush=True)
p.wait()
