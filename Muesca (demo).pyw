"""Igual que Muesca.pyw, pero en modo demo (los indicadores se encienden y apagan)."""
import runpy
import sys
from pathlib import Path

sys.argv.append("--demo")
runpy.run_path(str(Path(__file__).resolve().parent / "Muesca.pyw"), run_name="__main__")
