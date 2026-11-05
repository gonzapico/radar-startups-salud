#!/usr/bin/env python3
"""Genera radar.html: la web con el JSON incrustado, para abrirla en local sin servidor.

Uso: make_standalone.py [index.html] [startups-data.json] [-o radar.html]
"""
import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("html", nargs="?", default=os.path.join(ROOT, "index.html"))
    ap.add_argument("data", nargs="?", default=os.path.join(ROOT, "startups-data.json"))
    ap.add_argument("-o", "--out", default=os.path.join(ROOT, "radar.html"))
    args = ap.parse_args()
    with open(args.html, encoding="utf-8") as fh:
        html = fh.read()
    with open(args.data, encoding="utf-8") as fh:
        data = fh.read().replace("</script", "<\\/script")
    block = f'<script type="application/json" id="radar-data">{data}</script>\n<script>'
    out = html.replace("<script>\n(function () {", block + "\n(function () {", 1)
    if out == html:
        raise SystemExit("No se encontró el bloque de script de index.html")
    out = '<!doctype html>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n' + out
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(out)
    print(f"escrito {args.out}")


if __name__ == "__main__":
    main()
