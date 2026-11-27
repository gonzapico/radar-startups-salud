#!/usr/bin/env python3
"""Migración única: JSON rico (ya deduplicado) + filas actuales de la pestaña `radar` + Biocat → filas públicas.

Uso: migrate_to_sheet.py --data fichas-dedupe.json --sheet-rows radar-actual.json --biocat refresh/biocat.json
                         --out refresh/work/migration-rows.json --report refresh/reports/migracion-AAAA-MM-DD.md

No escribe en la hoja: produce el bloque de valores (cabecera + filas) que la sesión sube con el conector de
Google Sheets tras el OK de Gon, más el informe con recuentos, fusiones y descartes.
`--sheet-rows` es el JSON devuelto por get_values de `radar!A1:P` (clave "values").
"""
import argparse
import json
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import normalize_name  # noqa: E402
from public_schema import (CAMPANIA_COLUMNS, COLUMNS, PUBLIC_COLUMNS, campaign_to_public, empty_row,  # noqa: E402
                           list_to_row, row_to_list, slug, to_public)


def merge_seed(row, seed):
    """Fila del JSON + fila semilla de la hoja: dato del JSON si existe, si no el de la semilla; fuentes concatenadas."""
    filled = []
    for c in PUBLIC_COLUMNS:
        if c in ("id", "nombre"):
            continue
        if c == "fuentes":
            if seed.get("fuentes") and seed["fuentes"] not in row["fuentes"]:
                row["fuentes"] = row["fuentes"] + " | " + seed["fuentes"]
                filled.append("fuentes")
        elif c == "notas_publicas":
            if seed.get("notas_publicas") and seed["notas_publicas"] not in row["notas_publicas"]:
                row["notas_publicas"] = (row["notas_publicas"] + " | " + seed["notas_publicas"]).strip(" |")
                filled.append("notas")
        elif not row.get(c) and seed.get(c):
            row[c] = seed[c]
            filled.append(c)
    return filled


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--sheet-rows", required=True)
    ap.add_argument("--biocat", default=None)
    ap.add_argument("--dudosas-extra", default=None, help="JSON [{nombre, motivo}] de filas a marcar como dudosas (no startups)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    data = json.load(open(args.data, encoding="utf-8"))
    rows, by_key, log = [], {}, {"semillas_fundidas": [], "semillas_nuevas": [], "biocat": [], "ids_dup": []}
    for s in data["startups"]:
        r = to_public(s)
        if s.get("alias"):
            r["notas_publicas"] = (r["notas_publicas"] + " | Alias: " + ", ".join(s["alias"])).strip(" |")
        if s.get("fechas") and len(s["fechas"]) > 1:
            r["fuentes"] = r["fuentes"] + " | también " + ", ".join(d for d in s["fechas"] if d != s.get("d"))
        if s.get("estado"):
            r["estado"] = s["estado"]
        key = normalize_name(r["nombre"])
        if key in by_key:
            log["ids_dup"].append(r["nombre"])
            continue
        by_key[key] = r
        rows.append(r)
    sheet = json.load(open(args.sheet_rows, encoding="utf-8"))
    values = sheet.get("values", sheet)
    header = [h.strip() for h in values[0]]
    assert header[:16] == PUBLIC_COLUMNS, f"cabecera inesperada en la hoja: {header}"
    for v in values[1:]:
        seed = list_to_row(v, header)
        if not seed["nombre"]:
            continue
        seed["id"] = seed["id"] or slug(seed["nombre"])
        key = normalize_name(seed["nombre"])
        if key in by_key:
            filled = merge_seed(by_key[key], seed)
            log["semillas_fundidas"].append((seed["nombre"], by_key[key]["nombre"], filled))
        else:
            by_key[key] = seed
            rows.append(seed)
            log["semillas_nuevas"].append(seed["nombre"])
    if args.biocat:
        for b in json.load(open(args.biocat, encoding="utf-8")):
            key = normalize_name(b["nombre"])
            if key in by_key:
                log["ids_dup"].append(b["nombre"] + " (Biocat, ya existía)")
                continue
            r = empty_row()
            r["id"], r["nombre"] = slug(b["nombre"]), b["nombre"]
            r["fuentes"] = b.get("fuentes", "Biocat INNOPASS") + f" · alta {date.today().isoformat()}"
            r["notas_publicas"] = b.get("notas_publicas", "")
            by_key[key] = r
            rows.append(r)
            log["biocat"].append(b["nombre"])
    if args.dudosas_extra:
        for d in json.load(open(args.dudosas_extra, encoding="utf-8")):
            r = by_key.get(normalize_name(d["nombre"]))
            if r is not None and r["estado"] == "activa":
                r["estado"] = f"dudosa: {d['motivo']}"
                log.setdefault("dudosas_extra", []).append(d["nombre"])
    ids = Counter(r["id"] for r in rows)
    dup_ids = [k for k, v in ids.items() if v > 1]
    assert not dup_ids, f"ids repetidos: {dup_ids}"
    camps = [campaign_to_public(c) for c in data.get("campanias_capital_cell", [])]
    out = {"radar": {"header": COLUMNS, "values": [row_to_list(r) for r in rows]},
           "radar_campanias": {"header": CAMPANIA_COLUMNS, "values": [[c[k] for k in CAMPANIA_COLUMNS] for c in camps]}}
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    by_src = Counter(r["fuentes"].split("|")[0].split("·")[0].strip() for r in rows)
    estados = Counter("activa" if r["estado"] == "activa" else r["estado"].split(":")[0] for r in rows)
    filled_cols = Counter(c for r in rows for c in PUBLIC_COLUMNS if r.get(c))
    lines = [f"# Migración a la pestaña radar · {date.today().isoformat()} (ensayo)", "",
             f"Filas resultantes: {len(rows)} · campañas: {len(camps)}",
             "Por primera fuente: " + ", ".join(f"{k} {v}" for k, v in by_src.most_common()),
             "Por estado: " + ", ".join(f"{k} {v}" for k, v in estados.items()), "",
             "## Cobertura por columna", "", "| columna | filas con dato |", "|---|---|"]
    lines += [f"| {c} | {filled_cols.get(c, 0)} |" for c in PUBLIC_COLUMNS]
    lines += ["", f"## Semillas de la hoja fundidas con una ficha existente ({len(log['semillas_fundidas'])})", ""]
    lines += [f"- {a} → {b}: {', '.join(f) or 'sin campos nuevos'}" for a, b, f in log["semillas_fundidas"]] or ["- Ninguna"]
    lines += ["", f"## Semillas de la hoja añadidas como filas nuevas ({len(log['semillas_nuevas'])})", "", ", ".join(log["semillas_nuevas"]) or "- Ninguna"]
    lines += ["", f"## Biocat INNOPASS añadidas ({len(log['biocat'])})", "", ", ".join(log["biocat"]) or "- Ninguna"]
    lines += ["", f"## Descartadas por nombre repetido ({len(log['ids_dup'])})", "", ", ".join(log["ids_dup"]) or "- Ninguna"]
    lines += ["", f"## Marcadas dudosas por no ser startups ({len(log.get('dudosas_extra', []))})", "", ", ".join(log.get("dudosas_extra", [])) or "- Ninguna"]
    open(args.report, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines[:5]))
    print(f"[migrate] valores en {args.out}, informe en {args.report}")


if __name__ == "__main__":
    main()
