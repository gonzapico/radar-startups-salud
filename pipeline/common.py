"""Utilidades compartidas del pipeline del radar de startups."""
import re
import unicodedata
from datetime import datetime, timezone

MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_ES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
             "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}


def fmt_date(value):
    """Convierte una fecha ISO (2026-11-05T16:27:28Z) al formato del JSON: '5 Nov 2026'."""
    if not value:
        return ""
    v = value.strip()
    if re.match(r"^\d{1,2} [A-Z][a-z]{2} \d{4}$", v):
        return v
    try:
        dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return v
    return f"{dt.day} {MONTHS_EN[dt.month - 1]} {dt.year}"


def parse_date(value):
    """Devuelve datetime (UTC) a partir de '5 Nov 2026' o '5 nov' (sin año -> None)."""
    if not value:
        return None
    m = re.match(r"^(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{4})$", value.strip())
    if not m:
        return None
    day, mon, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
    month = MONTHS_ES.get(mon) or (MONTHS_EN.index(mon.title()) + 1 if mon.title() in MONTHS_EN else None)
    if not month:
        return None
    return datetime(year, month, day, tzinfo=timezone.utc)


def normalize_name(name):
    """Clave de deduplicación: minúsculas, sin acentos, sin símbolos ni sufijos legales."""
    n = unicodedata.normalize("NFKD", name or "")
    n = "".join(ch for ch in n if not unicodedata.combining(ch))
    n = n.lower()
    n = re.sub(r"[^a-z0-9]+", " ", n).strip()
    n = re.sub(r"\b(s ?l|s ?a|sas|gmbh|ltd|b ?v|srl|inc|ab|p ?c|lda|sl|sa)\b$", "", n).strip()
    return n


def slug_of(url):
    m = re.search(r"bioexpertnetwork\.com/projects/([a-z0-9-]+)", url or "")
    return m.group(1) if m else ""


def clean_url(url):
    """Quita parámetros utm y normaliza la barra final de enlaces a fichas BioExpert."""
    s = slug_of(url)
    if s:
        return f"https://bioexpertnetwork.com/projects/{s}/"
    return re.sub(r"[?&]utm_[^&\s]+", "", url or "").rstrip("?&")


DIGITAL_SECTORS = {"digital health", "artificial intelligence", "artifical intelligence", "ai",
                   "medical imaging", "robotics", "software", "data"}
DIGITAL_WORDS = re.compile(
    r"\b(ai|artificial intelligence|machine learning|deep learning|algorithm|digital|app|"
    r"software|platform|virtual reality|vr|mixed reality|augmented reality|wearable|"
    r"telemedicine|telehealth|remote monitoring|3d|computer vision|smartphone|sensor data|"
    r"inteligencia artificial|digital|algoritmo|plataforma|wearables?|gemelos? digital)\b",
    re.IGNORECASE)


def guess_digital(sectors, text):
    """Heurística dg: true si hay sector digital/IA o vocabulario digital en el pitch."""
    for s in sectors or []:
        if s.strip().lower() in DIGITAL_SECTORS:
            return True
    return bool(DIGITAL_WORDS.search(text or ""))


def strip_links(text):
    """Elimina enlaces '(https://...)' y URLs sueltas de un texto plano de correo."""
    t = re.sub(r"\s*\((?:https?://|mailto:)[^)]*\)", "", text or "")
    t = re.sub(r"\s*\[\s*https?://[^\]]*\]", "", t)
    t = re.sub(r"https?://\S+", "", t)
    return t


def empty_record(src):
    return {"n": "", "c": "", "s": [], "st": "", "f": "", "t": "", "d": "",
            "dg": False, "y": "", "fo": "", "u": "", "src": src}
