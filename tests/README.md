# Ship Check regression tests

Run before every release. All lookups (ZIP, NWS forecasts for the buyer and for Clementon, alerts) are simulated, so no internet is needed and nothing real is contacted. The simulated forecast starts on the first ship day offered, so results don't depend on the day it runs.

```
pip install playwright && playwright install chromium
python3 tests/run_tests.py index.html
```

It prints PASS/FAIL per test ID and exits with an error if anything fails.

| Group | What it covers |
|---|---|
| WX | Weather (101-102: alerts active or unchecked mean Review): unavailable, missing nights, missing days, mixed hot/cold, both-method hold, heat (complete and incomplete), normal cold, forecast-low override |
| ZIP | ZIP lookup failure, stand-in only when chosen and only for that ZIP, edits during a check, newer check wins, Clear during a check, results marked old |
| SHIP | Ground faster than Air, mixed risk near home, both past pack life, Air within pack life, weekend in hub; 101-106: green Suggested only when earned (missing forecast, mixed risk, partial Air data, equal arrival) |
| COST | Over-70 lb weight, unknown pack need shows pending |
| BUF | Buffer recalculates without new lookups, no old ZIP prompt, exactly 96 hours counts, 12-hour default with one-time switch from 24 |
| ORG | Clementon pickup weather: cold first night, hot pickup afternoon, forecast unavailable, mild (no change) |
| PACK | 96/72-hour setting changes pack-life math, per-type pack cost, $6 charge + profit after fees, settings remembered |
| BOX | Packaging line for the selected box: too small (review), switch clears it, custom box, too cold (hold) |
| TRANSIT | Ground days from her 98 real deliveries (AZ, CA, MA, VA, MO, NJ spot-checks) |
| ORG-101..104 | Clementon missing, buyer forecast down with typed low, blank temperatures |
| PKG | Packaging per service, refreshed for every order even when cost can't be priced (Alaska, over 70 lb) |
| FIN | Heat pack profit after platform fees: 96 h, 72 h, separate costs, zero fee |
| ALR / TIME / UI / JS | Alert failures, Eastern-time ship days, header outage label, version notes, no script errors |

When a reviewer finds a new bug, add a test for it here first (it should fail), then fix the app until it passes.
