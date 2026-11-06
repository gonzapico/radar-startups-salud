#!/usr/bin/env python3
"""Búsqueda web alternativa (DuckDuckGo HTML, vía el proxy) cuando WebSearch no está disponible.

Uso: search.py "consulta" [--n 10]
Imprime título, URL y fragmento de cada resultado. Es solo un localizador: abre después la página
con fetch.py antes de dar un dato por bueno.
"""
import argparse
import html
import re
import sys
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def search(query, n=10):
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query, "kl": "wt-wt"})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en,es;q=0.8"})
    with urllib.request.urlopen(req, timeout=25) as r:
        doc = r.read().decode("utf-8", errors="replace")
    results = []
    blocks = re.split(r'(?=<div class="result\b)', doc)
    for b in blocks:
        a = re.search(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not a:
            continue
        href = html.unescape(a.group(1))
        m = re.search(r"[?&]uddg=([^&]+)", href)
        link = urllib.parse.unquote(m.group(1)) if m else href
        if link.startswith("//"):
            link = "https:" + link
        title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", a.group(2)))).strip()
        s = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', b, re.S)
        snippet = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s.group(1)))).strip() if s else ""
        if "duckduckgo.com/y.js" in link or "ad_domain" in href:
            continue
        results.append((title, link, snippet))
        if len(results) >= n:
            break
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("--n", type=int, default=10)
    args = ap.parse_args()
    try:
        res = search(args.query, args.n)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR en la búsqueda: {exc}", file=sys.stderr)
        sys.exit(1)
    if not res:
        print("Sin resultados.")
        return
    for i, (t, u, s) in enumerate(res, 1):
        print(f"{i}. {t}\n   {u}\n   {s}\n")


if __name__ == "__main__":
    main()
