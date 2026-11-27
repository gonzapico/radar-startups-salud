#!/usr/bin/env python3
"""Aplica las fusiones aprobadas (refresh/dedupe-groups.json) al JSON rico y marca las dudosas.

Uso: dedupe.py --data startups-data.json --groups refresh/dedupe-groups.json [--out fichas.json] [--report x.md]
Por defecto es un ensayo (no escribe nada salvo el informe). Con --out escribe el resultado en otro archivo.

Reglas: se conserva la ficha `keep`; de `merge` se heredan los campos vacíos (y las fuentes); el nombre fundido
queda como alias en `alias[]` y en las notas; nunca se sobrescribe un dato existente. Las `dudosas` no se tocan:
solo reciben `estado` = "dudosa: posible duplicado de <id>". Los pares `no_fusionar` se dejan intactos.
"""
import argparse
import json
import sys
from collections import Counter

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from public_schema import slug  # noqa: E402

FILL = ["c", "ci", "s", "st", "f", "t", "d", "y", "y_src", "u", "w", "fos", "fo", "fin", "mk", "mk_src", "mk_note", "enr", "enr_src", "enr_notes"]


def merge_into(keep, merge):
    filled = []
    for k in FILL:
        cur, new = keep.get(k), merge.get(k)
        if cur in ("", [], None) and new not in ("", [], None):
            keep[k] = new
            filled.append(k)
        elif k == "fin" and cur and new:
            have = {(x.get("a"), x.get("d")) for x in cur}
            extra = [x for x in new if (x.get("a"), x.get("d")) not in have]
            if extra:
                keep["fin"] = cur + extra
                filled.append("fin+")
        elif k == "enr_src" and cur and new:
            keep["enr_src"] = sorted(set(cur) | set(new))
    if merge.get("dg") and not keep.get("dg"):
        keep["dg"] = True
    keep.setdefault("alias", [])
    if merge["n"] not in keep["alias"]:
        keep["alias"].append(merge["n"])
    # fecha más antigua y más reciente de aparición
    keep.setdefault("fechas", [])
    for d in (keep.get("d"), merge.get("d")):
        if d and d not in keep["fechas"]:
            keep["fechas"].append(d)
    return filled


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--groups", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--report", default=None)
    args = ap.parse_args()
    data = json.load(open(args.data, encoding="utf-8"))
    groups = json.load(open(args.groups, encoding="utf-8"))
    startups = data["startups"]
    by_name = {s["n"]: s for s in startups}
    before = Counter(s["src"] for s in startups)
    log = {"fusiones": [], "dudosas": [], "errores": []}
    removed = set()
    for g in groups["fusiones"]:
        keep, merge = by_name.get(g["keep"]), by_name.get(g["merge"])
        if keep is None or merge is None:
            log["errores"].append(f"no encontrado: {g}")
            continue
        filled = merge_into(keep, merge)
        removed.add(g["merge"])
        log["fusiones"].append((g["keep"], g["merge"], g["motivo"], filled))
    for g in groups["dudosas"]:
        f, p = by_name.get(g["ficha"]), by_name.get(g["posible"])
        if f is None or p is None:
            log["errores"].append(f"no encontrado: {g}")
            continue
        f["estado"] = f"dudosa: posible duplicado de {slug(p['n'])} ({g['motivo']})"
        log["dudosas"].append((g["ficha"], g["posible"], g["motivo"]))
    for g in groups["no_fusionar"]:
        for n in (g["a"], g["b"]):
            if n in by_name and not by_name[n].get("estado"):
                by_name[n]["estado"] = "activa"
    data["startups"] = [s for s in startups if s["n"] not in removed]
    after = Counter(s["src"] for s in data["startups"])
    data["total_startups"] = len(data["startups"])
    lines = [f"# Dedupe · {len(log['fusiones'])} fusiones, {len(log['dudosas'])} dudosas, {len(log['errores'])} errores", "",
             "Antes: " + ", ".join(f"{k} {v}" for k, v in before.items()) + f" (total {sum(before.values())})",
             "Después: " + ", ".join(f"{k} {v}" for k, v in after.items()) + f" (total {sum(after.values())})", "",
             "## Fusiones (se conserva → se funde · motivo · campos heredados)", ""]
    lines += [f"- {k} ← {m} · {mo} · {', '.join(f) or 'nada que heredar'}" for k, m, mo, f in log["fusiones"]]
    lines += ["", "## Dudosas (fila conservada, marcada; posible duplicado de)", ""]
    lines += [f"- {a} → {b} · {mo}" for a, b, mo in log["dudosas"]]
    lines += ["", "## No fusionadas (enlace erróneo del boletín, empresas distintas)", ""]
    lines += [f"- {g['a']} / {g['b']} · {g['motivo']}" for g in groups["no_fusionar"]]
    if log["errores"]:
        lines += ["", "## Errores", ""] + [f"- {e}" for e in log["errores"]]
    if args.report:
        open(args.report, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines[:4]))
    if log["errores"]:
        print("ERRORES:", log["errores"])
        sys.exit(1)
    if args.out:
        json.dump(data, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[dedupe] escrito {args.out}")


if __name__ == "__main__":
    main()
