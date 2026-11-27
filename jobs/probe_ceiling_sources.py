"""Which stations near Limbaži actually observe a cloud base?

Round one: no METAR exists closer than Riga (80 km) except EVGA Lielvarde
at 82 km, which is not ingested; and SYNOP is dense — 93 of 140 block-26
stations carried a cloud-base digit in six hours, 71 of them below 1000 m,
many at h=4 (300-600 m), today's actual conditions.

Round two turns that into something actionable: map the WMO numbers to
coordinates (NOAA's ISD history file) so the stations can be ranked by
distance from Limbaži, and show what each reported today.

`h` bands (WMO code table 1600), metres above ground:
  0 <50   1 50-100   2 100-200   3 200-300   4 300-600
  5 600-1000   6 1000-1500   7 1500-2000   8 2000-2500   9 >=2500 or none
"""
import csv
import datetime as dt
import io
import math
import re
import urllib.request

LAT, LON = 57.5136, 24.7186
MADONA = (56.8500, 26.2167)
H_BAND = {"0": "<50", "1": "50-100", "2": "100-200", "3": "200-300",
          "4": "300-600", "5": "600-1000", "6": "1000-1500",
          "7": "1500-2000", "8": "2000-2500", "9": ">=2500/none"}


def get(url, timeout=180):
    req = urllib.request.Request(url, headers={"User-Agent": "baltic-wx-fusion"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def km(la, lo, a=LAT, o=LON):
    p = math.pi / 180
    x = (math.sin((la - a) * p / 2) ** 2
         + math.cos(a * p) * math.cos(la * p) * math.sin((lo - o) * p / 2) ** 2)
    return 2 * 6371 * math.asin(min(1, math.sqrt(x)))


# WMO id -> (name, country, lat, lon) from NOAA's ISD history.
meta = {}
try:
    txt = get("https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv").decode(
        "utf-8", "replace")
    for r in csv.DictReader(io.StringIO(txt)):
        usaf, ctry = r.get("USAF", ""), r.get("CTRY", "")
        if ctry not in ("LG", "EN", "LH") or not usaf.isdigit():
            continue
        try:
            la, lo = float(r["LAT"]), float(r["LON"])
        except (ValueError, KeyError):
            continue
        if la == 0 and lo == 0:
            continue
        # ISD's USAF id for a WMO station is the five-digit WMO number
        # with a trailing zero: 26422 -> "264220". Key on the first
        # five, which is what OGIMET reports.
        meta[usaf[:5]] = (r.get("STATION NAME", "").strip(), ctry, la, lo)
    print(f"ISD history: {len(meta)} LV/EE/LT stations with coordinates")
except Exception as e:
    print(f"isd-history failed: {type(e).__name__}: {e}")

end = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
beg = end - dt.timedelta(hours=12)
url = ("https://www.ogimet.com/cgi-bin/getsynop?block=26"
       f"&begin={beg:%Y%m%d%H%M}&end={end:%Y%m%d%H%M}")
rep: dict = {}
for line in get(url).decode("utf-8", "replace").splitlines():
    p = line.split(",")
    if len(p) < 7 or "AAXX" not in p[6]:
        continue
    sid, text = p[0].strip(), p[6].strip()
    m = re.search(re.escape(sid) + r"\s+([\d/]{5})", text)
    if not m:
        continue
    h = m.group(1)[2]
    if h in H_BAND:
        rep.setdefault(sid, []).append((f"{p[3]}/{p[4]}:00", h))

print(f"\nSYNOP: {len(rep)} block-26 stations with a cloud-base digit "
      f"in the last 12 h")
# Print both key spaces. This join has now been wrong twice by
# guessing the id format; let it say what it actually has.
print(f"  sample SYNOP ids: {sorted(rep)[:6]}")
print(f"  sample ISD keys : {sorted(meta)[:6]}")
print(f"  overlap         : {len(set(rep) & set(meta))}\n")
near = []
for sid, vals in rep.items():
    if sid in meta:
        name, ctry, la, lo = meta[sid]
        near.append((km(la, lo), km(la, lo, *MADONA), sid, name, ctry, vals))
near.sort()
print(f"{'km Limb':>8} {'km Mad':>7}  {'WMO':6s} {'station':22s} {'n':>3}  today")
for d, dm, sid, name, ctry, vals in near[:16]:
    last = vals[-1][1]
    print(f"{d:8.0f} {dm:7.0f}  {sid:6s} {name[:22]:22s} {len(vals):3d}  "
          f"h={last} ({H_BAND[last]} m)")
if not near:
    print("  (no WMO ids matched the coordinate list)")
