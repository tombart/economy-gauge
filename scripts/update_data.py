"""Fetch the automatic gauges listed in data/gauges.json and write data/auto.json.

Sources:
  "fred": FRED series id (needs the FRED_API_KEY environment variable)
  "ons":  path of an ONS time series, read from its public JSON (no key)
  "boe":  Bank of England database series code (no key)
Optional "transform": "yoy" (percent change on a year earlier, monthly data) or
"above_52w_low" (percent above the lowest value of the past 52 weeks, weekly data).
Optional "scale" multiplies every value (for example 100 to turn points into basis points).

Every automatic gauge is smoothed: its value is the average of the last 3 months of
readings, which roughly halves how often a status flips without delaying warnings.
For each gauge auto.json holds the 3-month average ("value"), the latest single reading
("raw"), last month's 3-month average ("prev", for the trend arrow) and 12 month-end points
("history"). A series that fails keeps its previous entry, so one bad day never blanks the page.
Uses only the Python standard library.
"""
import csv
import datetime
import io
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAUGES = os.path.join(ROOT, "data", "gauges.json")
OUT = os.path.join(ROOT, "data", "auto.json")
MANUAL = os.path.join(ROOT, "data", "manual_history.json")
FRED_API = "https://api.stlouisfed.org/fred/series/observations"
ONS_BASE = "https://www.ons.gov.uk/"
BOE_API = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"
HEADERS = {"User-Agent": "Mozilla/5.0 (economy-gauge dashboard; GitHub Actions)"}
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
FETCH_DAYS = 900  # enough for a 52-week or 12-month window, plus 3-month smoothing, plus 12 months shown


def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", "replace")


def start_date():
    return datetime.date.today() - datetime.timedelta(days=FETCH_DAYS)


def fetch_fred(series_id, key):
    query = urllib.parse.urlencode({
        "series_id": series_id, "api_key": key,
        "file_type": "json", "observation_start": start_date().isoformat(),
    })
    data = json.loads(get(FRED_API + "?" + query))
    return [(o["date"], float(o["value"]))
            for o in data.get("observations", [])
            if o.get("value") not in (".", "", None)]


def fetch_ons(path):
    data = json.loads(get(ONS_BASE + path.strip("/") + "/data"))
    obs = []
    for m in data.get("months", []):
        try:
            year, mon = m["date"].split()
            obs.append(("%s-%02d-01" % (year, MON.index(mon.upper()[:3]) + 1), float(m["value"])))
        except (KeyError, ValueError):
            continue  # skip blank or malformed months
    return sorted(obs)


def fetch_boe(code):
    query = urllib.parse.urlencode({
        "csv.x": "yes", "Datefrom": start_date().strftime("%d/%b/%Y"), "Dateto": "now",
        "SeriesCodes": code, "CSVF": "TN", "UsingCodes": "Y", "VPD": "Y", "VFD": "N",
    })
    text = get(BOE_API + "?" + query)
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0][:1] != ["DATE"]:
        raise ValueError("unexpected response from the Bank of England")
    obs = []
    for row in rows[1:]:
        if len(row) > 1 and row[1].strip():
            d = datetime.datetime.strptime(row[0].strip(), "%d %b %Y").date()
            obs.append((d.isoformat(), float(row[1])))
    obs.sort()
    if obs and monthly(obs):
        obs = [(d[:8] + "01", v) for d, v in obs]  # month-end dates -> first of month
    return obs


def monthly(obs):
    """True if readings come roughly once a month."""
    if len(obs) < 3:
        return False
    days = [datetime.date.fromisoformat(d) for d, _ in obs[-6:]]
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    return min(gaps) >= 27


def months_before(d, n):
    y, m = d.year, d.month - n
    while m <= 0:
        m += 12
        y -= 1
    return datetime.date(y, m, min(d.day, 28))


def year_on_year(obs):
    by_month = {d[:7]: v for d, v in obs}
    out = []
    for d, v in obs:
        prior = by_month.get("%d-%s" % (int(d[:4]) - 1, d[5:7]))
        if prior:
            out.append((d, round((v / prior - 1) * 100, 2)))
    return out


def above_52w_low(obs):
    days = [(datetime.date.fromisoformat(d), v) for d, v in obs]
    out = []
    for i, (d, v) in enumerate(days):
        if (d - days[0][0]).days < 364:
            continue  # not a full year of history yet
        low = min(x for dd, x in days[: i + 1] if (d - dd).days < 364)
        out.append((d.isoformat(), round((v / low - 1) * 100, 2)))
    return out


def smooth(obs):
    """Average of the readings in the 3 months up to each date."""
    days = [(datetime.date.fromisoformat(d), v) for d, v in obs]
    first = days[0][0]
    out = []
    for i, (d, v) in enumerate(days):
        cut = months_before(d, 3)
        if cut < first:
            continue  # not 3 months of history yet
        window = [x for dd, x in days[: i + 1] if dd > cut]
        out.append((d.isoformat(), sum(window) / len(window)))
    return out


def summarize(raw, avg, is_monthly):
    raw_by_month, avg_by_month = {}, {}
    for d, v in raw:
        raw_by_month[d[:7]] = v  # each month keeps its last reading
    for d, v in avg:
        avg_by_month[d[:7]] = v
    months = sorted(avg_by_month)[-12:]
    history = [{"month": m, "value": round(avg_by_month[m], 3), "raw": round(raw_by_month[m], 3)}
               for m in months if m in raw_by_month]
    last_date, last_raw = raw[-1]
    as_of = last_date[:7] if is_monthly else last_date
    return {
        "value": round(avg[-1][1], 3),
        "raw": round(last_raw, 3),
        "as_of": as_of,
        "prev": history[-2]["value"] if len(history) > 1 else None,
        "prev_month": history[-2]["month"] if len(history) > 1 else None,
        "history": history,
    }


def record_manual(gauges):
    """Store each manual gauge's current reading under its period in data/manual_history.json."""
    data = {"series": {}}
    if os.path.exists(MANUAL):
        with open(MANUAL) as f:
            data = json.load(f)
    series = data.setdefault("series", {})
    this_month = datetime.date.today().strftime("%Y-%m")
    changed = []
    for g in gauges:
        if any(g.get(k) for k in ("fred", "ons", "boe")) or g.get("value") is None:
            continue
        month = g.get("period") or this_month
        rows = series.setdefault(g["id"], [])
        row = next((r for r in rows if r["month"] == month), None)
        if row is None:
            rows.append({"month": month, "value": g["value"]})
            changed.append(g["id"])
        elif row["value"] != g["value"]:
            row["value"] = g["value"]
            row.pop("note", None)
            changed.append(g["id"])
        rows.sort(key=lambda r: r["month"])
    with open(MANUAL, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    print("Manual history: " + (", ".join(changed) + " recorded" if changed else "no new readings"))


def main():
    key = os.environ.get("FRED_API_KEY", "").strip()
    with open(GAUGES) as f:
        gauges = json.load(f)["gauges"]
    record_manual(gauges)
    old = {"series": {}}
    if os.path.exists(OUT):
        with open(OUT) as f:
            old = json.load(f)

    series = dict(old.get("series", {}))
    cache, ok, failed = {}, [], []
    for g in gauges:
        source = next(((k, g[k]) for k in ("fred", "ons", "boe") if g.get(k)), None)
        if not source:
            continue
        try:
            if source not in cache:
                kind, ident = source
                if kind == "fred":
                    if not key:
                        raise RuntimeError("FRED_API_KEY is not set")
                    cache[source] = fetch_fred(ident, key)
                elif kind == "ons":
                    cache[source] = fetch_ons(ident)
                else:
                    cache[source] = fetch_boe(ident)
            obs = [(d, v * g.get("scale", 1)) for d, v in cache[source]]
            is_monthly = monthly(obs)
            if g.get("transform") == "yoy":
                obs = year_on_year(obs)
            elif g.get("transform") == "above_52w_low":
                obs = above_52w_low(obs)
            avg = smooth(obs) if obs else []
            if not avg:
                raise ValueError("not enough observations returned")
            series[g["id"]] = summarize(obs, avg, is_monthly)
            ok.append(g["id"])
        except Exception as exc:  # keep the previous value for this gauge
            failed.append("%s (%s %s): %s" % (g["id"], source[0], source[1], exc))

    if not ok:
        sys.exit("Every request failed:\n" + "\n".join(failed))

    out = {
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "smoothing": "3-month average",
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
