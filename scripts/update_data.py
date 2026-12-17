"""Fetch the automatic gauges listed in data/gauges.json and write data/auto.json.

A gauge with "fred" is read from FRED (needs the FRED_API_KEY environment variable).
A gauge with "ons" is read from the ONS website's public time-series JSON (no key needed).
Uses only the Python standard library. A series that fails keeps its previous value,
so one bad day never blanks the page.
"""
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAUGES = os.path.join(ROOT, "data", "gauges.json")
OUT = os.path.join(ROOT, "data", "auto.json")
FRED_API = "https://api.stlouisfed.org/fred/series/observations"
ONS_BASE = "https://www.ons.gov.uk/"
HEADERS = {"User-Agent": "market-watch-dashboard (GitHub Actions)"}
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_fred(series_id, key):
    start = (datetime.date.today() - datetime.timedelta(days=400)).isoformat()
    query = urllib.parse.urlencode({
        "series_id": series_id, "api_key": key,
        "file_type": "json", "observation_start": start,
    })
    data = get_json(FRED_API + "?" + query)
    return [(o["date"], float(o["value"]))
            for o in data.get("observations", [])
            if o.get("value") not in (".", "", None)]


def fetch_ons(path):
    data = get_json(ONS_BASE + path.strip("/") + "/data")
    obs = []
    for m in data.get("months", []):
        try:
            year, mon = m["date"].split()
            obs.append(("%s-%02d" % (year, MONTHS[mon.upper()[:3]]), float(m["value"])))
        except (KeyError, ValueError):
            continue  # skip blank or malformed months
    return sorted(obs)


def year_on_year(obs):
    """Percent change on the same month a year earlier, for monthly data."""
    by_month = dict(obs)
    out = []
    for date, value in obs:
        year, mon = date.split("-")[:2]
        prior = by_month.get("%d-%s" % (int(year) - 1, mon))
        if prior:
            out.append((date, round((value / prior - 1) * 100, 1)))
    return out


def summarize(obs):
    month_end = {}
    for d, v in obs:
        month_end[d[:7]] = v  # each month keeps its last value
    history = [{"month": m, "value": v} for m, v in sorted(month_end.items())][-12:]
    last_date, last_value = obs[-1]
    return {"value": last_value, "as_of": last_date, "history": history}


def main():
    key = os.environ.get("FRED_API_KEY", "").strip()
    with open(GAUGES) as f:
        gauges = json.load(f)["gauges"]
    old = {"series": {}}
    if os.path.exists(OUT):
        with open(OUT) as f:
            old = json.load(f)

    series = dict(old.get("series", {}))
    cache, ok, failed = {}, [], []
    for g in gauges:
        source = ("fred", g["fred"]) if g.get("fred") else ("ons", g["ons"]) if g.get("ons") else None
        if not source:
            continue
        try:
            if source not in cache:
                if source[0] == "fred":
                    if not key:
                        raise RuntimeError("FRED_API_KEY is not set")
                    cache[source] = fetch_fred(source[1], key)
                else:
                    cache[source] = fetch_ons(source[1])
            obs = cache[source]
            scale = g.get("scale", 1)
            obs = [(d, round(v * scale, 4)) for d, v in obs]
            if g.get("transform") == "yoy":
                obs = year_on_year(obs)
            if not obs:
                raise ValueError("no observations returned")
            series[g["id"]] = summarize(obs)
            ok.append(g["id"])
        except Exception as exc:  # keep the previous value for this gauge
            failed.append("%s (%s %s): %s" % (g["id"], source[0], source[1], exc))

    if not ok:
        sys.exit("Every request failed:\n" + "\n".join(failed))

    out = {
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "series": series,
    }
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print("Updated: " + ", ".join(ok))
    for line in failed:
        print("Kept previous value for " + line)


if __name__ == "__main__":
    main()
