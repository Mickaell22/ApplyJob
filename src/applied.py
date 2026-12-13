"""Persistencia simple de URLs vistas/postuladas (txt, una URL por linea).

Compartido por cli/run_discover.py (descubrir/listar) y cli/gen_cover.py (generar carta),
para no duplicar la logica de tracking.

- applied_urls.txt          : URLs con carta generada o postulacion real -> nunca re-listar.
- output/seen_discovered.txt : URLs ya mostradas en una corrida de descubrimiento
  previa -> evita re-listar lo mismo cada dia (output/ esta gitignored).

ponytail: txt plano en vez de DB. Techo: O(n) al cargar y sin locking. Para
miles de URLs/dia migrar a sqlite; a esta escala (decenas/dia) sobra.
"""
import os

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPLIED_FILE = os.path.join(_BASE, "applied_urls.txt")
SEEN_FILE = os.path.join(_BASE, "output", "seen_discovered.txt")


def _load(path: str) -> set[str]:
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}


def _append(path: str, url: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(url + "\n")


def load_applied() -> set[str]:
    return _load(APPLIED_FILE)


def mark_applied(url: str) -> None:
    _append(APPLIED_FILE, url)


def load_seen() -> set[str]:
    return _load(SEEN_FILE)


def mark_seen(url: str) -> None:
    _append(SEEN_FILE, url)


def merge_csv(csv_path: str, target: str = APPLIED_FILE) -> int:
    """Suma a `target` las URLs de la columna `url` del registro compartido.

    El registro es la hoja "postulaciones" en Drive (la bajan run_daily.sh como
    CSV): ahi anota Duet lo que postula fuera de este repo. Devuelve cuantas
    URLs nuevas agrego. Filas sin URL (las del tracker viejo) se ignoran.
    """
    import csv
    if not os.path.exists(csv_path):
        return 0
    known = _load(target)
    with open(csv_path, encoding="utf-8", newline="") as f:
        urls = {(r.get("url") or "").strip() for r in csv.DictReader(f)}
    nuevas = sorted(u for u in urls if u.startswith("http") and u not in known)
    for u in nuevas:
        _append(target, u)
    return len(nuevas)


# `python3 src/applied.py <postulaciones.csv>` fusiona el registro compartido;
# sin argumentos corre el self-check (sin frameworks).
if __name__ == "__main__":
    import sys
    import tempfile
    if len(sys.argv) > 1:
        print(f"registro compartido: {merge_csv(sys.argv[1])} URL(s) nuevas en applied_urls.txt")
        sys.exit(0)
    tmp = os.path.join(tempfile.gettempdir(), "applied_selfcheck.txt")
    if os.path.exists(tmp):
        os.remove(tmp)
    assert _load(tmp) == set(), "archivo inexistente debe dar set vacio"
    _append(tmp, "https://a.com/1")
    _append(tmp, "https://a.com/2")
    assert _load(tmp) == {"https://a.com/1", "https://a.com/2"}, "deben persistir 2 urls"
    csv_tmp = tmp + ".csv"
    with open(csv_tmp, "w", encoding="utf-8") as f:
        f.write("fecha,empresa,url\n1,A,https://a.com/2\n2,B,https://b.com/9\n3,C,\n")
    assert merge_csv(csv_tmp, tmp) == 1, "solo b.com/9 es nueva; la fila sin url se ignora"
    assert merge_csv(csv_tmp, tmp) == 0, "segunda pasada no duplica"
    os.remove(tmp)
    os.remove(csv_tmp)
    print("applied.py self-check OK")
