#!/usr/bin/env python3
"""Elige las filas de `radar` que toca enriquecer esta semana y las vuelca en el formato de lote del BRIEF.

Uso: enrich_select.py --sheet valores-radar.json --out refresh/enrich/batches/weekly-AAAA-MM-DD.json [--max 25]
Criterio: estado activa, sin marca "revisado" en fuentes, y con web, año o fundadores vacíos. Las más recientes
primero (fecha de la columna fuentes). Cada entrada lleva n, c, s, st, f, t, d, src, u como los lotes antiguos.
"""
import argparse
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import parse_date  # noqa: E402
from public_schema import list_to_row, source_date, source_name  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=25)
    args = ap.parse_args()
    sj = json.load(open(args.sheet, encoding="utf-8"))
    header = [h.strip() for h in (sj.get("header") or sj["values"][0])]
    body = sj["values"] if sj.get("header") else sj["values"][1:]
    rows = [list_to_row(v, header) for v in body]
    cands = [r for r in rows if r["nombre"] and r["estado"] == "activa" and "revisado" not in r["fuentes"]
             and (not r["web"] or not r["ano_fundacion"] or not r["fundadores"])]
    cands.sort(key=lambda r: parse_date(source_date(r)) or parse_date("1 Jan 2000"), reverse=True)
    batch = []
    for r in cands[: args.max]:
        urls = [u for u in r["fuentes"].split(" | ") if u.startswith("http")]
        batch.append({"n": r["nombre"], "c": r["pais"], "s": [x.strip() for x in r["especialidad"].split(",") if x.strip()],
                      "st": r["fase"] or r["madurez"], "f": r["ronda_buscada"], "t": r["notas_publicas"].split(" | ")[0],
                      "d": source_date(r), "src": source_name(r), "u": urls[0] if urls else "", "_web_actual": r["web"]})
    json.dump(batch, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[enrich_select] {len(batch)} filas para enriquecer (de {len(cands)} candidatas) → {args.out}")


if __name__ == "__main__":
    main()
