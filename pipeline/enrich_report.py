#!/usr/bin/env python3
"""Informe consolidado del enriquecimiento a partir de startups-data.json (no de los lotes).

Uso: enrich_report.py startups-data.json -o refresh/enrich/REPORT-AAAA-MM-DD.md
Incluye cobertura por campo y por fuente, fichas sin identificar, notas con discrepancias o cambios
de estado (cierre, adquisición, insolvencia, cambio de nombre) y fichas sin ningún dato ampliado.
"""
import argparse
import json
import re
from collections import Counter
from datetime import date

DISC = re.compile(r"discrepan|difier|frente a|no coincide|no cuadra|contradic|dice .* y |vs\.?|según la fuente|otras fuentes", re.IGNORECASE)
STATUS = re.compile(r"liquidaci|insolven|concurso|redressement|cesó|cerr[oó]|wound up|adquirid|comprad|acquired|cambi[oó] de nombre|renombr|ahora es|pivot|redirige", re.IGNORECASE)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    with open(args.data, encoding="utf-8") as fh:
        data = json.load(fh)
    ss = data["startups"]
    total = len(ss)
    has = lambda s: s.get("w") or s.get("y") or s.get("fos") or s.get("fin") or s.get("mk") in (True, False)
    enriched = [s for s in ss if has(s)]
    reviewed = [s for s in ss if s.get("enr")]
    cov = {
        "web oficial": sum(1 for s in ss if s.get("w")),
        "año de fundación": sum(1 for s in ss if s.get("y")),
        "fundadores": sum(1 for s in ss if s.get("fos")),
        "fundadores con LinkedIn citado desde su web": sum(1 for s in ss if any(f.get("li") for f in s.get("fos", []))),
        "rondas cerradas documentadas": sum(1 for s in ss if s.get("fin")),
        "dato de producto en mercado": sum(1 for s in ss if s.get("mk") in (True, False)),
        "en mercado (true)": sum(1 for s in ss if s.get("mk") is True),
    }
    by_src = Counter(s["src"] for s in ss)
    enr_src = Counter(s["src"] for s in enriched)
    lines = [f"# Enriquecimiento · informe consolidado · {date.today().isoformat()}", "",
             f"Fichas: {total} · revisadas con fuentes: {len(reviewed)} · con al menos un dato ampliado: {len(enriched)}", ""]
    lines += ["| Campo | Fichas |", "|---|---|"] + [f"| {k} | {v} |" for k, v in cov.items()]
    lines += ["", "Por fuente (con datos ampliados / total): " + " · ".join(f"{k} {enr_src.get(k, 0)}/{v}" for k, v in by_src.items()), ""]
    pend = [s for s in ss if not has(s)]
    lines += [f"## Sin ningún dato ampliado ({len(pend)})", ""]
    for s in pend:
        lines.append(f"- **{s['n']}** ({s['src']}, {s.get('c') or 'sin país'}): {s.get('enr_notes') or 'pendiente de revisar'}")
    status = [s for s in ss if STATUS.search(s.get("enr_notes", ""))]
    lines += ["", f"## Cambios de estado detectados (cierre, adquisición, insolvencia, cambio de nombre) ({len(status)})", ""]
    for s in status:
        lines.append(f"- **{s['n']}**: {s['enr_notes']}")
    disc = [s for s in ss if DISC.search(s.get("enr_notes", "")) and s not in status]
    lines += ["", f"## Discrepancias entre fuentes anotadas en la ficha ({len(disc)})", ""]
    for s in disc:
        lines.append(f"- **{s['n']}**: {s['enr_notes']}")
    others = [s for s in ss if s.get("enr_notes") and s not in status and s not in disc and has(s)]
    lines += ["", f"## Otras notas ({len(others)})", ""]
    for s in others:
        lines.append(f"- **{s['n']}**: {s['enr_notes']}")
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"[enrich_report] {args.out}: {len(pend)} sin datos, {len(status)} cambios de estado, {len(disc)} con discrepancias")


if __name__ == "__main__":
    main()
