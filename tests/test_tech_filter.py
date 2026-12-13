"""Check de TECH_FILTER y del nivel: entra lo tecnico de junior a mid; caen
pasantias, practicas, trainee y senior.

Correr: .venv/bin/python3 tests/test_tech_filter.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.boards._common import TECH_FILTER, filter_junior  # noqa: E402

# Titulos tecnicos en español que el filtro dejaba fuera antes (las vacantes
# locales casi nunca dicen "developer").
TECNICOS = [
    "Desarrollador de Software (web y móvil)",
    "Analista de Sistemas Junior",
    "Programador .NET",
    "Desarrollo Web Full Stack",
    "Ingeniero de Sistemas Informáticos",
    "Desarrollador Junior",
]

# Ruido no tecnico.
NO_TECNICOS = [
    "Analista de Marketing",
    "Asistente de Recursos Humanos",
    "Contador Junior",
    "Ejecutivo de Ventas",
    "Asistente Administrativo",
]

# Nivel objetivo (desde 2026-12-13): junior a mid, empleo remunerado.
ENTRAN = [
    "Junior Software Engineer",
    "Desarrollador Junior",
    "Mid-level Backend Developer",
    "Desarrollador Intermedio .NET",
    "Graduate Software Engineer",
    "Software Engineer",
]

# Caen: pasantias / practicas / trainee y senior.
CAEN = [
    "Pasante de Desarrollo (web y móvil)",
    "Pasantía en Sistemas Informáticos",
    "Practicante de Programación",
    "Prácticas Desarrollo Web",
    "Becario Desarrollo Web",
    "Software Engineering Intern",
    "Internship - Backend",
    "Data Engineer Trainee",
    "Desarrollador Web Senior",
    "Líder de Desarrollo de Software",
    "Arquitecto de Sistemas",
    "Semi Senior Software Engineer",
]


def main() -> int:
    fallos = []
    for t in TECNICOS:
        if not TECH_FILTER.search(t):
            fallos.append(f"tecnico y no pasa TECH_FILTER: {t!r}")
    for t in NO_TECNICOS:
        m = TECH_FILTER.search(t)
        if m:
            fallos.append(f"no tecnico y pasa por {m.group(0)!r}: {t!r}")
    for t in ENTRAN:
        if not filter_junior([{"title": t}]):
            fallos.append(f"deberia ENTRAR por nivel y cae: {t!r}")
    for t in CAEN:
        if filter_junior([{"title": t}]):
            fallos.append(f"deberia CAER por nivel y entra: {t!r}")
    if fallos:
        print("FALLOS:")
        for f in fallos:
            print("  -", f)
        return 1
    print(f"OK — {len(TECNICOS)} tecnicos, {len(NO_TECNICOS)} no tecnicos, "
          f"{len(ENTRAN)} entran por nivel, {len(CAEN)} caen (pasantia/trainee/senior)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
