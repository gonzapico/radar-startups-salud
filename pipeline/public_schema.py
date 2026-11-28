"""Esquema público del radar: las 16 columnas de la pestaña `radar` + la columna 17 `estado`.

La pestaña `radar` de la hoja de Google es la fuente de verdad. Este módulo convierte fichas del esquema
rico antiguo (startups-data.json) a filas públicas y ofrece utilidades comunes (slug, normalización).
Sin dato = celda vacía. Nada se infiere salvo lo que ya tenía fuente en la ficha rica.
"""
import re
import unicodedata

from common import normalize_name  # noqa: F401  (reexportado para los demás scripts)

COLUMNS = ["id", "nombre", "web", "pais", "especialidad", "tipo_producto", "fase", "madurez",
           "ronda_buscada", "capital_cerrado", "en_mercado", "ano_fundacion", "fundadores",
           "producto_sanitario_regulado", "fuentes", "notas_publicas", "estado"]
PUBLIC_COLUMNS = COLUMNS[:16]
ESTADO_ACTIVA = "activa"

SPREADSHEET_ID = "10Aop44Y2pqijrpD193l8WrIkT8IUKsq5RQ6NA-xsjcA"
SHEET_RADAR = "radar"
SHEET_CAMPANIAS = "radar_campanias"
CAMPANIA_COLUMNS = ["id", "nombre", "fecha", "ronda", "resumen", "digital", "enlace", "fuentes"]
ALLOWED_SHEETS = {SHEET_RADAR, SHEET_CAMPANIAS}

REG = re.compile(r"(marcad[oa]\s+CE|CE[- ]?(?:IVD|IVDR|MDR)?|FDA(?:\s*510\(k\)|\s*clearance|\s*approval|\s*aprob)?|510\(k\)|MDR|IVDR|DiGA|MHRA|Breakthrough Device)", re.IGNORECASE)


def slug(name):
    n = unicodedata.normalize("NFKD", name or "")
    n = "".join(ch for ch in n if not unicodedata.combining(ch)).lower()
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", n)).strip("-")


def empty_row():
    return {c: "" for c in COLUMNS} | {"estado": ESTADO_ACTIVA}


def _join(parts, sep=" | "):
    seen, out = set(), []
    for p in parts:
        p = (p or "").strip()
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return sep.join(out)


def to_public(s):
    """Ficha rica (startups-data.json) → fila pública (dict con COLUMNS)."""
    r = empty_row()
    r["id"] = slug(s["n"])
    r["nombre"] = s["n"].strip()
    r["web"] = (s.get("w") or "").strip()
    r["pais"] = ", ".join(x for x in [(s.get("ci") or "").strip(), (s.get("c") or "").strip()] if x)
    r["especialidad"] = ", ".join(x.strip() for x in s.get("s", []) if x.strip())
    if s.get("src") == "Referencia":
        r["madurez"] = (s.get("st") or "").strip()
    else:
        r["fase"] = (s.get("st") or "").strip()
    r["ronda_buscada"] = (s.get("f") or "").strip()
    fin = s.get("fin") or []
    r["capital_cerrado"] = " · ".join(
        " ".join(x for x in [(f.get("r") or "").strip(), (f.get("a") or "").strip()] if x)
        + (f" ({f['d']})" if f.get("d") else "") for f in fin if f.get("a") or f.get("r"))
    if s.get("mk") is True:
        r["en_mercado"] = "sí" + (f" · {s['mk_note']}" if s.get("mk_note") else "")
    elif s.get("mk") is False:
        r["en_mercado"] = "no" + (f" · {s['mk_note']}" if s.get("mk_note") else "")
    r["ano_fundacion"] = (s.get("y") or "").strip()
    fos = s.get("fos") or []
    if fos:
        r["fundadores"] = "; ".join(
            f["n"].strip() + (f" ({f['role'].strip()})" if f.get("role") else "") + (f" · {f['li']}" if f.get("li") else "")
            for f in fos if f.get("n"))
    else:
        r["fundadores"] = (s.get("fo") or "").strip()
    note = s.get("mk_note") or ""
    if s.get("mk") is True and REG.search(note):
        r["producto_sanitario_regulado"] = note.strip()
    srcs = [f"{s.get('src', '')} · {s.get('d', '')}".strip(" ·"), s.get("u", ""), s.get("y_src", "")]
    srcs += [f.get("src", "") for f in fos] + [f.get("src", "") for f in fin] + [s.get("mk_src", "")]
    r["fuentes"] = _join(srcs)
    notas = [(s.get("t") or "").strip()]
    if s.get("enr_notes"):
        notas.append("Nota: " + s["enr_notes"].strip())
    r["notas_publicas"] = _join(notas)
    return r


def campaign_to_public(c):
    return {"id": slug(c["n"]), "nombre": c["n"], "fecha": c.get("d", ""), "ronda": c.get("f", ""),
            "resumen": c.get("t", ""), "digital": "sí" if c.get("dg") else "", "enlace": c.get("u", ""),
            "fuentes": "Capital Cell" + (f" · {c['d']}" if c.get("d") else "")}


def row_to_list(r):
    return [r.get(c, "") for c in COLUMNS]


def list_to_row(values, header=None):
    header = header or COLUMNS
    r = empty_row()
    for i, col in enumerate(header):
        if col in r and i < len(values):
            r[col] = (values[i] or "").strip()
    if not r.get("estado"):
        r["estado"] = ESTADO_ACTIVA
    return r


def source_date(r):
    """Fecha ('5 Nov 2026', '2026-11-24' o '') extraída de la columna fuentes."""
    f = r.get("fuentes", "")
    m = re.search(r"(\d{1,2} [A-Z][a-z]{2} \d{4}|[A-Z][a-z]{2} \d{4}|\d{4}-\d{2}-\d{2})", f)
    return m.group(1) if m else ""


def source_name(r):
    """Primera fuente de la fila ('BioExpert', 'StartUp Health', 'Referencia', 'Sifted'...)."""
    f = (r.get("fuentes") or "").split("|")[0]
    return f.split("·")[0].strip()


_COERCIBLE = re.compile(r"^[\s'€£$]*[-+]?[\d.,]+\s*[€£$%]?\s*$|^\d{4}-\d{2}(-\d{2})?$|^\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?$|^\d{1,2}\s+[A-Za-z]{3,}(\s+\d{4})?$|^[=+@]")


def sheet_text(v):
    """Valor listo para update_values/append_values (USER_ENTERED): antepone un apóstrofo a lo que la hoja
    convertiría en número, moneda o fecha (p. ej. "€6,000,000", "2016", "5 nov"), para que quede como texto."""
    if isinstance(v, str) and v and _COERCIBLE.match(v):
        return "'" + v
    return v


def sheet_row(values):
    return [sheet_text(v) for v in values]
