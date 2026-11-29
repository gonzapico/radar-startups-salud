#!/usr/bin/env python3
"""Aplica resultados de enriquecimiento (formato de refresh/enrich/BRIEF.md) a filas de la pestaña `radar`.

Uso: enrich_apply.py --sheet valores-radar.json --inputs refresh/enrich/out/batch-*.json
                     --out refresh/work/enrich-updates.json --report refresh/enrich/REPORT-AAAA-MM-DD.md

Solo rellena celdas VACÍAS y solo con datos que traigan su fuente (URL); añade las URLs de fuente a la columna
`fuentes` y las discrepancias a `notas_publicas` (prefijo "Nota:"). Nunca sobrescribe. Salida: lista de celdas
[{"range": "radar!C12", "value": ...}] para que la sesión las aplique con update_values.
"""
import argparse
import glob
import json
import re
import sys
from datetime import date
from urllib.parse import urlparse

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import normalize_name  # noqa: E402
from public_schema import COLUMNS, PUBLIC_COLUMNS, SHEET_RADAR, list_to_row, sheet_text, slug, to_public  # noqa: E402
from sheet_sync import col_letter  # noqa: E402

URL = re.compile(r"^https?://\S+$")


def host(u):
    try:
        h = urlparse(u).netloc.lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def clean_entry(e, row):
    """Aplica las reglas de fuente del brief y devuelve una ficha rica mínima con solo lo admitido."""
    rich = {"n": row["nombre"], "src": "", "d": "", "s": [], "c": "", "st": "", "f": "", "t": "", "u": ""}
    rejected = []
    w = (e.get("w") or "").strip()
    if w and URL.match(w) and URL.match(e.get("w_src", "") or ""):
        rich["w"] = w
    elif w:
        rejected.append("web sin fuente")
    official = host(rich.get("w") or row.get("web") or "")
    y = str(e.get("y") or "").strip()
    if y and re.match(r"^(19|20)\d{2}$", y) and URL.match(e.get("y_src", "") or ""):
        rich["y"], rich["y_src"] = y, e["y_src"]
    elif y:
        rejected.append("año sin fuente")
    fos = []
    for f in e.get("fos") or []:
        if not isinstance(f, dict) or not f.get("n") or not URL.match(f.get("src", "") or ""):
            rejected.append(f"fundador sin fuente: {f.get('n') if isinstance(f, dict) else f}")
            continue
        item = {"n": f["n"].strip(), "src": f["src"], "role": (f.get("role") or "").strip()}
        li, li_src = (f.get("li") or "").strip(), (f.get("li_src") or "").strip()
        if li and URL.match(li) and "linkedin.com" in host(li) and URL.match(li_src) and official and host(li_src).endswith(official):
            item["li"], item["li_src"] = li, li_src
        elif li:
            rejected.append(f"LinkedIn de {f['n']} no enlazado desde la web oficial")
        fos.append(item)
    rich["fos"] = fos
    fin = []
    for r in e.get("fin") or []:
        if isinstance(r, dict) and URL.match(r.get("src", "") or "") and (r.get("a") or r.get("r")):
            fin.append({k: str(r[k]).strip() for k in ("r", "a", "d", "src") if r.get(k)})
        elif isinstance(r, dict):
            rejected.append(f"ronda sin fuente: {r.get('a') or r.get('r')}")
    rich["fin"] = fin
    if e.get("mk") in (True, False) and URL.match(e.get("mk_src", "") or ""):
        rich["mk"], rich["mk_src"], rich["mk_note"] = e["mk"], e["mk_src"], (e.get("mk_note") or "").strip()
    elif e.get("mk") in (True, False):
        rejected.append("mercado sin fuente")
    rich["enr_notes"] = (e.get("notes") or "").strip()
    return rich, rejected


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--inputs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    sj = json.load(open(args.sheet, encoding="utf-8"))
    header = [h.strip() for h in (sj.get("header") or sj["values"][0])]
    body = sj["values"] if sj.get("header") else sj["values"][1:]
    rows = []
    for i, v in enumerate(body, start=2):
        r = list_to_row(v, header)
        if r["nombre"]:
            r["_row"] = i
            rows.append(r)
    by_key = {normalize_name(r["nombre"]): r for r in rows}
    by_id = {(r["id"] or slug(r["nombre"])): r for r in rows}
    items = []
    for pat in args.inputs:
        for path in sorted(glob.glob(pat)):
            d = json.load(open(path, encoding="utf-8"))
            items += d if isinstance(d, list) else d.get("results", [])
    updates, log = [], {"written": {}, "rejected": [], "unsure": [], "notfound": [], "unknown": []}
    for e in items:
        n = (e.get("n") or "").strip()
        row = by_id.get(slug(n)) or by_key.get(normalize_name(n))
        if row is None:
            log["unknown"].append(n)
            continue
        stamp = f"revisado {date.today().isoformat()}"
        if stamp not in row.get("fuentes", ""):
            row["fuentes"] = (row["fuentes"] + " | " + stamp).strip(" |")
            updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index('fuentes'))}{row['_row']}", "value": row["fuentes"]})
        if e.get("match") == "notfound":
            log["notfound"].append(n)
            nota = f"Nota: sin rastro en fuentes públicas (revisión {date.today().isoformat()})"
            if "sin rastro en fuentes públicas" not in row.get("notas_publicas", ""):
                row["notas_publicas"] = (row["notas_publicas"] + " | " + nota).strip(" |")
                updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index('notas_publicas'))}{row['_row']}", "value": row["notas_publicas"]})
            continue
        if e.get("match", "sure") != "sure":
            log["unsure"].append(f"{n}: {e.get('notes', '')}")
            if row["estado"] == "activa":
                row["estado"] = "dudosa: identidad sin confirmar"
                updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index('estado'))}{row['_row']}", "value": row["estado"]})
            if e.get("notes") and e["notes"][:60] not in row.get("notas_publicas", ""):
                row["notas_publicas"] = (row["notas_publicas"] + " | Nota: " + e["notes"].strip()).strip(" |")
                updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index('notas_publicas'))}{row['_row']}", "value": row["notas_publicas"]})
            continue
        rich, rejected = clean_entry(e, row)
        log["rejected"] += [f"{n}: {x}" for x in rejected]
        pub = to_public(rich)
        written = []
        for col in ("web", "ano_fundacion", "fundadores", "capital_cerrado", "en_mercado", "producto_sanitario_regulado"):
            if not row.get(col) and pub.get(col):
                row[col] = pub[col]
                updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index(col))}{row['_row']}", "value": pub[col]})
                written.append(col)
        new_urls = [u for u in pub["fuentes"].split(" | ") if u.startswith("http") and u not in row.get("fuentes", "")]
        if new_urls and (written or not re.search(r"https?://", row.get("fuentes", ""))):
            row["fuentes"] = (row["fuentes"] + " | " + " | ".join(new_urls)).strip(" |")
            updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index('fuentes'))}{row['_row']}", "value": row["fuentes"]})
        if rich.get("enr_notes") and rich["enr_notes"][:60] not in row.get("notas_publicas", ""):
            row["notas_publicas"] = (row["notas_publicas"] + " | Nota: " + rich["enr_notes"]).strip(" |")
            updates.append({"range": f"{SHEET_RADAR}!{col_letter(COLUMNS.index('notas_publicas'))}{row['_row']}", "value": row["notas_publicas"]})
            written.append("notas")
        if written:
            log["written"][n] = written
    last = {}
    for u in updates:
        last[u["range"]] = u
    updates = list(last.values())
    for u in updates:
        u["value"] = sheet_text(u["value"])
    json.dump({"updates": updates}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lines = [f"# Enriquecimiento · {date.today().isoformat()}", "", f"Entradas: {len(items)} · fichas con celdas nuevas: {len(log['written'])} · celdas: {len(updates)}", "",
             "## Fichas completadas", ""] + [f"- {k}: {', '.join(v)}" for k, v in log["written"].items()]
    lines += ["", f"## Datos descartados por falta de fuente ({len(log['rejected'])})", ""] + ([f"- {x}" for x in log["rejected"]] or ["- Ninguno"])
    lines += ["", f"## Identificación dudosa ({len(log['unsure'])})", ""] + ([f"- {x}" for x in log["unsure"]] or ["- Ninguna"])
    lines += ["", f"## No encontradas ({len(log['notfound'])})", "", ", ".join(log["notfound"]) or "- Ninguna"]
    lines += ["", f"## Nombres no reconocidos en la hoja ({len(log['unknown'])})", "", ", ".join(log["unknown"]) or "- Ninguno"]
    open(args.report, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"[enrich_apply] {len(items)} entradas · {len(log['written'])} fichas · {len(updates)} celdas · descartes {len(log['rejected'])} · dudosas {len(log['unsure'])} · no encontradas {len(log['notfound'])}")


if __name__ == "__main__":
    main()
