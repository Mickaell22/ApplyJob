"""Self-check del parseo de paginas de oferta (sin red, sin frameworks).

Caso real (2026-12-14): en LinkedIn el <main> trae ~2000 caracteres de formularios de
login antes de la oferta; con el recorte a 3000 el "4+ years" quedaba afuera y el filtro
de experiencia dejaba pasar ofertas de 4+ años.
Correr: .venv/bin/python3 tests/test_scraper.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.scraper import _parse_html  # noqa: E402
from src import boards  # noqa: E402

login = "Email o teléfono Contraseña Mostrar ¿Has olvidado tu contraseña? Iniciar sesión " * 40
html = f"""<html><body><main>
<section class="top-card"><a class="topcard__org-name-link" href="#">BairesDev</a></section>
<div class="login">{login}</div>
<div class="show-more-less-html__markup">What We Are Looking For 4+ years of experience
in Backend Engineering with a focus on the Microsoft stack. Advanced proficiency in English.</div>
</main></body></html>"""

job = _parse_html(html, "https://ec.linkedin.com/jobs/view/1")
assert job["description"].startswith("What We Are Looking For"), job["description"][:80]
assert "Contraseña" not in job["description"], "el login no debe colarse en la descripcion"
assert job["company"] == "BairesDev", job["company"]

job.update(title="Backend Engineer (.NET)", url="https://ec.linkedin.com/jobs/view/1")
assert boards.filter_entry_level([job]) == [], "4+ años debe caer en el filtro de experiencia"

# Sin el bloque de LinkedIn sigue usando <main> como antes
plain = _parse_html("<html><body><main>Oferta generica con requisitos</main></body></html>", "https://x.com")
assert plain["description"] == "Oferta generica con requisitos"

print("test_scraper OK")
