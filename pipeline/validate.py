#!/usr/bin/env python3
"""Valida startups-data.json: JSON correcto, campos y tipos, sin duplicados por nombre normalizado.

Uso: validate.py startups-data.json [--strict]
Sale con código 1 si hay errores. Las advertencias (p. ej. dos fichas con el mismo
enlace BioExpert) no bloquean salvo con --strict.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict

from common import normalize_name, slug_of

FIELDS = {"n": str, "c": str, "s": list, "st": str, "f": str, "t": str, "d": str,
          "dg": bool, "y": str, "fo": str, "u": str, "src": str}
# Campos opcionales del enriquecimiento (Tarea 2); todos con fuente
ENRICH_FIELDS = {"w": str, "y_src": str, "fos": list, "fin": list, "mk": bool, "mk_src": str,
                 "mk_note": str, "enr": str, "enr_src": list, "enr_notes": str, "ci": str}
SOURCES = {"BioExpert", "StartUp Health", "Referencia"}
CAMPAIGN_FIELDS = {"n": str, "d": str, "f": str, "t": str, "dg": bool}


def validate(data):
    errors, warnings = [], []
    if not isinstance(data, dict) or "startups" not in data:
        return ["El JSON no tiene la clave 'startups'"], []
    startups = data["startups"]
    if not isinstance(startups, list):
        return ["'startups' no es una lista"], []
    names = Counter()
    slugs = defaultdict(list)
    for i, s in enumerate(startups):
        where = f"startups[{i}] ({s.get('n', '?') if isinstance(s, dict) else '?'})"
        if not isinstance(s, dict):
            errors.append(f"{where}: no es un objeto")
            continue
        for k, typ in FIELDS.items():
            if k not in s:
                errors.append(f"{where}: falta el campo '{k}'")
            elif not isinstance(s[k], typ):
                errors.append(f"{where}: '{k}' debería ser {typ.__name__}")
        for k in s:
            if k in ENRICH_FIELDS:
                if not isinstance(s[k], ENRICH_FIELDS[k]):
                    errors.append(f"{where}: '{k}' debería ser {ENRICH_FIELDS[k].__name__}")
            elif k not in FIELDS and not k.startswith("_"):
                warnings.append(f"{where}: campo desconocido '{k}'")
            if k.startswith("_"):
                errors.append(f"{where}: campo temporal '{k}' no debe guardarse")
        if s.get("y") and not s.get("y_src"):
            errors.append(f"{where}: 'y' sin fuente (y_src)")
        if s.get("fo") and not s.get("fos"):
            errors.append(f"{where}: 'fo' sin lista de fundadores con fuente (fos)")
        for f in s.get("fos", []) or []:
            if not isinstance(f, dict) or not f.get("n") or not str(f.get("src", "")).startswith("http"):
                errors.append(f"{where}: fundador sin nombre o sin fuente")
            elif f.get("li") and not str(f.get("li_src", "")).startswith("http"):
                errors.append(f"{where}: LinkedIn de '{f.get('n')}' sin li_src")
        for r in s.get("fin", []) or []:
            if not isinstance(r, dict) or not str(r.get("src", "")).startswith("http"):
                errors.append(f"{where}: ronda sin fuente")
        if s.get("mk") in (True, False) and not s.get("mk_src"):
            errors.append(f"{where}: 'mk' sin fuente (mk_src)")
        if not s.get("n", "").strip():
            errors.append(f"{where}: nombre vacío")
        if s.get("src") not in SOURCES:
            errors.append(f"{where}: fuente desconocida '{s.get('src')}'")
        names[normalize_name(s.get("n", ""))] += 1
        sl = slug_of(s.get("u", ""))
        if sl:
            slugs[sl].append(s.get("n", ""))
    for key, count in names.items():
        if count > 1:
            errors.append(f"Duplicado por nombre normalizado '{key}' ({count} fichas)")
    for sl, ns in slugs.items():
        if len(ns) > 1:
            warnings.append(f"Mismo enlace BioExpert /{sl}/ en {len(ns)} fichas: {', '.join(ns)}")
    camps = data.get("campanias_capital_cell", [])
    if not isinstance(camps, list):
        errors.append("'campanias_capital_cell' no es una lista")
    else:
        cn = Counter()
        for i, c in enumerate(camps):
            if not isinstance(c, dict):
                errors.append(f"campanias_capital_cell[{i}]: no es un objeto")
                continue
            for k, typ in CAMPAIGN_FIELDS.items():
                if k not in c or not isinstance(c[k], typ):
                    errors.append(f"campanias_capital_cell[{i}] ({c.get('n', '?')}): campo '{k}' ausente o de tipo incorrecto")
            cn[normalize_name(c.get("n", ""))] += 1
        for key, count in cn.items():
            if count > 1:
                errors.append(f"Campaña duplicada '{key}' ({count})")
    # Contadores de cabecera
    be = sum(1 for s in startups if isinstance(s, dict) and s.get("src") == "BioExpert")
    sh = sum(1 for s in startups if isinstance(s, dict) and s.get("src") == "StartUp Health")
    if data.get("total_startups") != len(startups):
        warnings.append(f"total_startups={data.get('total_startups')} pero hay {len(startups)} fichas")
    if data.get("bioexpert") != be or data.get("startup_health") != sh:
        warnings.append(f"contadores por fuente desactualizados (BioExpert {be}, StartUp Health {sh})")
    return errors, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--strict", action="store_true", help="las advertencias también fallan")
    args = ap.parse_args()
    try:
        with open(args.path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: no se puede leer el JSON: {exc}")
        sys.exit(1)
    errors, warnings = validate(data)
    for w in warnings:
        print(f"AVISO: {w}")
    for e in errors:
        print(f"ERROR: {e}")
    n = len(data.get("startups", []))
    print(f"{n} startups, {len(data.get('campanias_capital_cell', []))} campañas, "
          f"{len(errors)} errores, {len(warnings)} avisos")
    if errors or (args.strict and warnings):
        sys.exit(1)


if __name__ == "__main__":
    main()
