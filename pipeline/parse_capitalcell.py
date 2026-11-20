#!/usr/bin/env python3
"""Extrae campañas de Capital Cell (*@capitalcell.net) con asunto
"Nueva oportunidad de inversión en X" para la sección campanias_capital_cell.

Entrada: JSON con lista de mensajes [{"id","subject","date","from","body"}].
Salida: JSON con campañas {n, d, f, t, dg, u}. Sin dato = campo en blanco.
"""
import argparse
import json
import re
import sys

from common import fmt_date, guess_digital, strip_links

SUBJECT = re.compile(
    r"(?:nueva oportunidad de inversi[oó]n en|oportunidad de inversi[oó]n(?: exclusiva)? en|nueva ronda(?: de)?)\s+"
    r"(.+?)\s*(?:/.*)?$", re.IGNORECASE)
OBJETIVO = re.compile(r"\*\s*Objetivo:\s*([^\n]+)")
MINIMO = re.compile(r"\*\s*Inversi[oó]n m[ií]nima:\s*([^\n]+)")
CAMPAIGN_URL = re.compile(r"https://capitalcell\.com/(?:en/)?campaign/[a-z0-9-]+/?")


def parse_message(msg):
    subject = strip_links(msg.get("subject") or "").strip()
    subject = re.sub(r"^[^\w]+", "", subject)  # quita emojis iniciales
    m = SUBJECT.search(subject)
    if not m:
        return None
    body = msg.get("body") or ""
    name = m.group(1).strip()
    text = strip_links(body)
    # primer párrafo tras el saludo
    pitch = ""
    mm = re.search(r"(?:Hola [^\n]*|Estimad[oa]s [^\n]*),\s*\n+([^\n]+)", text)
    if mm:
        first = mm.group(1).strip()
        pitch = re.split(r"(?<=[.!?])\s", first)[0].strip()
    f = ""
    o = OBJETIVO.search(body)
    if o:
        f = "Objetivo " + o.group(1).strip()
        mn = MINIMO.search(body)
        if mn:
            f += ", mínimo " + mn.group(1).strip()
    url = CAMPAIGN_URL.search(body)
    return {
        "n": name,
        "d": fmt_date(msg.get("date", "")),
        "f": f,
        "t": pitch,
        "dg": guess_digital([], pitch + " " + text[:1500]),
        "u": url.group(0) if url else "",
        "_msg": msg.get("id", ""),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("messages")
    ap.add_argument("-o", "--out", default="-")
    args = ap.parse_args()
    with open(args.messages, encoding="utf-8") as fh:
        msgs = json.load(fh)
    out = []
    for msg in msgs:
        if "capitalcell.net" not in (msg.get("from") or ""):
            continue
        rec = parse_message(msg)
        if rec:
            out.append(rec)
    data = json.dumps(out, ensure_ascii=False, indent=1)
    if args.out == "-":
        sys.stdout.write(data + "\n")
    else:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(data + "\n")
    print(f"[parse_capitalcell] {len(msgs)} correos -> {len(out)} campañas", file=sys.stderr)


if __name__ == "__main__":
    main()
