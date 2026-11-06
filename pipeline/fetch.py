#!/usr/bin/env python3
"""Descarga una página web (vía el proxy del entorno) y la muestra como texto legible.

Uso:
  fetch.py URL                    texto de la página (máx. 12.000 caracteres)
  fetch.py URL --max 30000        más texto
  fetch.py URL --links            además, lista de enlaces "texto -> url"
  fetch.py URL --links linkedin   solo enlaces cuya URL contenga "linkedin"
  fetch.py URL --raw              HTML sin procesar

Pensado para el enriquecimiento: abrir la web oficial de una startup, su página de equipo
(para ver si enlaza perfiles de LinkedIn) y la ficha de BioExpert/Capital Cell.
"""
import argparse
import html
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                                               "Accept-Language": "en,es;q=0.8,fr;q=0.6"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        charset = r.headers.get_content_charset() or "utf-8"
        data = r.read(3_000_000)
        return r.geturl(), data.decode(charset, errors="replace")


def to_text(doc):
    doc = re.sub(r"(?is)<(script|style|noscript|svg|template|iframe)\b.*?</\1>", " ", doc)
    doc = re.sub(r"(?is)<!--.*?-->", " ", doc)
    doc = re.sub(r"(?i)<br\s*/?>", "\n", doc)
    doc = re.sub(r"(?i)</(p|div|li|tr|h[1-6]|section|article|header|footer|blockquote|dd|dt|figcaption|td|th)\s*>", "\n", doc)
    doc = re.sub(r"(?i)<(li)\b[^>]*>", "• ", doc)
    doc = re.sub(r"(?s)<[^>]+>", " ", doc)
    doc = html.unescape(doc)
    doc = re.sub(r"[ \t\r\f\v]+", " ", doc)
    doc = re.sub(r"\n\s*\n+", "\n", doc)
    return "\n".join(line.strip() for line in doc.split("\n") if line.strip())


def links(doc, base, flt=None):
    out = []
    seen = set()
    for m in re.finditer(r'(?is)<a\b[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', doc):
        href = html.unescape(m.group(1).strip())
        if href.startswith(("javascript:", "#", "mailto:", "tel:")):
            continue
        url = urllib.parse.urljoin(base, href)
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", " ", m.group(2)))).strip()
        if flt and flt.lower() not in url.lower():
            continue
        if url in seen:
            continue
        seen.add(url)
        out.append((text[:80], url))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--max", type=int, default=12000)
    ap.add_argument("--links", nargs="?", const="", default=None)
    ap.add_argument("--raw", action="store_true")
    args = ap.parse_args()
    url = args.url if re.match(r"^https?://", args.url) else "https://" + args.url
    try:
        final, doc = get(url)
    except urllib.error.HTTPError as exc:
        print(f"ERROR HTTP {exc.code} al abrir {url}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR al abrir {url}: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"URL final: {final}")
    if args.raw:
        print(doc[: args.max])
        return
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", doc)
    if title:
        print("Título:", re.sub(r"\s+", " ", html.unescape(title.group(1))).strip())
    text = to_text(doc)
    print(text[: args.max])
    if len(text) > args.max:
        print(f"\n[... {len(text) - args.max} caracteres más; usa --max para ver más]")
    if args.links is not None:
        print("\nEnlaces" + (f" (filtro: {args.links})" if args.links else "") + ":")
        for text_, u in links(doc, final, args.links or None)[:200]:
            print(f"  {text_ or '-'} -> {u}")


if __name__ == "__main__":
    main()
