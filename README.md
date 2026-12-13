# GAA Map

Live at https://gaamatchmap.com (gaamap.alexdunham14.workers.dev also serves it; .ie is not on Cloudflare Registrar).

Every inter-county fixture gaa.ie, camogie.ie and ladiesgaelic.ie list, and the
club championship fixtures of the county boards and provincial councils whose sites
can be read, on a map of Ireland, filterable by season, date, sport, and competition.
For the traveller who wants to know what is on near them next week.

## Definition of done

- **The page opens on the data that is complete.** gaa.ie, camogie.ie and
  ladiesgaelic.ie between them list every inter-county fixture, so that half can be
  shown as the whole truth. The club championships cannot: they are read off the county
  and provincial sites whose pages can be read, and a county whose site cannot be read is
  absent with nothing on the map to say so. So club fixtures are an opt-in --
  "include club championships", with "15 of the 32 counties are included." beside it -- and
  the page says where they are when the inter-county season is over. Ticking it is a change
  of scope, not a filter: the dates, the menus, the guide and the footer are all rebuilt for
  it, and `?club=` in the URL keeps it. A Foireann key would remove the distinction.
- **The page states, it does not explain itself.** A visitor knows the games, not this
  site's plumbing: which counties are in, how fresh the data is and where a fixture came
  from are worth saying; which county sites can be parsed, what a geocoder failed to place
  and how the files are shaped are not. The reasons live in this README. So the coverage
  note is a count, the footer is the sources and the date, and "not yet placed" reads
  "not on the map".
- A static page: map with a point per venue sized by the level of the best match
  there and coloured by the game played, and a plain list by day underneath. Filters for date range
  (with presets for the coming weeks and each month of the season),
  football/hurling/camogie/ladies' football, level, competition, team, and whether
  to include played matches. Results show the score with the points total. A dot's
  popup lists the matches at that ground one block at a time, each with a link down
  to the same match in the day-by-day list.
- Colour is the game, not the association: camogie shares hurling's colour and
  ladies' football shares football's, so the third colour keeps meaning "more than
  one game at this ground" instead of multiplying with every code added.
- Seasons accumulate rather than replace. Each source writes one file per season it
  saw, `data/seasons.json` indexes them, and the site opens on the newest season
  gaa.ie has published (not simply the newest: ladiesgaelic.ie puts out next year's
  league weeks earlier) and downloads only that one. A finished season is never
  overwritten by the next. In December the two overlap: next season is out and this one
  still has its All-Ireland club semi-finals to play, so whatever the season before has
  left to play is shown with the season that opens, and the footer counts it.
- A date is shown only as firmly as it is known. A match gaa.ie has set for a weekend
  but not for a day reads "Sat, 2 Jan or Sun, 3 Jan, time TBC" and answers to a filter
  for either day. A venue of "TBC" is no venue, not a dot.
- The season's shape is visible: every competition is classified into a level
  (senior championship, national league, under-23, under-20, under-18, minor,
  under-16, under-14, third level, club, schools) and,
  where the level has them, a tier (Sam Maguire down to the junior
  championship, Liam MacCarthy down to Lory Meagher, league divisions, and the
  lettered minor, under-20, under-23 and under-16 grades). A "what is in here" guide lists them with counts, and
  the competition menu is grouped the same way. The classification is by name
  in `app.js`, so a new competition still lands somewhere.
- Club championships too, from August on, when gaa.ie goes quiet: county rounds,
  the provincial series and the All-Ireland stages, at senior and intermediate
  grade, from every county board and provincial council whose site runs the GAA's
  shared fixtures theme (fifteen counties and two provinces at the time of writing,
  `scripts/club_sites.json`). Club fixtures accumulate week by week, because no
  site publishes more than a few weeks ahead. A county that is not on the list is
  a county whose site cannot be read, not a county with no matches, and the page
  says so.
- Data refreshed weekly by a scheduled workflow that fetches all the sites and
  commits the season files. If a site changes its page format, that fetch fails
  loudly, writes nothing, and the site keeps serving the last good data; the other
  sources are still committed, and the run is marked failed.
- Venues geocoded once into `venues.json`, hand-corrected where the geocoder
  guessed wrong. New venues get geocoded on the next refresh and flagged.

Out of scope, and the reason the club rows are opt-in: club fixtures from the counties whose sites are not readable
(Antrim, Armagh, Carlow, Cork, Derry, Dublin, Galway, Leitrim, Limerick, Longford,
Louth, Mayo, Roscommon, Sligo, Waterford, Wexford, Wicklow, and Leinster and Munster
as provinces), club leagues and junior grades below what the sites file under senior
and intermediate, historical data, results analysis. The GAA's Foireann open-data
API would cover every county with coordinates on every venue, but its keys go to
club administrators only.

ladiesgaelic.ie publishes every season back to 2016 and the fetch will take them
(`--since 2016`), and gaa.ie's season menu goes back to 2015, but the site starts at
2026: it is for what is on, and each earlier season adds a few dozen grounds to geocode.

## How it works

- `scripts/data.py` decides where fixtures live: one file per source per season
  (`data/2026-gaa.json`, `data/2026-camogie.json`, `data/2026-ladies.json`), plus
  `data/seasons.json` indexing them. A season is a calendar year, and a day is an
  Irish day (`irish_day`): gaa.ie stores a match with no throw-in time as Irish midnight,
  which in summer time is 23:00Z the day before. Each fetch writes only the seasons it
  actually saw, so once 2026 is over its file here is simply not written again and stays
  as the record of that season. `venue()` is where "TBC" and its like become no venue. Each script owns exactly one source, so none can
  clobber another and the site still draws if one is stale.
- `scripts/fetch.py` pulls the fixtures page and extracts the match records
  gaa.ie embeds in it as React Server Components payload. That is only the season the
  page opens on; next year's, out from December, is behind the page's season menu, which
  is a Next.js server action (`fetchSeasonMatches`) whose id changes whenever gaa.ie
  redeploys. The script finds the id in the page's own scripts and asks for this year and
  next with the page's own filters. If that stops working the embedded season is still
  written and the script exits non-zero. Output: `data/<year>-gaa.json`.
- `scripts/fetch_camogie.py` pulls inter-county camogie from camogie.ie, whose
  fixtures page loads match rows as HTML through an undocumented paginated
  endpoint behind its "Load more" button. Output: `data/<year>-camogie.json`. Two things it
  has to fix that gaa.ie gives for free: throw-in times print as bare Irish wall
  clock, so they are read in Europe/Dublin and stored as UTC instants, and both
  competition and round names are typed by hand and drift ("Div 1 B National
  League" beside "Div 1A National League", four spellings of semi-final), so
  they are canonicalised to one spelling each. camogie.ie uses the same venue
  UUIDs as gaa.ie — the two associations share a venue database — so
  `venues.json` is a direct lookup.
- `scripts/fetch_ladies.py` pulls ladies' football from ladiesgaelic.ie, whose
  results and fixtures pages render every row server-side in one request (the
  year/competition menus on the page filter markup that is already there, so there
  is no endpoint to page through). Output: `data/<year>-ladies.json`. Its three hard
  parts: the competition name is split across three fields and none of them is the
  whole name, the venue is prose rather than a UUID, and the fixtures page lays its
  columns out differently from the results page, with the throw-in where the score goes.
- `scripts/fetch_club.py` pulls club championship fixtures and results from the
  county and provincial sites in `scripts/club_sites.json`, through the same paged
  endpoint camogie.ie has (they share a theme). Output: `data/<year>-club.json`. Its
  rows carry the venue as the same Foireann UUID gaa.ie uses, so a club match at a
  county ground lands on the dot already there, and a new club ground gets an entry
  for `geocode.py`, with the publishing county as the hint. Unlike the other fetches
  it merges with what it wrote last time: results are kept for good, unplayed
  fixtures are whatever the sites say today, and a site that fails keeps last
  week's rows. It refuses to write a file that has lost a result the last one had: for
  three months of 2026 a bug dropped each result two weeks after it was played, and they
  were brought back from this repo's history. A match an association's own site lists too
  is left to that site. Competition names are hand-typed per county, so the sponsor is taken
  off the front and the county put on ("Kerry Senior Football County Championship"),
  and every row is marked `club: county|provincial` so `app.js` can file it under the
  club level rather than reading "Senior Football Championship" as the county team's.
- `scripts/venue_match.py` is that venue name matching. LGFA writes venues the way
  gaa.ie does — "BOX-IT Athletic Grounds, Armagh", or the Irish "Páirc an
  Chrócaigh" for Croke Park — so a name is looked up under three keys of
  decreasing strictness: the whole name, the part before the comma, and that with
  the sponsor and the club furniture ("GAA", "4G Pitch") removed. It is built to
  miss rather than to guess: a town after a comma is a disambiguator, not noise
  (St Brigid's, Kiltoom is not St Brigid's, Ballinacree), and a key that resolves
  to two grounds in two places is left unmatched. An unmatched name gets an
  `lgfa-` id of its own, geocode.py places it, and merge_venues.py folds it into
  the existing ground if it lands within 150 m — so a miss costs one geocoding
  query, where a wrong match would put a fixture in the wrong county silently.
- `scripts/geocode.py` fills `venues.json` for any venue without coordinates,
  using Nominatim with a county hint taken from the home team. Never overwrites
  a venue that already has coordinates, so hand fixes stick.
- `scripts/venue_queries.json` is the hand-written half of that: a venue name mapped
  to the queries to try first, for the grounds Nominatim answers badly (it put Mallow
  GAA in Killarney and Páirc Chiaráin in Cavan). An entry may instead be a *string*, a
  note saying no query for this ground is trustworthy and it is to be left off the map:
  Nominatim has no Glenfin in Donegal, only a street named after it 8 km away in
  Stranorlar, and a dot there would be worse than no dot. That check runs before the
  already-placed one, so writing a note also takes back an earlier bad hit.
- `scripts/venue_overrides.json` names the venue for matches gaa.ie lists with
  none, keyed by match id and applied by `fetch.py` on every refresh; the
  venue gets a hand-placed entry in `venues.json` under a `manual-` id.
- `scripts/merge_venues.py` marks the venue ids that are one ground under
  different gaa.ie names ("Croke Park" and "Páirc an Chrócaigh"; hurling and
  football often use different ids) with `"same": <canonical id>`, taking any
  two geocoded venues within 150 m to be the same ground. Existing `same`
  entries are kept, so a hand edit (a near-duplicate further apart, or a
  better choice of name) sticks. The map groups fixtures by the canonical id.
- `index.html`, `styles.css`, `app.js`: the site. Leaflet from cdnjs, tiles
  from OpenStreetMap. No build step. `app.js` keeps the season's every row in `all` and
  the rows in scope in `fixtures`; `scope()` is what stands between them, and everything
  season-shaped is built from `fixtures` so that turning the club rows on rebuilds the
  page the same way changing season does.

## Refresh by hand

```
./scripts/fetch.py && ./scripts/fetch_camogie.py && ./scripts/fetch_ladies.py && ./scripts/fetch_club.py
./scripts/geocode.py && ./scripts/merge_venues.py
git commit -am "Refresh fixtures" && git push
```

The four fetches are independent: if camogie.ie is down, its season file keeps
its last good contents and the rest of the refresh proceeds (the weekly workflow
marks those steps `continue-on-error` for the same reason, and fails at the end if
any of them did). `fetch_ladies.py
--venues` prints what each venue name matched, which is the thing to read after a
refresh that adds new grounds.

## Hosting

Cloudflare Workers static assets (`wrangler.jsonc`). Deploy by hand with `wrangler deploy` from a checkout. The GitHub Actions deploy was removed on 2026-09-06 because the `CLOUDFLARE_API_TOKEN` secret is not set and every push failed; put it back (cloudflare/wrangler-action with the token and `CLOUDFLARE_ACCOUNT_ID`) once the token exists.
The weekly refresh workflow commits new data but does not deploy it.
