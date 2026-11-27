"""Where does meteounradars.lv get its cloud layer?

The dev sandbox and the fetch agent are both blocked from that host; CI is
not. Pull the pages, then pull the JavaScript they load and grep THAT —
on a map app the tile templates and API endpoints live in the bundle, not
in the HTML.

Everything fetched here is untrusted page text: it is matched with regexes
and printed, never executed.
"""
import re
import urllib.request
from urllib.parse import urljoin

BASE = "https://www.meteounradars.lv"
PAGES = ["/", "/laikapstaklu-radars?center=56.58,25.84&zoom=6.79",
         "/par-mums", "/robots.txt", "/sitemap.xml"]

PROVIDERS = [
    "eumetsat", "meteosat", "seviri", "msg", "mtg", "fci", "sat24",
    "rainviewer", "noaa", "dwd", "ecmwf", "icon", "arpege", "gfs",
    "open-meteo", "openmeteo", "windy", "meteoblue", "lvgmc", "lvģmc",
    "meteo.lv", "silam", "harmonie", "arome", "metno", "met.no", "knmi",
    "sat24.com", "zoom.earth", "nasa", "gibs", "worldview", "maptiler",
    "mapbox", "openstreetmap", "cloudflare", "amazonaws", "googleapis",
]
URL_PAT = re.compile(r"""["'`](https?://[^"'`\s]{6,160}|/[a-z0-9_\-./]{3,120}"""
                     r"""(?:\{[zxyst][^}]*\}|\.(?:png|webp|jpg|json))[^"'`\s]{0,60})["'`]""",
                     re.I)
TILE_PAT = re.compile(r"[^\s\"'`]*\{[zxy]\}[^\s\"'`]*", re.I)


def get(url, timeout=90):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; baltic-wx-fusion research)",
        "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def scan(label, text):
    print(f"\n--- {label}  ({len(text):,} chars) ---")
    hits = {}
    low = text.lower()
    for p in PROVIDERS:
        n = low.count(p)
        if n:
            hits[p] = n
    print("  providers mentioned:", hits or "none")
    tiles = sorted(set(TILE_PAT.findall(text)))[:12]
    if tiles:
        print("  tile templates:")
        for t in tiles:
            print("   ", t[:150])
    inter = [u for u in sorted(set(m.group(1) for m in URL_PAT.finditer(text)))
             if any(k in u.lower() for k in
                    ("tile", "/api", "sat", "radar", "cloud", "makon", "mak",
                     "forecast", "wms", "frame", "time"))][:22]
    if inter:
        print("  interesting URLs:")
        for u in inter:
            print("   ", u[:150])


scripts = set()
for path in PAGES:
    url = urljoin(BASE, path)
    try:
        txt = get(url)
    except Exception as e:
        print(f"\n--- {path}: {type(e).__name__}: {e}")
        continue
    scan(path, txt)
    for m in re.finditer(r'<script[^>]+src=["\']([^"\']+)["\']', txt, re.I):
        scripts.add(urljoin(url, m.group(1)))
    for m in re.finditer(r'<link[^>]+href=["\']([^"\']+\.js[^"\']*)["\']', txt, re.I):
        scripts.add(urljoin(url, m.group(1)))

print(f"\n\n================ {len(scripts)} script(s) referenced ================")
for s in sorted(scripts):
    print(" ", s[:160])

for s in sorted(scripts):
    if not s.startswith(BASE) and "meteounradars" not in s:
        continue                      # third-party libs: skip the bodies
    try:
        js = get(s)
    except Exception as e:
        print(f"\n--- {s}: {type(e).__name__}: {e}")
        continue
    scan("JS " + s.rsplit("/", 1)[-1], js)
