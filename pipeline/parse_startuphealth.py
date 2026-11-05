#!/usr/bin/env python3
"""Extrae nombres de empresas de los boletines de StartUp Health (info@startuphealth.com).

Heurística: frases que empiezan por un nombre propio seguido de un verbo
("X is/are/has/shows/brings/uses...") en el cuerpo en texto plano. Se aplican
filtros de ruido (pipeline/noise.txt: personas, temas, países, secciones).
Los candidatos llevan la frase completa en "t" y deben revisarse antes de
fusionarlos: la heurística puede dejar ruido residual.

Entrada: JSON con lista de mensajes [{"id","subject","date","from","body"}].
Salida: JSON con candidatos en formato del radar (src = "StartUp Health").
"""
import argparse
import json
import os
import re
import sys

from common import empty_record, fmt_date, guess_digital, normalize_name, strip_links

VERBS = (
    "is|are|has|have|was|were|shows|brings|uses|helps|provides|offers|empowers|raises|raised|"
    "closes|closed|tackles|unlocks|delivers|builds|makes|enables|supports|combines|leverages|"
    "develops|creates|launches|launched|announces|announced|partners|secures|secured|expands|"
    "aims|transforms|turns|pushes|gives|lets|puts|connects|reduces|improves|detects|treats|"
    "predicts|prevents|serves|wants|works|grows|lands|wins|won|joins|joined|adds|opens|"
    "sees|needs|seeks|pioneers|powers|accelerates|automates|simplifies|streamlines|"
    "revolutionizes|reimagines|redefines|designs|trains|monitors|measures|screens|identifies|"
    "unveils|introduces|debuts|rolls|kicks|teams|selected|named|recognized|featured"
)
TOKEN = r"[A-Z0-9][A-Za-z0-9.&'’+\-]*"
NAME_VERB = re.compile(
    rf"^((?:{TOKEN})(?:\s+(?:{TOKEN}|of|for|and|de|&)){{0,4}})\s+(?i:{VERBS})\b")
LOWER_START = re.compile(r"^(?:[a-z]|\W)")
PERSON_HINT = re.compile(r"\b(CEO|CTO|CMO|COO|founder|co-founder|cofounder|Dr\.|MD|PhD|president|chairman|chief)\b", re.IGNORECASE)


def load_noise(path):
    noise = set()
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    noise.add(normalize_name(line))
    return noise


def is_noise(key, noise):
    """Ruido si el nombre normalizado está en la lista o contiene un término de ruido largo."""
    if key in noise:
        return True
    padded = f" {key} "
    return any(len(term) > 5 and f" {term} " in padded for term in noise)


def candidates_from_body(body, noise):
    text = strip_links(body)
    seen = set()
    out = []
    for raw in text.split("\n"):
        line = raw.strip().lstrip("»*- ").strip()
        if not line or LOWER_START.match(line) or len(line) < 25:
            continue
        if line.startswith("**") or line.endswith(":"):
            continue
        m = NAME_VERB.match(line)
        if not m:
            continue
        name = m.group(1).strip()
        key = normalize_name(name)
        if not key or key in seen or is_noise(key, noise):
            continue
        if re.match(r"^(Today|Yesterday|Tomorrow|This|Last|Next)\b", name, re.IGNORECASE):
            continue
        # Posible persona: "Nombre Apellido is the CEO..." o solo dos palabras con pista de cargo
        if PERSON_HINT.search(line[:160]) and len(name.split()) <= 3 and not re.search(r"[A-Z]{2}|\d|\.", name):
            continue
        # Frases de sección del boletín
        if re.match(r"^(The|A|An|In|On|At|For|From|With|As|If|Our|Your|Their)\b", name):
            continue
        seen.add(key)
        sentence = re.split(r"(?<=[.!?])\s", line)[0].strip()
        out.append((name, sentence))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("messages")
    ap.add_argument("-o", "--out", default="-")
    ap.add_argument("--noise", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "noise.txt"))
    args = ap.parse_args()
    noise = load_noise(args.noise)
    with open(args.messages, encoding="utf-8") as fh:
        msgs = json.load(fh)
    out = []
    for msg in msgs:
        if "startuphealth.com" not in (msg.get("from") or ""):
            continue
        date = fmt_date(msg.get("date", ""))
        for name, sentence in candidates_from_body(msg.get("body") or "", noise):
            rec = empty_record("StartUp Health")
            rec.update({"n": name, "t": sentence, "d": date})
            rec["dg"] = guess_digital([], sentence)
            rec["_msg"] = msg.get("id", "")
            rec["_kind"] = "mencion"
            out.append(rec)
    data = json.dumps(out, ensure_ascii=False, indent=1)
    if args.out == "-":
        sys.stdout.write(data + "\n")
    else:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(data + "\n")
    print(f"[parse_startuphealth] {len(msgs)} correos -> {len(out)} candidatos (revisar ruido)", file=sys.stderr)


if __name__ == "__main__":
    main()
