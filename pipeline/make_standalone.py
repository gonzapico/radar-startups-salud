#!/usr/bin/env python3
"""Genera radar.html: la web con los JSON públicos incrustados, para abrirla en local sin servidor.

Uso: make_standalone.py [-o radar.html]  (lee index.html, radar-public.json y radar_campanias.json del proyecto)
"""
import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", "--out", default=os.path.join(ROOT, "radar.html"))
    args = ap.parse_args()
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    data = open(os.path.join(ROOT, "radar-public.json"), encoding="utf-8").read().replace("</script", "<\\/script")
    camps_path = os.path.join(ROOT, "radar_campanias.json")
    camps = open(camps_path, encoding="utf-8").read().replace("</script", "<\\/script") if os.path.exists(camps_path) else ""
    block = f'<script type="application/json" id="radar-data">{data}</script>\n'
    if camps:
        block += f'<script type="application/json" id="radar-camps">{camps}</script>\n'
    marker = "<script>\n(function () {\n  'use strict';"
    if marker not in html:
        raise SystemExit("No se encontró el bloque de script principal de index.html")
    out = html.replace(marker, block + marker, 1)
    out = '<!doctype html>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n' + out
    open(args.out, "w", encoding="utf-8").write(out)
    print(f"escrito {args.out}")


if __name__ == "__main__":
    main()
