"""Does Open-Meteo's forecast_days count UTC days when timezone=UTC?

The blank-Sunday fix assumes it returns
  (todayUTC - past_days) 00:00 .. (todayUTC + forecast_days - 1) 23:00
so that a Riga-local week ending Monday 00:00 (= Sunday 22:00 UTC) needs
forecast_days=2, not the 1 that a timestamp subtraction produces.

Ask the API rather than trusting the reasoning.
"""
import datetime as dt
import json
import urllib.parse
import urllib.request

LAT, LON = 57.5136, 24.7186
now = dt.datetime.now(dt.timezone.utc)
print(f"now (UTC) {now:%Y-%m-%dT%H:%M}Z   todayUTC {now:%Y-%m-%d}\n")

for past, fc in ((7, 1), (6, 2)):
    q = urllib.parse.urlencode({
        "latitude": LAT, "longitude": LON,
        "hourly": "temperature_2m,cloud_cover_low",
        "models": "icon_seamless,ecmwf_ifs025",
        "forecast_days": fc, "past_days": past,
        "timezone": "UTC", "windspeed_unit": "ms"})
    d = json.loads(urllib.request.urlopen(
        f"https://api.open-meteo.com/v1/forecast?{q}", timeout=90).read())
    t = d["hourly"]["time"]
    first, last = t[0], t[-1]
    last_dt = dt.datetime.fromisoformat(last).replace(tzinfo=dt.timezone.utc)
    ahead = (last_dt - now).total_seconds() / 3600
    print(f"past_days={past} forecast_days={fc}")
    print(f"   {len(t)} hours   {first} .. {last}")
    print(f"   hours beyond now: {ahead:+.1f}"
          f"   {'<-- NOTHING FORWARD' if ahead < 0 else ''}")
    # What the Riga-local week actually needs: through Sunday 23:00 local.
    need = now.replace(minute=0, second=0, microsecond=0)
    print()
