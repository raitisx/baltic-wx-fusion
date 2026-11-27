"""Where can we get an observed cloud base near Limbaži?

The 20 METAR stations already ingested do report a real ceiling, but the
nearest is Riga at 80 km and the next Pärnu at 102 km — both coastal, while
Limbaži and Madona sit inland over forest and lake country where winter
stratus behaves differently. Today's miss was exactly that regime.

Two candidate sources, asked rather than assumed:

  A. More METAR. List every ASOS/METAR station IEM holds for LV/EE/LT with
     its distance to Limbaži, and mark the ones already ingested, so any
     closer station we are simply not asking for shows up.

  B. SYNOP. Land synoptic reports carry cloud base height as the `h` digit
     of the iRixhVV group — a coarse band, but observed, and reported by
     the INLAND stations that have no METAR at all. Latvia, Estonia and
     Lithuania are WMO block 26. Fetch the last few hours from OGIMET and
     count which stations actually fill `h` in.

`h` bands (WMO code table 1600), metres above ground:
  0 <50   1 50-100   2 100-200   3 200-300   4 300-600
  5 600-1000   6 1000-1500   7 1500-2000   8 2000-2500   9 >=2500 or none
"""
import datetime as dt
import json
import math
import re
import sys
import urllib.request

LAT, LON = 57.5136, 24.7186
H_BAND = {"0": "<50 m", "1": "50-100 m", "2": "100-200 m", "3": "200-300 m",
          "4": "300-600 m", "5": "600-1000 m", "6": "1000-1500 m",
          "7": "1500-2000 m", "8": "2000-2500 m", "9": ">=2500 m / none"}
HAVE = {"EVRA", "EEPU", "EETU", "EEKE", "EVVA", "EYSA", "EEKA", "EETN",
        "ULOO", "EVLA", "EYPA", "EYKA", "EYVI", "UMKK", "ULLI", "UMII",
        "UMMG", "UMMS", "UMIO", "UMOO"}


def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "baltic-wx-fusion"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def km(la, lo):
    p = math.pi / 180
    a = (math.sin((la - LAT) * p / 2) ** 2
         + math.cos(LAT * p) * math.cos(la * p) * math.sin((lo - LON) * p / 2) ** 2)
    return 2 * 6371 * math.asin(min(1, math.sqrt(a)))


print("=== A. METAR stations IEM holds for LV / EE / LT ===")
rows = []
for net in ("LV__ASOS", "EE__ASOS", "LT__ASOS"):
    try:
        g = json.loads(get(f"https://mesonet.agron.iastate.edu/geojson/network/{net}.geojson"))
    except Exception as e:
        print(f"  {net}: {type(e).__name__}: {e}")
        continue
    for f in g.get("features", []):
        lo, la = f["geometry"]["coordinates"][:2]
        rows.append((km(la, lo), f["id"], f["properties"].get("sname", ""), net[:2]))
for d, sid, name, cc in sorted(rows)[:18]:
    print(f"  {d:6.0f} km  {sid:6s} {cc}  {name[:34]:34s}"
          f"{'  [already ingested]' if sid in HAVE else '  <- NOT ingested'}")

print("\n=== B. SYNOP cloud base (WMO block 26 = LV/EE/LT) ===")
end = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
beg = end - dt.timedelta(hours=6)
url = ("https://www.ogimet.com/cgi-bin/getsynop?block=26"
       f"&begin={beg:%Y%m%d%H%M}&end={end:%Y%m%d%H%M}")
try:
    txt = get(url, timeout=180)
except Exception as e:
    print(f"  ogimet failed: {type(e).__name__}: {e}")
    sys.exit(0)

seen, withh = {}, {}
for line in txt.splitlines():
    parts = line.split(",")
    if len(parts) < 7:
        continue
    sid, report = parts[0].strip(), parts[6].strip()
    if "AAXX" not in report:
        continue
    seen[sid] = seen.get(sid, 0) + 1
    m = re.search(re.escape(sid) + r"\s+(\d{5}|\d{2}\d/\d{2}|[\d/]{5})", report)
    if not m:
        continue
    grp = m.group(1)
    h = grp[2] if len(grp) == 5 else "/"
    if h in H_BAND:
        withh.setdefault(sid, []).append(h)

print(f"  {len(seen)} block-26 stations reported in the last 6 h; "
      f"{len(withh)} carry a cloud-base digit")
low = 0
for sid in sorted(withh):
    hs = withh[sid]
    last = hs[-1]
    if last in "012345":
        low += 1
    print(f"  {sid}  n={len(hs):2d}  latest h={last} -> {H_BAND[last]}")
print(f"\n  {low} station(s) currently reporting a base below 1000 m")
