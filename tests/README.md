# Ship Check regression tests

Run before every release. All lookups (ZIP, NWS forecasts for the buyer and for Clementon, alerts) are simulated, so no internet is needed and nothing real is contacted. The suite runs on a fixed ordinary date (Tue Apr 13, 2027) so results don't depend on the season; date-specific tests set their own date. Visual Crossing is simulated too and off unless a test turns it on. Test helpers clear the app's forecast cache whenever they change the simulated weather. The simulated forecast starts on the first ship day offered, so results don't depend on the day it runs.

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
| PKG-106..109 / FIN-105..108 | Packaging labels match the service tags; cost and profit wait for a final pack count |
| DATA | History reconciles (89 Ground + 9 other = 98); estimate outside her history is flagged |
| BUF-005/006 | 12- and 24-hour buffers on a 3-day Ground trip (89 h, 101 h) |
| MOB | 320, 360, 390, 430 px phones: no sideways scroll, tile/tag/packaging text fully visible |
| TIME / BUF-005/006 | Frozen calendar: Mon Mar 8, 2027 (89 h at 12-h buffer, 101 h at 24), weekend crossing, 9 PM Eastern edge, Thanksgiving 2027, daylight saving Mar 14, 2027 |
| FIN-109..113 | Money checked card by card: provisional when daytime highs are missing, pending for a box too small, Ground vs Air independent, mixed risk |
| PKG-110/111 | Packaging rows say the status once, with the review reason |
| TL | Night-by-night timeline: cold night inside pack life (green allowed), cold or unknown night after it (not green) |
| TR | Typical vs protective Ground days, history and confidence (TX, NV, GA, AZ) |
| HOL | Holiday Update refreshes trips without a reload; saved list shapes the ship-day menu at startup |
| CACHE | Reuses a recent forecast, shows its time, Refresh forces a new one, failed refresh keeps the last good copy (no green) |
| RATE | UPS rate date shown; out-of-date warning once 2027 rates start |
| CACHE-101..106 | Stale alerts labeled and on Review; a failed refresh stays on Review until one works; no forecast copy over 6 hours old; Clementon refresh failure |
| EXP | Delay-buffer nights: 10-49°F gets heat packs planned, below 10°F means Review; no contradictory packing text; unknown late night not green |
| HOR | Trip past the 7-day forecast says how far the forecast reaches |
| HIST | Peak season adds Cyber Monday-week trips to the protective estimate (TX 5, NJ 3) |
| RATE-101 | 2027 rate warning follows the ship date |
| CI-101 | Workflow uses bash with pipefail and always keeps the results (also proven by a deliberate failing run on a temporary branch, Dec 17, 2026) |
| DELAY-201..206 | Delay-only cold: 9°F Review everywhere (no Hold tile, no 'hold heat packs fit'), 10°F packs counted, 49°F one pack, 50°F none |
| UI-201/202 | Badge shows the decision's low, and both lows when a late night is colder |
| FIN-201..203 | Pack cost pending on delay-only cold; profit pending after a failed refresh, back after recovery |
| EXP-201/202 | Unknown delay night -> Review; cold afternoon after pack life -> not green |
| PEAK-201 | Peak-season estimate explains itself on the card |
| FIN-204..211 | Each service's cost card: delay-only pending (no '0 x'), right reason (delay / refresh failed / hot and cold), profit pending when the count isn't final, no profit line when no packs |
| NBN-001..006 | Night by night on every trip: three parts (pack works / after it runs out or 'Pack outlasts the trip' / not forecast yet), chart on both cards with a key of only what's drawn, delay-only wording, 320px fit |
| TLDR-001..006 | TL;DR box: three ship days with lights, verdict, Ground vs 2nd Day Air cards, tap a day to switch, Hold case, pack line matches packaging, 320px fit |
| WX-103/104, TLDR-007..010, UI-004, UPD-001 | v2.5.1: an alert counts only for ship days whose trip it overlaps; preferred ship day and method with ★ Best; 'JSB Ground History Data' label; update bar when a newer version is published (quiet when opened as a file) |
| CACHE-201..204, VC-101..104, TLDR-101..104, BEST-101, PEAK-301/302, TIME-101/102, ALERT-101 | v2.5.2: re-checks after 5 min get fresh weather and alerts, results 30+ min old are dimmed; a stale Visual Crossing copy means Review and over 6 h isn't used; TL;DR says to change a box that can't hold enough packs; provisional TL;DR cost; 'lowest-cost' preferred wording; planner rows use their own peak-season Ground days; alert window in Eastern time on any computer |
| CACHE-205..208, DATE-101..104, BOX-201/202 | v2.5.3: freshness uses the real fetch time of each forecast and alert set (a check from saved copies keeps their old times); across midnight or days the ship-day menu updates, past days drop off, a future pick is kept; 'works' only when every other check passes |
| VC-001..004 | Visual Crossing: days past the NWS week marked 'outlook' and credited (Review), down = same as before, NWS down = Review with credit, a gap inside the NWS week filled and counted |
| ALR / TIME / UI / JS | Alert failures, Eastern-time ship days, header outage label, version notes, no script errors |

When a reviewer finds a new bug, add a test for it here first (it should fail), then fix the app until it passes.

Newer tests read the hidden decision labels on the results (`data-status`, `data-ground-tag`, `data-air-tag`, `data-preferred`, `data-complete`), so wording can improve without breaking tests.
