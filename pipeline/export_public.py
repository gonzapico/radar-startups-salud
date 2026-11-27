#!/usr/bin/env python3
"""Hoja `radar` (+ `radar_campanias`) → radar-public.json y radar_campanias.json para la web.

Uso: export_public.py --radar valores-radar.json [--campanias valores-campanias.json] --out-dir .
`valores-*.json` es lo devuelto por get_values (clave "values") o el bloque {"header","values"} de la migración.
Excluye las filas con estado "fusionada…"; conserva las "dudosa…" (la web las etiqueta). Valida: 17 columnas,
ids únicos, nombre no vacío. Termina con código 1 si algo falla y no escribe nada.
"""
import argparse
import json
import os
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from public_schema import CAMPANIA_COLUMNS, COLUMNS, ESTADO_ACTIVA, PUBLIC_COLUMNS, list_to_row, slug  # noqa: E402


def load_values(path):
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict) and "values" in data:
        header = data.get("header") or [h.strip() for h in data["values"][0]]
        values = data["values"] if data.get("header") else data["values"][1:]
        return header, values
    raise SystemExit(f"{path}: formato no reconocido (se espera 'values')")


def rows_from_values(header, values):
    errors, rows, ids = [], [], Counter()
    if header[:16] != PUBLIC_COLUMNS:
        errors.append(f"cabecera inesperada: {header[:16]}")
    for i, v in enumerate(values, start=2):
        r = list_to_row(v, header)
        if not r["nombre"]:
            if any(x.strip() for x in v):
                errors.append(f"fila {i}: sin nombre")
            continue
        if not r["id"]:
            r["id"] = slug(r["nombre"])
        ids[r["id"]] += 1
        rows.append(r)
    for k, n in ids.items():
        if n > 1:
            errors.append(f"id repetido: {k} ({n})")
    return rows, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--radar", required=True)
    ap.add_argument("--campanias", default=None)
    ap.add_argument("--out-dir", default=".")
    args = ap.parse_args()
    header, values = load_values(args.radar)
    rows, errors = rows_from_values(header, values)
    public = [r for r in rows if not r["estado"].lower().startswith("fusionada")]
    camps = []
    if args.campanias:
        ch, cv = load_values(args.campanias)
        for v in cv:
            c = {k: (v[i].strip() if i < len(v) and v[i] else "") for i, k in enumerate(ch)}
            if c.get("nombre"):
                camps.append({k: c.get(k, "") for k in CAMPANIA_COLUMNS})
    if errors:
        print("ERRORES:", *errors, sep="\n- ")
        sys.exit(1)
    by_src = Counter(r["fuentes"].split("|")[0].split("·")[0].strip() for r in public)
    out = {
        "generado": date.today().isoformat(),
        "fuente_de_verdad": "Hoja de Google 'Prospectos salud digital - Embudo 100k (nov 2026)', pestaña radar",
        "columnas": COLUMNS,
        "total": len(public),
        "por_fuente": dict(by_src.most_common()),
        "dudosas": sum(1 for r in public if r["estado"] != ESTADO_ACTIVA),
        "filas": public,
    }
    os.makedirs(args.out_dir, exist_ok=True)
    with open(os.path.join(args.out_dir, "radar-public.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    with open(os.path.join(args.out_dir, "radar_campanias.json"), "w", encoding="utf-8") as fh:
        json.dump({"generado": out["generado"], "campanias": camps}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"[export_public] {len(public)} filas públicas ({out['dudosas']} dudosas, {len(rows) - len(public)} fusionadas excluidas), "
          f"{len(camps)} campañas · " + ", ".join(f"{k} {v}" for k, v in by_src.most_common()))


if __name__ == "__main__":
    main()
