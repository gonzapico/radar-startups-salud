#!/usr/bin/env python3
"""Importa como fuente "Referencia" las scale-ups europeas de la web previa de Gon
(https://ia.gonzapico.com/salud_digital/startups_europe/, hecha con Perplexity, abril 2026).

Uso: import_referencia.py pplx-data.json --data startups-data.json [--dry-run]

Mapeo: n=name · c=country · ci=city · s=[productType] · st=maturity · f="" (no buscan ronda en el radar) ·
t=description · d="Apr 2026" (última actualización de esa web) · dg=true · y=yearFounded (y_src = la web de
referencia) · w=website · fin=[{r: "Total captado (fundingStage)", a: funding, src: web de referencia}] ·
u=web de referencia · src="Referencia". Todo queda marcado como procedente de esa web, sin verificar, hasta que
el enriquecimiento (Tarea 2) lo contraste con fuentes.
"""
import argparse
import json
import os
import sys
from datetime import date

from common import normalize_name
from validate import validate

REF_URL = "https://ia.gonzapico.com/salud_digital/startups_europe/"


def to_record(d):
    return {
        "n": d["name"], "c": d["country"], "s": [d["productType"]] if d.get("productType") else [],
        "st": d.get("maturity", ""), "f": "", "t": d.get("description", ""), "d": "Apr 2026",
        "dg": True, "y": str(d["yearFounded"]) if d.get("yearFounded") else "", "fo": "",
        "u": REF_URL, "src": "Referencia",
        "ci": d.get("city", ""),
        "w": d["website"] if d.get("website") else "",
        "y_src": REF_URL if d.get("yearFounded") else "",
        "fin": [{"r": f"Total captado ({d['fundingStage']})" if d.get("fundingStage") else "Total captado",
                 "a": d["funding"], "src": REF_URL}] if d.get("funding") else [],
        "enr_notes": "Datos de la web de referencia de Gon (Perplexity, abril 2026), pendientes de contrastar.",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--data", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    with open(args.source, encoding="utf-8") as fh:
        src = json.load(fh)
    with open(args.data, encoding="utf-8") as fh:
        data = json.load(fh)
    have = {normalize_name(s["n"]) for s in data["startups"]}
    added, skipped = [], []
    for d in src:
        rec = to_record(d)
        if not rec["y_src"]:
            rec.pop("y_src")
        key = normalize_name(rec["n"])
        if key in have:
            skipped.append(rec["n"])
            continue
        have.add(key)
        data["startups"].append(rec)  # al final: no son fichas de correo recientes
        added.append(rec["n"])
    data["total_startups"] = len(data["startups"])
    data["referencia"] = sum(1 for s in data["startups"] if s.get("src") == "Referencia")
    data["generado"] = date.today().isoformat()
    if "Referencia" not in data.get("fuentes", ""):
        data["fuentes"] = data.get("fuentes", "") + f"; Referencia: {REF_URL} (Perplexity, abr 2026)"
    errors, warnings = validate(data)
    print(f"[import_referencia] añadidas {len(added)}, ya existentes {len(skipped)}; errores {len(errors)}, avisos {len(warnings)}")
    for e in errors:
        print("  ERROR", e)
    if errors:
        sys.exit(1)
    if args.dry_run:
        return
    tmp = args.data + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, args.data)
    print(f"[import_referencia] escrito {args.data}")


if __name__ == "__main__":
    main()
