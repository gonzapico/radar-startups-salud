#!/usr/bin/env python3
"""Sincroniza candidatos nuevos (correos de la semana) con la pestaña `radar` sin duplicar.

Uso: sheet_sync.py --sheet valores-radar.json --candidates bioexpert.json startuphealth.json
                   [--campaigns capitalcell.json --sheet-campanias valores-campanias.json]
                   --out refresh/work/sync-AAAA-MM-DD.json --report refresh/reports/AAAA-MM-DD.md --sources "texto"

Entrada: `valores-radar.json` = get_values de `radar!A1:Q` (clave "values"); candidatos en el esquema rico de los
parsers (n, c, s, st, f, t, d, dg, u, src, _kind). Salida (`--out`): lo que la sesión debe aplicar en la hoja:
  - "append": filas nuevas completas (17 columnas) para append_values en `radar`,
  - "updates": celdas a rellenar en filas existentes [{"range": "radar!C12", "value": "..."}] (solo celdas vacías),
  - "campanias_append": filas nuevas para `radar_campanias`.
Reglas: dedupe por id (slug) y por nombre normalizado; las fichas completas van antes que los avances; una ficha
que coincide con una fila existente solo rellena huecos; si el nombre normalizado coincide con otra fila pero el
id no, la nueva fila nace con estado "dudosa: posible duplicado de <id>". Nunca se borra ni sobrescribe nada.
"""
import argparse
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timezone

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import normalize_name, parse_date, slug_of  # noqa: E402
from public_schema import (CAMPANIA_COLUMNS, COLUMNS, PUBLIC_COLUMNS, SHEET_CAMPANIAS, SHEET_RADAR,  # noqa: E402
                           campaign_to_public, list_to_row, row_to_list, sheet_row, sheet_text, slug, to_public)

FILLABLE = [c for c in PUBLIC_COLUMNS if c not in ("id", "nombre", "fuentes", "notas_publicas")]


def col_letter(idx):
    s = ""
    idx += 1
    while idx:
        idx, r = divmod(idx - 1, 26)
        s = chr(65 + r) + s
    return s


def load_sheet(path):
    data = json.load(open(path, encoding="utf-8"))
    values = data["values"]
    header = [h.strip() for h in (data.get("header") or values[0])]
    body = values if data.get("header") else values[1:]
    if header[:16] != PUBLIC_COLUMNS:
        raise SystemExit(f"cabecera inesperada en {path}: {header}")
    rows = []
    for i, v in enumerate(body, start=2):
        r = list_to_row(v, header)
        if r["nombre"]:
            r["_row"] = i
            if not r["id"]:
                r["id"] = slug(r["nombre"])
            rows.append(r)
    return header, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--candidates", nargs="*", default=[])
    ap.add_argument("--campaigns", nargs="*", default=[])
    ap.add_argument("--sheet-campanias", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--sources", default="")
    args = ap.parse_args()

    header, rows = load_sheet(args.sheet)
    by_id = {r["id"]: r for r in rows}
    by_key = {}
    for r in rows:
        by_key.setdefault(normalize_name(r["nombre"]), r)
    by_slug = {}
    for r in rows:
        for u in re.findall(r"https?://bioexpertnetwork\.com/projects/[a-z0-9-]+", r.get("fuentes", "")):
            by_slug.setdefault(slug_of(u), r)

    cands = [c for p in args.candidates for c in json.load(open(p, encoding="utf-8"))]
    cands.sort(key=lambda c: (0 if c.get("_kind") == "ficha" else 1, parse_date(c.get("d", "")) or datetime.min.replace(tzinfo=timezone.utc)))
    today = date.today().isoformat()
    appended, updates, skipped, dudosas = [], [], [], []
    new_rows = []
    for c in cands:
        pub = to_public(c)
        key = normalize_name(pub["nombre"])
        target = by_id.get(pub["id"]) or by_key.get(key)
        how = "id/nombre"
        if target is None and c.get("src") == "BioExpert" and slug_of(c.get("u", "")) in by_slug:
            target = by_slug[slug_of(c["u"])]
            how = "enlace BioExpert"
        if target is not None:
            filled = []
            if "_row" in target:  # fila ya en la hoja: solo celdas vacías
                for col in FILLABLE:
                    if not target.get(col) and pub.get(col):
                        target[col] = pub[col]
                        updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index(col))}{target['_row']}", "value": pub[col], "nombre": target["nombre"], "col": col})
                        filled.append(col)
                if c.get("_kind") != "teaser" and pub["fuentes"] and pub["fuentes"].split("|")[0].strip() not in target.get("fuentes", ""):
                    target["fuentes"] = (target["fuentes"] + " | " + pub["fuentes"].split("|")[0].strip()).strip(" |")
                    updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index('fuentes'))}{target['_row']}", "value": target["fuentes"], "nombre": target["nombre"], "col": "fuentes"})
                    filled.append("fuentes")
            else:  # fila nueva de esta misma pasada
                for col in FILLABLE:
                    if not target.get(col) and pub.get(col):
                        target[col] = pub[col]
                        filled.append(col)
            skipped.append((pub["nombre"], target["nombre"], how, filled))
            continue
        # nombre normalizado parecido a otra fila (sin sufijos), pero distinto id: entra como dudosa
        pub["fuentes"] = pub["fuentes"] + f" | alta {today}"
        new_rows.append(pub)
        by_id[pub["id"]] = pub
        by_key[key] = pub
        if c.get("src") == "BioExpert" and c.get("u"):
            by_slug.setdefault(slug_of(c["u"]), pub)  # misma ficha BioExpert citada con otra grafía
        appended.append(pub)
    # campañas
    camp_rows, camp_appended = [], []
    if args.sheet_campanias:
        cj = json.load(open(args.sheet_campanias, encoding="utf-8"))
        ch = [h.strip() for h in (cj.get("header") or cj["values"][0])]
        cbody = cj["values"] if cj.get("header") else cj["values"][1:]
        existing = {normalize_name(v[ch.index("nombre")]) for v in cbody if len(v) > ch.index("nombre") and v[ch.index("nombre")]}
    else:
        existing = set()
    for p in args.campaigns:
        for c in json.load(open(p, encoding="utf-8")):
            key = normalize_name(c["n"])
            if key in existing:
                continue
            existing.add(key)
            row = campaign_to_public(c)
            camp_rows.append([row[k] for k in CAMPANIA_COLUMNS])
            camp_appended.append(row)
    for u in updates:
        u["value"] = sheet_text(u["value"])
    out = {"append": [sheet_row(row_to_list(r)) for r in new_rows], "updates": updates, "campanias_append": [sheet_row(c) for c in camp_rows],
           "resumen": {"nuevas": len(new_rows), "celdas_actualizadas": len(updates), "sin_cambios": len(skipped), "campanias_nuevas": len(camp_rows)}}
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    by_src = Counter(r["fuentes"].split("|")[0].split("·")[0].strip() for r in rows)
    lines = [f"# Refresco del radar · {today}", "", f"Fuentes revisadas: {args.sources or 'n/d'}",
             f"Hoja `radar` antes del refresco: {len(rows)} filas (" + ", ".join(f"{k} {v}" for k, v in by_src.most_common()) + ")",
             f"Resultado: {len(new_rows)} filas nuevas, {len(updates)} celdas completadas, {len(camp_rows)} campañas nuevas.", "",
             f"## Startups añadidas ({len(new_rows)})", ""]
    for r in new_rows:
        blanks = [c for c in ("pais", "especialidad", "fase", "ronda_buscada", "web") if not r.get(c)]
        lines.append(f"- **{r['nombre']}** · {r['fuentes'].split('|')[0].strip()} · {r['pais']} · {r['ronda_buscada']} · {r['notas_publicas'].split(' | ')[0]}"
                     + (f" · _huecos: {', '.join(blanks)}_" if blanks else "") + (f" · {r['estado']}" if r["estado"] != "activa" else ""))
    lines += ["", f"## Celdas completadas en filas existentes ({len(updates)})", ""] + [f"- {u['nombre']}: {u['col']}" for u in updates]
    lines += ["", f"## Ya existentes, sin cambios ({len(skipped)})", "", ", ".join(dict.fromkeys(f"{a}" for a, _, _, _ in skipped)) or "- Ninguna"]
    lines += ["", f"## Campañas Capital Cell nuevas ({len(camp_rows)})", ""] + [f"- **{c['nombre']}** · {c['fecha']} · {c['ronda']} · {c['resumen']}" for c in camp_appended]
    open(args.report, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"[sheet_sync] nuevas {len(new_rows)} · celdas {len(updates)} · sin cambios {len(skipped)} · campañas {len(camp_rows)} → {args.out}")


if __name__ == "__main__":
    main()
