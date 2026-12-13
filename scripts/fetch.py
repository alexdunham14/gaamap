#!/usr/bin/env python3
"""Pull the fixture list behind gaa.ie's fixtures page into data/<year>-gaa.json.

gaa.ie is a Next.js app, and its fixtures-results page gives up its matches in two ways:

  * The season it opens on is embedded whole in the page, as React Server Components
    payload (self.__next_f.push chunks): JSON in a string.
  * Every other season in its year menu is fetched when picked, by a Next.js "server
    action": a POST to the page's own address, with the action's id in a Next-Action
    header and the filters as a JSON array, answered in the same RSC format. This is how
    2027 arrives in December while the page still opens on 2026.

The action's id is a hash that changes when gaa.ie redeploys, so it is read afresh each
time from the page's own scripts, where it stands beside the function's name
(fetchSeasonMatches). The filters are read from the page too, so what is asked for is what
the page asks for: inter-county and All-Ireland club, without third level.

The two halves fail apart. If the action cannot be found or called, the embedded season is
still written, the other season keeps its last good file, and the script exits non-zero so
the refresh is marked as failed.

The menu goes back to 2015. Only this year and next are taken: see "out of scope" in the
README.
"""
import datetime as dt
import gzip
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data  # noqa: E402

SITE = "https://www.gaa.ie"
URL = SITE + "/fixtures-results"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128 Safari/537.36"
ACTION = "fetchSeasonMatches"
ACTION_RE = re.compile(r'createServerReference\)?\("([0-9a-f]{32,})"[^"]*"' + ACTION + '"')
CHUNK_RE = re.compile(r'/_next/static/chunks/[^"\\\s]+?\.js')
# The props the page's fixtures component passes on to the action; the rest are its labels.
FILTERS = ("teamType", "level", "cupType", "competitionFilterId", "countyFilterId", "startDate", "endDate")


def fetch(url, body=None, headers=None):
    req = urllib.request.Request(url, data=body, headers={"User-Agent": UA, "Accept-Encoding": "gzip", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", errors="replace")


def rsc_strings(page):
    """Yield the decoded string payloads pushed via self.__next_f.push([1, "..."])."""
    for m in re.finditer(r'self\.__next_f\.push\(\[1,\s*"((?:[^"\\]|\\.)*)"\]\)', page):
        yield json.loads('"' + m.group(1) + '"')


def rsc_values(text):
    """RSC payload lines look like `id:json`. Yield every JSON value that parses."""
    for line in text.split("\n"):
        i = line.find(":")
        body = line[i + 1:] if i >= 0 else ""
        if not body or body[0] not in "[{":
            continue
        try:
            yield json.loads(body)
        except json.JSONDecodeError:
            continue


def find(obj, keys, out):
    """Walk any JSON structure and collect the dicts that have all of `keys`."""
    if isinstance(obj, dict):
        if all(k in obj for k in keys):
            out.append(obj)
        else:
            for v in obj.values():
                find(v, keys, out)
    elif isinstance(obj, list):
        for v in obj:
            find(v, keys, out)
    return out


def parse_payload(text):
    """Every match record in an RSC payload."""
    out = []
    for value in rsc_values(text):
        find(value, ("matchId", "homeTeam", "matchStartDate"), out)
    return out


def component(text):
    """The props of the page's fixtures component: its season menu and its filters."""
    for value in rsc_values(text):
        got = find(value, ("initialSeason", "seasons"), [])
        if got:
            return got[0]
    raise ValueError("the page no longer carries a season menu")


def action_id(page):
    """The id of the season-fetching action, from whichever of the page's scripts has it."""
    for src in dict.fromkeys(CHUNK_RE.findall(page)):
        m = ACTION_RE.search(fetch(SITE + src))
        if m:
            return m.group(1)
    raise ValueError(f"no {ACTION} in the page's scripts")


def fetch_season(action, filters, year):
    """One season's match records, asked for the way the page's year menu asks."""
    args = [{**filters, "season": str(year), "sportType": ""}]
    text = fetch(URL, json.dumps(args).encode(), {
        "Next-Action": action, "Content-Type": "text/plain;charset=UTF-8", "Accept": "text/x-component"})
    # The answer is line 1, an array. A season with nothing in it is an empty one, which is
    # fine; no array at all is an error dressed as a 200.
    if not re.search(r"^1:\[", text, re.M):
        raise ValueError(f"unexpected answer for {year}: {text[:120]!r}")
    return parse_payload(text)


def slim(m):
    team = lambda t: {"id": t.get("id"), "name": t.get("name")} if isinstance(t, dict) else None
    comp, st, sc, tv = (m.get("competition") or {}), (m.get("stadium") or {}), (m.get("score") or {}), (m.get("tvProvider") or {})
    venue_id, venue = data.venue(st.get("stadiumId"), st.get("stadiumName"))
    # A match set for a weekend but not for a day comes as one record per day, the same id
    # on each, with the span in startDateRangeFrom/To. Store it once: `date` is the first day
    # it could be and `until` the last.
    start, until = m.get("matchStartDate"), None
    a, b = m.get("startDateRangeFrom"), m.get("startDateRangeTo")
    if m.get("isTbc") and a and b and a < b:
        start, until = a, b
    row = {
        "id": m.get("matchId"),
        "date": start,
        "time": m.get("matchStartTime"),
        "tbc": bool(m.get("isTbc")),
        "status": m.get("status"),
        "sport": (m.get("sport") or {}).get("name"),
        "competition": comp.get("cupName"),
        "competitionId": comp.get("cupId"),
        "rank": comp.get("rank"),
        "group": m.get("groupName"),
        "round": m.get("roundName"),
        "home": team(m.get("homeTeam")),
        "away": team(m.get("awayTeam")),
        "venueId": venue_id,
        "venue": venue,
        "result": bool(m.get("isResult")),
        "score": {"hg": sc.get("homeGoals"), "hp": sc.get("homePoints"), "ag": sc.get("awayGoals"), "ap": sc.get("awayPoints")} if m.get("isResult") else None,
        "tickets": m.get("ticketUrl") or None,
        "tv": tv.get("name") or None,
        "url": m.get("url"),
    }
    if until:
        row["until"] = until
    return row


def main():
    today = dt.datetime.now(data.IRELAND).date()
    page = fetch(URL)
    text = "".join(rsc_strings(page))
    matches = parse_payload(text)
    print(f"embedded in the page: {len(matches)} records")
    failed = []
    try:
        props = component(text)
        # This year and whatever is out for next; in January last year too, for the results
        # of its last week.
        since = today.year - (today.month == 1)
        want = [int(y) for y in props["seasons"] if int(y) >= since and str(y) != str(props["initialSeason"])]
        if want:
            action = action_id(page)
            filters = {k: props[k] for k in FILTERS if k in props}
            for year in sorted(want):
                try:
                    got = fetch_season(action, filters, year)
                    print(f"season {year}: {len(got)} records")
                    matches += got
                except Exception as ex:  # noqa: BLE001
                    failed.append(f"season {year}: {ex}")
                time.sleep(1.0)
    except Exception as ex:  # noqa: BLE001
        failed.append(f"other seasons: {ex}")

    by_id = {}
    for m in matches:
        if m["matchStartDate"]:
            by_id.setdefault(m["matchId"], m)
    rows = [slim(m) for m in by_id.values()]
    # Venues gaa.ie leaves blank, found by hand: scripts/venue_overrides.json, keyed by match id.
    opath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "venue_overrides.json")
    overrides = json.load(open(opath, encoding="utf-8")) if os.path.exists(opath) else {}
    for r in rows:
        o = overrides.get(r["id"])
        if o:
            r["venueId"], r["venue"] = o["venueId"], o["venue"]
    if len(rows) < 50:
        sys.exit(f"only {len(rows)} fixtures parsed; refusing to overwrite the season's file")
    # 50 rows is a whole-season floor; a season file is only replaced if this run found
    # at least 20 rows for that season, so a January run that has seen three 2027 club
    # fixtures does not overwrite a complete 2026.
    for year, n in data.write_source("gaa", rows, URL, min_rows=20):
        print(f"{year}: {n} fixtures")
    if failed:
        sys.exit("FAILED, last good file kept: " + "; ".join(failed))


if __name__ == "__main__":
    main()
