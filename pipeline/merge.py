#!/usr/bin/env python3
"""Fusiona candidatos nuevos en startups-data.json sin duplicar y escribe un resumen.

Uso:
  merge.py --data startups-data.json [--candidates c1.json c2.json ...]
           [--campaigns camp.json] [--report refresh/reports/2026-11-06.md] [--dry-run]

Reglas:
  - Deduplicación por nombre normalizado (minúsculas, sin acentos/símbolos/sufijos legales).
  - Si el nombre ya existe: solo se rellenan los campos vacíos de la ficha existente
    (nunca se sobrescribe un dato que ya constaba).
  - Si es BioExpert y el enlace /projects/slug/ ya existe en otra ficha (p. ej. un
    avance "Check out X" anterior), se completa esa ficha en vez de añadir otra.
  - Si no existe: se añade al principio de la lista (la lista va de reciente a antiguo).
  - Campañas Capital Cell: deduplicación por nombre normalizado; nuevas al principio.
  - Solo se escribe el fichero si el resultado pasa validate.py. Si no, se conserva
    el anterior y el script termina con código 1.
"""
import argparse
import json
import os
import shutil
import sys
from datetime import date, datetime, timezone

from common import normalize_name, slug_of
from validate import validate

FILL_FIELDS = ["c", "s", "st", "f", "t", "d", "y", "fo", "u"]


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def strip_private(rec):
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def fill_blanks(existing, cand):
    filled = []
    for k in FILL_FIELDS:
        cur = existing.get(k)
        new = cand.get(k)
        if (cur in ("", [], None)) and new not in ("", [], None):
            existing[k] = new
            filled.append(k)
    if not existing.get("dg") and cand.get("dg"):
        existing["dg"] = True
        filled.append("dg")
    return filled


def merge(data, candidates, campaigns):
    startups = data.setdefault("startups", [])
    camps = data.setdefault("campanias_capital_cell", [])
    by_name = {normalize_name(s["n"]): s for s in startups}
    by_slug = {}
    for s in startups:
        sl = slug_of(s.get("u", ""))
        if sl and sl not in by_slug:
            by_slug[sl] = s
    added, completed, skipped = [], [], []
    # Las fichas completas van antes que los avances "Check out X" (y, a igualdad, el correo más antiguo
    # primero), para que una startup nueva nazca con su nombre, pitch y fecha de ficha.
    from common import parse_date  # noqa: PLC0415
    candidates = sorted(candidates, key=lambda c: (0 if c.get("_kind") == "ficha" else 1,
                                                   (parse_date(c.get("d", "")) or datetime.min.replace(tzinfo=timezone.utc))))
    for cand in candidates:
        cand = strip_private(cand)
        key = normalize_name(cand.get("n", ""))
        if not key:
            continue
        target = by_name.get(key)
        how = "nombre"
        if target is None and cand.get("src") == "BioExpert":
            sl = slug_of(cand.get("u", ""))
            if sl and sl in by_slug:
                target = by_slug[sl]
                how = f"enlace /{sl}/"
        if target is not None:
            filled = fill_blanks(target, cand)
            if filled:
                completed.append((target["n"], how, filled))
            else:
                skipped.append((cand["n"], how))
            by_name.setdefault(key, target)
            continue
        startups.insert(0, cand)
        by_name[key] = cand
        sl = slug_of(cand.get("u", ""))
        if sl:
            by_slug.setdefault(sl, cand)
        added.append(cand)
    camp_added, camp_skipped = [], []
    camp_names = {normalize_name(c["n"]) for c in camps}
    for c in campaigns:
        c = strip_private(c)
        key = normalize_name(c.get("n", ""))
        if not key or key in camp_names:
            camp_skipped.append(c.get("n", ""))
            continue
        camps.insert(0, c)
        camp_names.add(key)
        camp_added.append(c)
    # cabecera
    data["generado"] = date.today().isoformat()
    data["total_startups"] = len(startups)
    data["bioexpert"] = sum(1 for s in startups if s.get("src") == "BioExpert")
    data["startup_health"] = sum(1 for s in startups if s.get("src") == "StartUp Health")
    data["referencia"] = sum(1 for s in startups if s.get("src") == "Referencia")
    data["bioexpert_con_ficha_completa"] = sum(1 for s in startups if s.get("src") == "BioExpert" and s.get("c"))
    return added, completed, skipped, camp_added, camp_skipped


def write_report(path, added, completed, skipped, camp_added, camp_skipped, errors, warnings, data, sources):
    lines = [f"# Refresco del radar · {date.today().isoformat()}", ""]
    lines.append(f"Fuentes revisadas: {sources or 'n/d'}")
    lines.append(f"Total tras el refresco: {data.get('total_startups')} startups "
                 f"(BioExpert {data.get('bioexpert')}, StartUp Health {data.get('startup_health')}"
                 + (f", Referencia {data.get('referencia')}" if data.get("referencia") else "") + "), "
                 f"{len(data.get('campanias_capital_cell', []))} campañas Capital Cell.")
    lines += ["", f"## Startups añadidas ({len(added)})", ""]
    for s in added or []:
        blanks = [k for k in ("c", "s", "st", "f", "u") if s.get(k) in ("", [])]
        lines.append(f"- **{s['n']}** · {s.get('src')} · {s.get('d')} · {s.get('t', '')}"
                     + (f" · _huecos: {', '.join(blanks)}_" if blanks else ""))
    if not added:
        lines.append("- Ninguna")
    lines += ["", f"## Fichas completadas ({len(completed)})", ""]
    for n, how, filled in completed or []:
        lines.append(f"- {n} (coincidencia por {how}): {', '.join(filled)}")
    if not completed:
        lines.append("- Ninguna")
    lines += ["", f"## Ya existentes, sin cambios ({len(skipped)})", ""]
    lines.append(", ".join(dict.fromkeys(n for n, _ in skipped)) if skipped else "- Ninguna")
    lines += ["", f"## Campañas Capital Cell añadidas ({len(camp_added)})", ""]
    for c in camp_added or []:
        lines.append(f"- **{c['n']}** · {c.get('d')} · {c.get('f')} · {c.get('t')}")
    if not camp_added:
        lines.append("- Ninguna" + (f" (ya existían: {', '.join(camp_skipped)})" if camp_skipped else ""))
    lines += ["", "## Validación", ""]
    lines.append(f"- Errores: {len(errors)}" + (" → NO se ha escrito el JSON" if errors else ""))
    for e in errors:
        lines.append(f"  - {e}")
    lines.append(f"- Avisos: {len(warnings)}")
    for w in warnings:
        lines.append(f"  - {w}")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--candidates", nargs="*", default=[])
    ap.add_argument("--campaigns", nargs="*", default=[])
    ap.add_argument("--report", default=None)
    ap.add_argument("--sources", default="", help="texto libre: qué remitentes/ventana se revisaron")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data = load(args.data)
    candidates = [c for p in args.candidates for c in load(p)]
    campaigns = [c for p in args.campaigns for c in load(p)]
    added, completed, skipped, camp_added, camp_skipped = merge(data, candidates, campaigns)
    errors, warnings = validate(data)
    report = args.report or os.path.join(os.path.dirname(os.path.abspath(args.data)), "refresh", "reports",
                                         f"{date.today().isoformat()}.md")
    write_report(report, added, completed, skipped, camp_added, camp_skipped, errors, warnings, data, args.sources)
    print(f"[merge] añadidas {len(added)}, completadas {len(completed)}, sin cambios {len(skipped)}, "
          f"campañas nuevas {len(camp_added)}; errores {len(errors)}, avisos {len(warnings)}")
    print(f"[merge] resumen en {report}")
    if errors:
        print("[merge] ERRORES de validación: se conserva el JSON anterior sin cambios.")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    if args.dry_run:
        print("[merge] dry-run: no se escribe nada")
        return
    backup = args.data + ".bak"
    shutil.copyfile(args.data, backup)
    tmp = args.data + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, args.data)
    print(f"[merge] escrito {args.data} (copia previa en {backup})")


if __name__ == "__main__":
    main()
