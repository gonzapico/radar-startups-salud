#!/usr/bin/env python3
"""Extrae startups de correos de BioExpert Network (heidi@capitalcell.net).

Entrada: JSON con una lista de mensajes [{"id","subject","date","from","body"}]
(body = texto plano del correo). Salida: JSON con candidatos en el formato del radar.

Formatos reconocidos:
  1. Asunto "Idea | Nombre" + bloque nuevo  "Country\n\nFrance\n\nSector\n\n..."
  2. Asunto "Idea | Nombre" + bloque antiguo "** Sector\n----\nDigital Health" (Round = ronda)
  3. Menciones "¿Pregunta? Check out Nombre (https://bioexpertnetwork.com/projects/slug/)"
Lo que no aparece en el correo queda en blanco. No se inventa nada.
"""
import argparse
import json
import re
import sys

from common import (clean_url, empty_record, fmt_date, guess_digital, strip_links)

NEW_FIELDS = re.compile(r"(?:^|\n)(Country|Sector|Stage|Funding)\n\n([^\n]+)\n")
OLD_FIELDS = re.compile(r"\*\* (Sector|Stage|Country|Round)\n-+\n([^\n]+)")
CHECKOUT = re.compile(
    r"([^\n]*?\?)\s*Check out ([^\n(]+?)\s*\((https://bioexpertnetwork\.com/projects/[^)\s]+)\)")
PROJECT_LINK = re.compile(r"https://bioexpertnetwork\.com/projects/[a-z0-9-]+/?[^)\s]*")
SEEKING = re.compile(r"is seeking ([€£$]?\s?[\d.,]+\s?[€£$]?(?:\s?[MK])?)", re.IGNORECASE)


def main_section(body):
    """Parte del correo que describe el proyecto principal (antes de 'otros proyectos')."""
    cut = re.split(r"\*\* Other Projects|What do you think\?|Kind regards", body, maxsplit=1)
    return cut[0]


def parse_message(msg):
    out = []
    subject = (msg.get("subject") or "").strip()
    body = msg.get("body") or ""
    date = fmt_date(msg.get("date", ""))
    mid = msg.get("id", "")

    m = re.match(r"^(.+?)\s*\|\s*(.+?)\s*$", subject)
    if m and "newsletter" not in subject.lower():
        pitch, name = m.group(1).strip(), m.group(2).strip()
        main = main_section(body)
        fields = {}
        for k, v in NEW_FIELDS.findall(main):
            fields.setdefault(k, v.strip())
        for k, v in OLD_FIELDS.findall(body):
            fields.setdefault("Funding" if k == "Round" else k, v.strip())
        if "Funding" not in fields:
            s = SEEKING.search(main)
            if s:
                fields["Funding"] = s.group(1).strip()
        links = PROJECT_LINK.findall(main) or PROJECT_LINK.findall(body)
        rec = empty_record("BioExpert")
        rec.update({
            "n": name,
            "c": fields.get("Country", ""),
            "s": [x.strip() for x in fields.get("Sector", "").split(",") if x.strip()],
            "st": fields.get("Stage", ""),
            "f": fields.get("Funding", ""),
            "t": pitch,
            "d": date,
            "u": clean_url(links[0]) if links else "",
        })
        rec["dg"] = guess_digital(rec["s"], pitch + " " + strip_links(main))
        rec["_msg"] = mid
        rec["_kind"] = "ficha"
        if rec["u"]:  # sin enlace a ficha no es una propuesta de proyecto
            out.append(rec)

    for question, name, url in CHECKOUT.findall(body):
        name = name.strip()
        if name.lower().startswith(("their", "the ", "our ")):
            continue
        rec = empty_record("BioExpert")
        q = strip_links(question).strip()
        q = q.split("\n")[-1].strip()
        rec.update({"n": name, "t": q, "d": date, "u": clean_url(url)})
        rec["dg"] = guess_digital([], q)
        rec["_msg"] = mid
        rec["_kind"] = "teaser"
        out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("messages", help="JSON con lista de mensajes (texto plano)")
    ap.add_argument("-o", "--out", default="-", help="salida (JSON), por defecto stdout")
    args = ap.parse_args()
    with open(args.messages, encoding="utf-8") as fh:
        msgs = json.load(fh)
    cands = []
    for msg in msgs:
        sender = (msg.get("from") or "").lower()
        if "heidi@capitalcell.net" not in sender and "bioexpert" not in sender:
            continue
        cands.extend(parse_message(msg))
    data = json.dumps(cands, ensure_ascii=False, indent=1)
    if args.out == "-":
        sys.stdout.write(data + "\n")
    else:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(data + "\n")
    print(f"[parse_bioexpert] {len(msgs)} correos -> {len(cands)} candidatos", file=sys.stderr)


if __name__ == "__main__":
    main()
