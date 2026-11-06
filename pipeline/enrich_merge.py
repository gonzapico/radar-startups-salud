#!/usr/bin/env python3
"""Fusiona resultados de enriquecimiento (Tarea 2) en startups-data.json, exigiendo fuente en cada dato.

Uso: enrich_merge.py --data startups-data.json --inputs refresh/enrich/out/*.json
                     [--report refresh/enrich/REPORT-AAAA-MM-DD.md] [--dry-run]

Formato de cada entrada de entrada (una por startup; ver refresh/enrich/BRIEF.md):
  n        nombre EXACTO tal como aparece en startups-data.json
  match    "sure" | "unsure" | "notfound"   (solo "sure" escribe datos)
  w, w_src                 web oficial y fuente que la confirma
  y, y_src                 año de fundación (4 dígitos) y fuente
  fos      [{n, role, src, li, li_src}]   fundadores; li solo si li_src es una página de la web oficial (w)
  fin      [{r, a, d, src}]  rondas cerradas: ronda, importe, fecha (AAAA o AAAA-MM), fuente
  mk, mk_src, mk_note      producto sanitario en mercado (true/false) y fuente
  notes    discrepancias entre fuentes o dudas (texto)
  fuentes  [urls consultadas]

Reglas: un dato sin su *_src (URL http/https) se descarta y se anota en el informe. Un LinkedIn cuyo
li_src no pertenezca al dominio de la web oficial se descarta (se conserva el nombre del fundador).
Nunca se sobrescribe un valor ya existente distinto; si difiere, se anota como discrepancia.
Solo se escribe el JSON si pasa validate.py.
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import date
from urllib.parse import urlparse

from common import normalize_name
from validate import validate

URL = re.compile(r"^https?://\S+$")


def is_url(u):
    return isinstance(u, str) and bool(URL.match(u.strip()))


def host(u):
    try:
        h = urlparse(u).netloc.lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def load_inputs(patterns):
    items = []
    for pat in patterns:
        for path in sorted(glob.glob(pat)):
            with open(path, encoding="utf-8") as fh:
                try:
                    data = json.load(fh)
                except json.JSONDecodeError as exc:
                    print(f"AVISO: {path} no es JSON válido ({exc}); se ignora")
                    continue
            if isinstance(data, dict) and "results" in data:
                data = data["results"]
            if not isinstance(data, list):
                print(f"AVISO: {path} no contiene una lista; se ignora")
                continue
            for it in data:
                if isinstance(it, dict):
                    it["_file"] = os.path.basename(path)
                    items.append(it)
    return items


def apply(entry, rec, log):
    """Aplica un resultado a la ficha. Devuelve lista de campos escritos."""
    written = []
    name = rec["n"]
    official_host = ""

    def disc(msg):
        log["disc"].append(f"{name}: {msg}")

    def rejected(msg):
        log["rejected"].append(f"{name}: {msg}")

    # Web oficial
    w = (entry.get("w") or "").strip()
    if w:
        if is_url(w) and is_url(entry.get("w_src", "")):
            if rec.get("w") and rec["w"] != w:
                disc(f"web distinta: tenía {rec['w']}, nueva {w} ({entry['w_src']})")
            elif not rec.get("w"):
                rec["w"] = w
                written.append("w")
            official_host = host(rec.get("w") or w)
        else:
            rejected(f"web '{w}' sin fuente válida")
    elif rec.get("w"):
        official_host = host(rec["w"])

    # Año
    y = str(entry.get("y") or "").strip()
    if y:
        if re.match(r"^(19|20)\d{2}$", y) and is_url(entry.get("y_src", "")):
            if rec.get("y") and rec["y"] != y:
                disc(f"año distinto: tenía {rec['y']}, fuente nueva dice {y} ({entry['y_src']})")
            elif not rec.get("y"):
                rec["y"] = y
                rec["y_src"] = entry["y_src"].strip()
                written.append("y")
        else:
            rejected(f"año '{y}' no válido o sin fuente")

    # Fundadores
    fos_in = entry.get("fos") or []
    fos_ok = []
    for f in fos_in:
        if not isinstance(f, dict) or not (f.get("n") or "").strip():
            continue
        if not is_url(f.get("src", "")):
            rejected(f"fundador '{f.get('n')}' sin fuente")
            continue
        item = {"n": f["n"].strip(), "src": f["src"].strip()}
        if f.get("role"):
            item["role"] = str(f["role"]).strip()
        li, li_src = (f.get("li") or "").strip(), (f.get("li_src") or "").strip()
        if li:
            if is_url(li) and "linkedin.com" in host(li) and is_url(li_src) and official_host and host(li_src).endswith(official_host):
                item["li"] = li
                item["li_src"] = li_src
            else:
                rejected(f"LinkedIn de '{f['n']}' descartado: no consta en la web oficial ({li_src or 'sin li_src'})")
        fos_ok.append(item)
    if fos_ok:
        if rec.get("fos"):
            old = {normalize_name(x["n"]) for x in rec["fos"]}
            new = {normalize_name(x["n"]) for x in fos_ok}
            if old != new:
                disc(f"fundadores distintos: tenía {sorted(old)}, nuevo {sorted(new)}")
        else:
            rec["fos"] = fos_ok
            rec["fo"] = ", ".join(x["n"] for x in fos_ok)
            written.append("fo")

    # Financiación cerrada
    fin_in = entry.get("fin") or []
    fin_ok = []
    for r in fin_in:
        if not isinstance(r, dict):
            continue
        if not is_url(r.get("src", "")):
            rejected(f"ronda '{r.get('a') or r.get('r')}' sin fuente")
            continue
        item = {k: str(r[k]).strip() for k in ("r", "a", "d") if r.get(k)}
        if not item.get("a") and not item.get("r"):
            continue
        item["src"] = r["src"].strip()
        fin_ok.append(item)
    if fin_ok:
        if rec.get("fin"):
            have = {(x.get("a"), x.get("d")) for x in rec["fin"]}
            add = [x for x in fin_ok if (x.get("a"), x.get("d")) not in have]
            if add:
                rec["fin"].extend(add)
                written.append("fin+")
        else:
            rec["fin"] = fin_ok
            written.append("fin")

    # Producto en mercado
    mk = entry.get("mk")
    if mk in (True, False):
        if is_url(entry.get("mk_src", "")):
            if rec.get("mk") in (True, False) and rec["mk"] != mk:
                disc(f"mercado: tenía {rec['mk']}, fuente nueva dice {mk} ({entry['mk_src']})")
            elif rec.get("mk") not in (True, False):
                rec["mk"] = mk
                rec["mk_src"] = entry["mk_src"].strip()
                if entry.get("mk_note"):
                    rec["mk_note"] = str(entry["mk_note"]).strip()
                written.append("mk")
        else:
            rejected("producto en mercado sin fuente")

    notes = (entry.get("notes") or "").strip()
    pending = "pendientes de contrastar."
    if rec.get("src") == "Referencia" and pending in rec.get("enr_notes", ""):
        # la ficha de referencia ya se ha contrastado con fuentes: retirar el aviso
        rec["enr_notes"] = rec["enr_notes"].replace("Datos de la web de referencia de Gon (Perplexity, abril 2026), " + pending,
                                                    "Ficha de la web de referencia (Perplexity, abril 2026) contrastada con fuentes.").strip()
    if notes:
        rec["enr_notes"] = (rec.get("enr_notes", "") + " " + notes).strip()
        if re.search(r"discrepan|difier|contradic|conflict", notes, re.IGNORECASE):
            disc(notes)
    srcs = [s.strip() for s in (entry.get("fuentes") or []) if is_url(s)]
    if written or srcs:
        rec["enr"] = date.today().isoformat()
        rec["enr_src"] = sorted(set((rec.get("enr_src") or []) + srcs))
    return written


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--inputs", nargs="+", required=True, help="archivos o patrones glob")
    ap.add_argument("--report", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    with open(args.data, encoding="utf-8") as fh:
        data = json.load(fh)
    by_name = {normalize_name(s["n"]): s for s in data["startups"]}
    exact = {s["n"]: s for s in data["startups"]}
    items = load_inputs(args.inputs)
    log = {"disc": [], "rejected": [], "unsure": [], "notfound": [], "unknown": [], "written": {}}
    seen = set()
    for it in items:
        n = (it.get("n") or "").strip()
        rec = exact.get(n) or by_name.get(normalize_name(n))
        if rec is None:
            log["unknown"].append(f"{n} ({it.get('_file')})")
            continue
        key = normalize_name(rec["n"])
        if key in seen:
            log["disc"].append(f"{rec['n']}: aparece en más de un lote ({it.get('_file')})")
        seen.add(key)
        m = it.get("match", "sure")
        if m == "notfound":
            log["notfound"].append(rec["n"])
            rec["enr"] = date.today().isoformat()
            if it.get("notes"):
                rec["enr_notes"] = str(it["notes"]).strip()
            continue
        if m != "sure":
            log["unsure"].append(f"{rec['n']}: {it.get('notes', '')}".strip())
            continue
        written = apply(it, rec, log)
        if written:
            log["written"][rec["n"]] = written

    errors, warnings = validate(data)
    total = len(data["startups"])
    enriched = sum(1 for s in data["startups"] if s.get("enr"))
    stats = {
        "w": sum(1 for s in data["startups"] if s.get("w")),
        "y": sum(1 for s in data["startups"] if s.get("y")),
        "fo": sum(1 for s in data["startups"] if s.get("fo")),
        "li": sum(1 for s in data["startups"] if any(f.get("li") for f in s.get("fos", []))),
        "fin": sum(1 for s in data["startups"] if s.get("fin")),
        "mk": sum(1 for s in data["startups"] if s.get("mk") in (True, False)),
    }
    report = args.report or os.path.join(os.path.dirname(os.path.abspath(args.data)), "refresh", "enrich", f"REPORT-{date.today().isoformat()}.md")
    lines = [f"# Enriquecimiento · {date.today().isoformat()}", "",
             f"Entradas procesadas: {len(items)} · fichas con datos escritos en esta pasada: {len(log['written'])}",
             f"Cobertura total: {enriched}/{total} fichas revisadas · web {stats['w']} · año {stats['y']} · fundadores {stats['fo']} "
             f"(con LinkedIn citado desde su web {stats['li']}) · rondas cerradas {stats['fin']} · producto en mercado {stats['mk']}", ""]
    lines += [f"## Discrepancias entre fuentes ({len(log['disc'])})", ""] + ([f"- {x}" for x in log["disc"]] or ["- Ninguna"])
    lines += ["", f"## Datos descartados por falta de fuente ({len(log['rejected'])})", ""] + ([f"- {x}" for x in log["rejected"]] or ["- Ninguno"])
    lines += ["", f"## Identificación dudosa, sin datos escritos ({len(log['unsure'])})", ""] + ([f"- {x}" for x in log["unsure"]] or ["- Ninguna"])
    lines += ["", f"## No encontradas ({len(log['notfound'])})", ""] + ([f"- {x}" for x in log["notfound"]] or ["- Ninguna"])
    lines += ["", f"## Nombres no reconocidos en el JSON ({len(log['unknown'])})", ""] + ([f"- {x}" for x in log["unknown"]] or ["- Ninguno"])
    lines += ["", "## Validación", "", f"- Errores: {len(errors)}"] + [f"  - {e}" for e in errors] + [f"- Avisos: {len(warnings)}"]
    os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
    with open(report, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"[enrich_merge] {len(items)} entradas · escritas {len(log['written'])} · dudosas {len(log['unsure'])} · "
          f"no encontradas {len(log['notfound'])} · descartes {len(log['rejected'])} · discrepancias {len(log['disc'])} · "
          f"desconocidas {len(log['unknown'])}")
    print(f"[enrich_merge] informe en {report}")
    if errors:
        print("[enrich_merge] ERRORES de validación: no se escribe el JSON")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    if args.dry_run:
        print("[enrich_merge] dry-run: no se escribe nada")
        return
    tmp = args.data + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, args.data)
    print(f"[enrich_merge] escrito {args.data}")


if __name__ == "__main__":
    main()
