#!/usr/bin/env python3
"""Ship Check regression suite. Run before every release:

    python3 tests/run_tests.py index.html            # the app in this repo
    python3 tests/run_tests.py path/to/other.html    # any copy

Needs: pip install playwright && playwright install chromium
All weather, ZIP and alert lookups are simulated (no network). The simulated forecast starts on the
first ship day offered, so the suite gives the same results whatever day it runs. Prints a pass/fail
table with test IDs and exits 1 if anything fails. Dates are relative to today,
so a few checks (weekend, holidays) depend on the week the suite is run.
"""
import asyncio, sys, os
from playwright.async_api import async_playwright

MOCK = r"""
(()=>{window.__m={zip:'ok',nws:'ok',alerts:'ok',nights:7,days:null,low:38,high:50,lows:null,skipN:[],skipD:[],delay:{},alertList:[],onws:'ok',olow:55,ohigh:65,onull:'',vc:'off',vcLow:null,vcHigh:null,vcLows:null};
const mk=(org)=>{const m0=window.__m,m=org?{...m0,low:m0.olow,high:m0.ohigh,lows:null,skipN:[],skipD:[],days:null}:m0,per=[];const o0=document.querySelector('#day')&&document.querySelector('#day').options[0];const base=o0?new Date(o0.value+'T12:00:00'):new Date();base.setHours(12,0,0,0);
 for(let i=0;i<m.nights;i++){const d=new Date(base);d.setDate(d.getDate()+i);const s=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
  if((m.days==null||i<m.days)&&!m.skipD.includes(i))per.push({startTime:s+"T06:00:00-05:00",isDaytime:true,temperature:org&&m0.onull==='high'?null:m.high,name:"Day",shortForecast:"Sunny"});
  if(!m.skipN.includes(i))per.push({startTime:s+"T18:00:00-05:00",isDaytime:false,temperature:org&&m0.onull==='low'?null:(m.lows&&m.lows[i]!=null?m.lows[i]:m.low),name:"Night",shortForecast:"Clear"});}return per};
const zips={"606":["IL","Chicago","41.92","-87.65"],"941":["CA","San Francisco","37.77","-122.41"],"750":["TX","Dallas","32.78","-96.8"],"432":["OH","Columbus","39.96","-83.0"],"081":["NJ","Camden","39.93","-75.11"],"200":["DC","Washington","38.9","-77.03"],"891":["NV","Las Vegas","36.17","-115.14"],"752":["TX","Dallas","32.78","-96.8"]};
window.__calls=[];
window.fetch=async(u,opt)=>{u=String(u);window.__calls.push(u);const sig=opt&&opt.signal;const m=window.__m;
 const wait=ms=>new Promise((res,rej)=>{const t=setTimeout(res,ms);if(sig)sig.addEventListener('abort',()=>{clearTimeout(t);rej(new DOMException('abort','AbortError'))})});
 let j,ok=true,status=200;
 if(u.includes("zippopotam")){const z=u.slice(-5);if(m.delay[z])await wait(m.delay[z]);
   if(m.zip!=='ok'){ok=false;status=500;j={}}else{const r=zips[z.slice(0,3)];j={places:[{"state abbreviation":r[0],"place name":r[1],latitude:r[2],longitude:r[3]}]}}}
 else if(u.includes("/points/39.8115")){if(m.onws!=='ok'){ok=false;status=503;j={}}else j={properties:{forecast:"https://api.weather.gov/fco"}}}
 else if(u.includes("/points/")){if(m.nws!=='ok'){ok=false;status=503;j={}}else j={properties:{forecast:"https://api.weather.gov/fc"}}}
 else if(u.endsWith("/fco")){if(m.onws!=='ok'){ok=false;status=503;j={}}else j={properties:{periods:mk(true)}}}
 else if(u.endsWith("/fc")){if(m.nws!=='ok'){ok=false;status=503;j={}}else j={properties:{periods:mk()}}}
 else if(u.includes("visualcrossing")){if(m.vc!=='ok'){ok=false;status=503;j={}}else{const o0=document.querySelector('#day')&&document.querySelector('#day').options[0];const base=o0?new Date(o0.value+'T12:00:00'):new Date();const days=[];
   for(let i=0;i<15;i++){const d=new Date(base);d.setDate(d.getDate()+i);const s=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
    const lo=i>0&&m.vcLows&&m.vcLows[i-1]!=null?m.vcLows[i-1]:(m.vcLow!=null?m.vcLow:m.low);days.push({datetime:s,tempmax:m.vcHigh!=null?m.vcHigh:m.high,tempmin:lo})}j={days}}}
 else {if(m.alerts!=='ok'){ok=false;status=503;j={}}else j={features:m.alertList}}
 return {ok,status,json:async()=>j}}})();
"""

RESULTS = []

def check(tid, name, cond, detail=""):
    RESULTS.append((tid, name, bool(cond), "" if cond else detail[:300]))

async def safe(pg, js):
    try: return await pg.evaluate(js)
    except Exception as e: return "error: " + str(e).splitlines()[0][:120]

class App:
    def __init__(s, pg): s.pg = pg
    async def txt(s, sel):
        if not await s.pg.query_selector(sel): return ""
        return await s.pg.evaluate(f"(()=>{{const e=document.querySelector('{sel}');return e&&!e.hidden&&e.offsetParent!==null?e.innerText:''}})()")
    async def setm(s, **m):
        await s.pg.evaluate("m=>{Object.assign(window.__m,m);try{localStorage.removeItem('jsb-shipcheck-cache-v1')}catch(e){}}", m)
    async def reset(s):
        await s.setm(zip="ok", nws="ok", alerts="ok", nights=7, days=None, low=38, high=50, lows=None, skipN=[], skipD=[], delay={}, alertList=[], onws="ok", olow=55, ohigh=65, onull="", vc="off", vcLow=None, vcHigh=None, vcLows=None)
        await s.pg.evaluate("(()=>{const c=document.getElementById('cw');c.value='u5';c.dispatchEvent(new Event('change'))})()")
        await s.pg.fill("#buf", "24"); await s.pg.dispatch_event("#buf", "change")
        await s.pg.click("#clr")
    async def check_ship(s, zip=None, st=None, day=0, man=None, wait=800, **m):
        await s.reset(); await s.setm(**m)
        if zip: await s.pg.fill("#zip", zip)
        if st: await s.pg.select_option("#st", st)
        if man is not None: await s.pg.fill("#man", str(man))
        await s.pg.select_option("#day", index=day)
        await s.pg.click("button.go"); await s.pg.wait_for_timeout(wait)
    async def setbuf(s, v):
        await s.pg.fill("#buf", v); await s.pg.dispatch_event("#buf", "change"); await s.pg.wait_for_timeout(300)
    async def view(s):
        return {k: await s.txt(v) for k, v in dict(flag="#flag", place="#place", verdict="#verdict", methods="#methods",
                zipwarn="#zipwarn", alerts="#alist", cost="#ctab", cdet="#cdet", msg="#msg", mode="#mode").items()}
    async def tags(s):
        """{'GROUND': 'Suggested Arrives first', 'AIR': ''} from each card's own heading"""
        h = await s.pg.eval_on_selector_all("#methods article h3", "e=>e.map(x=>[...x.querySelectorAll('.tag')].map(t=>t.textContent).join(' '))")
        return {"GROUND": h[0] if h else "", "AIR": h[1] if len(h) > 1 else ""}
    async def calls(s):
        return len(await s.pg.evaluate("window.__calls"))

import datetime as _dtb
BASE_DAY = _dtb.datetime(2027, 4, 13, 14, 0, tzinfo=_dtb.timezone.utc)

async def main(path):
    url = "file://" + os.path.abspath(path)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1100, "height": 1200})
        # v2.4.1: the general suite runs on a fixed ordinary (non-peak, no-holiday) date, Tue Apr 13, 2027 10 AM ET,
        # so results don't change with the season the suite happens to run in. Date-specific tests set their own date.
        await pg.clock.set_fixed_time(BASE_DAY)
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script(MOCK); await pg.goto(url); await pg.wait_for_timeout(300)
        a = App(pg)
        days = await pg.eval_on_selector_all("#day option", "o=>o.map(x=>x.textContent)")
        wed = next((i for i, d in enumerate(days) if d.startswith("Wed")), 0)
        tue = next((i for i, d in enumerate(days) if d.startswith("Tue")), 0)

        # ---------- weather
        await a.check_ship(zip="60614", nws="fail"); v = await a.view()
        check("WX-001", "No weather -> Unknown, no OK", "Weather unavailable" in v["flag"] and "Don't ship on this check alone" in v["verdict"], v["flag"] + " | " + v["verdict"])
        check("UI-001", "Header shows NWS outage", "unavailable" in v["mode"].lower(), v["mode"])
        await a.check_ship(zip="60614", nights=2, low=38); v = await a.view()
        check("WX-002", "Missing nights -> incomplete, minimum packs", "incomplete" in v["flag"] and "\u2265" in v["methods"] and "so far" in v["verdict"], v["flag"] + " | " + v["verdict"])
        check("UI-002", "Header back to live after a good check", "unavailable" not in v["mode"].lower(), v["mode"])
        await a.check_ship(zip="60614", days=0, low=55, high=60); v = await a.view()
        check("WX-003", "Missing days -> no final 'insulation alone' advice", "Insulation alone is fine" not in v["verdict"] and "review heat exposure" in v["verdict"] and "Days 0/" in v["methods"], v["verdict"])
        await a.check_ship(zip="60614", low=35, high=96); v = await a.view()
        check("WX-004", "35F / 96F -> Mixed, packs review, cost provisional", "Mixed" in v["flag"] and "review" in v["methods"] and "provisional" in v["cdet"] and "No heat packs" not in v["verdict"], v["flag"] + " | " + v["verdict"])
        await a.check_ship(zip="60614", low=5, high=20); v = await a.view()
        check("WX-005", "Both methods below 10F -> hold, no Air advice", "Hold the order" in v["verdict"] and "use 2nd Day Air" not in v["verdict"] and "Review 2nd Day Air" not in v["verdict"], v["verdict"])
        await a.check_ship(zip="60614", nights=2, days=2, low=72, high=96); v = await a.view()
        check("WX-006", "Heat, incomplete forecast -> no packing instruction", "no packing instruction" in v["verdict"] and "No heat packs" not in v["verdict"], v["verdict"])
        await a.check_ship(zip="60614", low=72, high=96); v = await a.view()
        check("WX-007", "Heat, complete -> Hot, no packs", v["flag"].startswith("Heat") and "No heat packs" in v["verdict"], v["verdict"])
        await a.check_ship(zip="60614", low=38, high=50); v = await a.view()
        check("WX-008", "Normal cold -> Cold with estimate", v["flag"].startswith("Cold") and "Estimated heat pack need" in v["verdict"], v["verdict"])
        await a.check_ship(zip="60614", low=45, high=96, man=45, nights=7); v = await a.view()
        check("WX-009", "Forecast-low override keeps live highs", "Your low" in v["flag"] and "96" in v["methods"], v["flag"])

        # ---------- ZIP
        await a.reset(); await a.setm(zip="fail"); await pg.fill("#zip", "94103"); await pg.click("button.go"); await pg.wait_for_timeout(800); v = await a.view()
        check("ZIP-001", "Failed lookup -> wait for her choice", "Retry ZIP" in v["zipwarn"] and "Weather unavailable" in v["flag"], v["zipwarn"])
        await pg.click("#zuse"); await pg.wait_for_timeout(800); v = await a.view()
        check("ZIP-002", "Stand-in used only when chosen", "stand-in" in v["place"], v["place"])
        await pg.fill("#zip", "60614"); await pg.wait_for_timeout(100)
        hid = await pg.evaluate("document.getElementById('zipwarn').hidden")
        await pg.click("button.go"); await pg.wait_for_timeout(800); v = await a.view()
        check("ZIP-003", "Stand-in approval tied to one ZIP", hid and "stand-in" not in v["place"] and "Retry ZIP" in v["zipwarn"], v["place"] + " | " + v["zipwarn"][:80])
        await a.reset(); await a.setm(delay={"43215": 1200})
        await pg.fill("#zip", "43215"); await pg.click("button.go"); await pg.wait_for_timeout(150)
        await pg.fill("#zip", "94103"); await pg.wait_for_timeout(1600); v = await a.view()
        check("ZIP-004", "ZIP edited during a check -> old result discarded", "Columbus" not in v["place"] and "Inputs changed" in v["msg"], v["place"] + " | " + v["msg"])
        await a.reset(); await a.setm(delay={"75201": 1200})
        await pg.fill("#zip", "75201"); await pg.click("button.go"); await pg.wait_for_timeout(100)
        await pg.fill("#zip", "43215"); await pg.click("button.go"); await pg.wait_for_timeout(1800); v = await a.view()
        check("ZIP-005", "Newer check wins over a slower older one", "Columbus" in v["place"], v["place"])
        await a.reset(); await a.setm(delay={"75201": 1200})
        await pg.fill("#zip", "75201"); await pg.click("button.go"); await pg.wait_for_timeout(100); await pg.click("#clr"); await pg.wait_for_timeout(1600)
        check("ZIP-006", "Clear during a check -> nothing shown", await pg.evaluate("document.getElementById('res').hidden"))
        await a.check_ship(zip="60614"); await pg.select_option("#day", index=1); await pg.wait_for_timeout(100)
        check("ZIP-007", "Changing ship day marks results as old", "stale" in await pg.evaluate("document.getElementById('res').className"))

        # ---------- shipping method
        await a.check_ship(zip="08108", lows=[55, 5, 5, 5, 5, 5, 5], low=5, high=60, day=0); await a.setbuf("0"); v = await a.view()
        t = await a.tags()
        check("SHIP-001", "Ground faster than Air -> recognize Ground", "stick with Ground" in v["verdict"] and "Suggested" in t["GROUND"] and "Arrives first" in t["GROUND"] and "Hold" in t["AIR"], str(t) + " | " + v["verdict"])
        await a.check_ship(zip="08108", low=35, high=96, day=0); v = await a.view()
        check("SHIP-002", "Mixed risk near home doesn't call Air shorter", "shorter trip" not in v["verdict"] and "won't shorten" in v["verdict"], v["verdict"])
        await pg.fill("#buf", "48"); await pg.dispatch_event("#buf", "change")
        await a.setm(low=38, high=55, nights=14); await pg.click("#clr"); await pg.fill("#zip", "94103"); await pg.select_option("#day", index=tue)
        await pg.fill("#buf", "72"); await pg.dispatch_event("#buf", "change"); await pg.click("button.go"); await pg.wait_for_timeout(800); v = await a.view()
        check("SHIP-003", "Both trips have a cold night after the pack runs out (72-h buffer) -> earlier day or hold", "earlier ship day or hold" in v["verdict"], v["verdict"])
        await a.check_ship(zip="75201", low=38, high=50); v = await a.view()
        t = await a.tags()
        check("SHIP-004", "Ground (TX, 4 protective days) has a cold night after pack life, Air fits -> suggest Air", "stays within pack life" in v["verdict"] and "Suggested" in t["AIR"], str(t) + " | " + v["verdict"])
        await a.check_ship(zip="60614", low=38, high=50, day=wed); v = await a.view()
        check("SHIP-005", "Midweek ship to a 3-day state flags weekend in hub", "weekend" in v["methods"], v["methods"][:200])

        # ---------- cost
        await a.check_ship(zip="60614"); await pg.select_option("#cw", "o5"); await pg.fill("#cwx", "75"); await pg.wait_for_timeout(200); v = await a.view()
        check("COST-001", "Weight over 70 lb rejected", "5 to 70 lb" in v["cdet"], v["cdet"][:120])
        await pg.select_option("#cw", "u5")
        await a.check_ship(zip="60614", nights=1, low=55, high=60); v = await a.view()
        check("COST-002", "Unknown pack need -> pending", "pending" in v["cdet"] and "+ packs" in v["cost"], v["cdet"][:200])

        # ---------- buffer
        await a.check_ship(zip="60614", low=38, high=50); n0 = await a.calls(); v0 = (await a.view())["verdict"]
        await pg.fill("#buf", "72"); await pg.dispatch_event("#buf", "change"); await pg.wait_for_timeout(200); v = await a.view()
        check("BUF-001", "Buffer change recalculates, no new lookups", v["verdict"] != v0 and "72-hour delay buffer" in v["verdict"] and await a.calls() == n0, v["verdict"])
        await a.reset(); await a.setm(zip="fail"); await pg.fill("#zip", "94103"); await pg.click("button.go"); await pg.wait_for_timeout(800)
        await pg.fill("#zip", "9410"); await pg.fill("#buf", "30"); await pg.dispatch_event("#buf", "change"); await pg.wait_for_timeout(200)
        check("BUF-002", "Buffer change doesn't bring back an old ZIP prompt", await pg.evaluate("document.getElementById('zipwarn').hidden"))
        await pg.fill("#buf", "24"); await pg.dispatch_event("#buf", "change")
        hrs = await safe(pg, "(()=>{const P={hours:91};return evalMethod({low:38,high:50,nightsCovered:true,daysCovered:true},P,5).lifeOver})()")
        check("BUF-003", "Exactly 96 hours counts as at or past pack life", hrs is True, str(hrs))

        # ---------- v2.2.2: green Suggested must be earned (reviewer round 3)
        import datetime as _dt0; FUT = "2099-01-01T18:00:00-06:00"
        ALERT = [{"properties": {"event": "Winter Storm Warning", "ends": FUT, "severity": "Severe", "headline": "Winter Storm Warning"}}]
        await a.check_ship(zip="75201", low=38, high=50, skipN=[0, 1], skipD=[0, 1, 2]); t = await a.tags(); v = await a.view()
        check("SHIP-101", "Air shorter, zero Air forecast -> no green", "Suggested" not in t["AIR"] and "Review" in t["AIR"] and "no forecast for the Air trip" in v["verdict"], str(t) + " | " + v["verdict"])
        await a.check_ship(zip="08108", days=0, low=55, high=60); t = await a.tags()
        check("SHIP-102", "Ground faster, missing daytime highs -> Review", "Review" in t["GROUND"] and "Suggested" not in t["GROUND"], str(t))
        await a.check_ship(zip="08108", low=35, high=96); t = await a.tags()
        check("SHIP-103", "Ground faster, mixed risk -> Review", "Review" in t["GROUND"] and "Suggested" not in t["GROUND"], str(t))
        await a.check_ship(zip="75201", low=38, high=50, skipD=[2]); t = await a.tags()
        check("SHIP-104", "Air shorter, partial Air forecast -> Review", "Review" in t["AIR"] and "Suggested" not in t["AIR"], str(t))
        await a.check_ship(zip="60614", low=55, high=70); t = await a.tags()
        check("SHIP-105", "Complete acceptable forecast -> preferred service green", "Suggested" in t["GROUND"] and "Suggested" not in t["AIR"], str(t))
        await a.check_ship(zip="20001", low=55, high=70, day=0); t = await a.tags(); v = await a.view()
        same = await pg.eval_on_selector_all("#methods article dd:nth-of-type(2)", "e=>e.map(x=>x.textContent)")
        check("SHIP-106", "Equal arrival -> no speed advantage claimed", len(set(same)) == 1 and "Arrives first" not in t["GROUND"] + t["AIR"] and "arrives first" not in v["verdict"].lower() and "before Ground" not in v["verdict"], str(same) + str(t) + v["verdict"])
        await a.check_ship(zip="60614", low=55, high=70, alertList=ALERT); t = await a.tags()
        check("WX-101", "Active alert, fine temperatures -> Review", "Review" in t["GROUND"] and "Suggested" not in t["GROUND"], str(t))
        await a.check_ship(zip="60614", low=55, high=70, alerts="fail"); t = await a.tags()
        check("WX-102", "Alert lookup failed, complete forecast -> Review", "Review" in t["GROUND"] and "Suggested" not in t["GROUND"], str(t))
        await a.reset(); await a.setm(zip="fail", low=55, high=70); await pg.fill("#zip", "94103"); await pg.click("button.go"); await pg.wait_for_timeout(800)
        await pg.click("#zuse"); await pg.wait_for_timeout(800); t = await a.tags(); v = await a.view()
        check("ZIP-101", "Stand-in city, fine weather -> provisional (Review)", "stand-in" in v["place"] and "Stand-in forecast" in v["zipwarn"] and "Suggested" not in t["GROUND"] + t["AIR"], str(t))
        await a.check_ship(zip="75201", low=38, high=50); t0 = await a.tags()
        await pg.fill("#buf", "72"); await pg.dispatch_event("#buf", "change"); await pg.wait_for_timeout(200); t = await a.tags()
        check("BUF-101", "Bigger buffer puts a cold night after Air's pack life -> re-evaluated", "Suggested" in t0["AIR"] and "Suggested" not in t["AIR"] and "Review" in t["AIR"], str(t0) + " -> " + str(t))
        await pg.fill("#buf", "24"); await pg.dispatch_event("#buf", "change")
        await a.check_ship(zip="60614", low=15, high=30); await pg.click("#cbtn button[data-b='L']"); await pg.wait_for_timeout(200); v = await a.view()
        check("COST-101", "Box too small for the packs needed -> packaging note", "more packs than this box holds" in v["cdet"], v["cdet"][:200])
        await pg.click("#cbtn button[data-b='M']"); await pg.wait_for_timeout(200); v = await a.view()
        check("COST-102", "Switching box resolves it -> note re-evaluated", "more packs than this box holds" not in v["cdet"], v["cdet"][:200])

        # ---------- v2.3: Clementon pickup weather
        await a.check_ship(zip="60614", low=55, high=70, olow=28); t = await a.tags(); v = await a.view()
        check("ORG-001", "(= reviewer ORG-105) Cold first night in Clementon -> heat packs, named, shown as night 1 of the timeline", "Clementon" in v["verdict"] and "28\u00b0 first night" in v["methods"], v["verdict"][:200])
        await a.check_ship(zip="60614", low=55, high=70, ohigh=95); t = await a.tags(); v = await a.view()
        check("ORG-002", "(= reviewer ORG-106) Hot pickup afternoon in Clementon -> heat flagged", "Clementon" in v["verdict"] and "95" in v["verdict"] and "Suggested" not in t["GROUND"] + t["AIR"], v["verdict"][:200])
        await a.check_ship(zip="60614", low=55, high=70, onws="fail"); t = await a.tags(); v = await a.view()
        check("ORG-003", "Clementon forecast unavailable -> no green, says so", "Clementon" in v["verdict"] and "Suggested" not in t["GROUND"] + t["AIR"], v["verdict"][:200])
        await a.check_ship(zip="60614", low=55, high=70); t = await a.tags(); v = await a.view()
        check("ORG-004", "Mild Clementon weather -> no change (green still earned)", "Suggested" in t["GROUND"] and "Clementon" in v["methods"], str(t))

        # ---------- v2.3: heat pack settings + profit
        if not await pg.query_selector("#ptype"):
            for tid in ["PACK-001", "PACK-003", "PACK-002", "PACK-004"]: check(tid, "Heat pack settings", False, "no pack-type setting (#ptype)")
        else:
          await pg.select_option("#ptype", "96"); await pg.wait_for_timeout(100)
          await a.check_ship(zip="60614", low=38, high=50, day=0); v96 = (await a.view())["verdict"]
          await pg.select_option("#ptype", "72"); await pg.wait_for_timeout(300); v72 = (await a.view())["verdict"]; c72 = (await a.view())["cdet"]
          check("PACK-001", "72-hour pack setting changes pack-life math", "72-hour" in v72 and "72-hour" not in v96, v72[:200])
          check("PACK-003", "Switching to 72-hour uses its own pack cost ($3.20)", "$3.20" in c72, c72[:300])
          await pg.select_option("#ptype", "96"); await pg.wait_for_timeout(300); v = await a.view()
          check("PACK-002", "Cost shows $3.50 packs, $6 charge and profit after fees", "$3.50" in v["cdet"] and "$6.00" in v["cdet"] and "profit" in v["cdet"].lower(), v["cdet"][:400])
          await pg.fill("#pcost", "3"); await pg.dispatch_event("#pcost", "change"); await pg.reload(); await pg.wait_for_timeout(400)
          kept = await pg.input_value("#pcost"); typ = await pg.input_value("#ptype")
          check("PACK-004", "Pack type and cost are remembered", kept in ("3", "3.00") and typ == "96", f"cost={kept} type={typ}")
          await pg.evaluate("(()=>{const e=document.getElementById('pcost');e.value='3.50';e.dispatchEvent(new Event('change'))})()")

        # ---------- v2.3: selected box capacity (reviewer round 4)
        await a.check_ship(zip="60614", low=15, high=30); await pg.click("#cbtn button[data-b='L']"); await pg.wait_for_timeout(200)
        pk = await a.txt("#pkg")
        check("BOX-101", "Selected box can't hold enough packs -> packaging review up top", "review" in pk.lower() and "L box" in pk, pk)
        await pg.click("#cbtn button[data-b='M']"); await pg.wait_for_timeout(200); pk = await a.txt("#pkg")
        check("BOX-102", "Switching to a box that works clears it", "review" not in pk.lower() and "M box" in pk, pk)
        await pg.fill("#cL", "24"); await pg.fill("#cW", "18"); await pg.fill("#cH", "18"); await pg.dispatch_event("#cH", "input"); await pg.wait_for_timeout(200)
        await pg.click("#cbtn button[data-b='C']"); await pg.wait_for_timeout(200); pk = await a.txt("#pkg")
        check("BOX-103", "Custom box that can't hold enough packs -> review", "review" in pk.lower() and "Custom" in pk, pk)
        await pg.click("#cclr"); await pg.wait_for_timeout(100)
        await a.check_ship(zip="60614", low=5, high=20); t = await a.tags(); pk = await a.txt("#pkg")
        check("BOX-104", "Too cold for any box -> no green, packaging says hold", "Suggested" not in t["GROUND"] + t["AIR"] and "hold" in pk.lower(), pk + str(t))

        # ---------- v2.3.1: reviewer round 5
        await a.check_ship(zip="60614", low=60, high=75, onws="fail"); v = await a.view(); pk = await a.txt("#pkg")
        check("ORG-101", "Clementon missing, destination warm -> no definitive packing OK", "Insulation alone is fine" not in v["verdict"] and "Clementon" in v["verdict"] and "OK" not in pk, v["verdict"][:200] + " | " + pk)
        await a.check_ship(zip="60614", nws="fail", man=60, olow=5, ohigh=70); v = await a.view(); t = await a.tags()
        check("ORG-102", "Buyer forecast down, typed 60F, Clementon 5F -> hold", "Hold" in t["GROUND"] and "hold" in v["verdict"].lower() and "No heat pack" not in v["verdict"], v["verdict"][:200] + str(t))
        await a.check_ship(zip="60614", low=55, high=70, onull="low"); v = await a.view(); t = await a.tags()
        check("ORG-103", "Clementon low blank -> incomplete, never 0F", "incomplete" in v["flag"].lower() and not __import__("re").search(r"(?<![\d.])0\u00b0F", v["methods"] + v["verdict"]) and "Suggested" not in t["GROUND"], v["flag"] + " | " + str(t))
        await a.check_ship(zip="60614", low=55, high=70, onull="high"); v = await a.view(); t = await a.tags()
        check("ORG-104", "Clementon high blank -> incomplete", "incomplete" in v["flag"].lower() and "Suggested" not in t["GROUND"], v["flag"] + " | " + str(t))
        await a.check_ship(zip="08108", low=55, high=65); pk1 = await a.txt("#pkg")
        await a.reset(); await a.setm(low=5, high=20); await pg.select_option("#st", "AK"); await pg.click("button.go"); await pg.wait_for_timeout(800); pk = await a.txt("#pkg")
        check("PKG-101", "Warm NJ then freezing Alaska -> packaging updates to hold", "OK" in pk1 and "hold" in pk.lower() and "OK" not in pk, pk1 + " -> " + pk)
        await a.check_ship(zip="60614", low=55, high=65); await pg.select_option("#cw", "o5"); await pg.fill("#cwx", "75"); await pg.dispatch_event("#cwx", "input")
        await a.setm(low=5, high=20); await pg.click("button.go"); await pg.wait_for_timeout(800); pk = await a.txt("#pkg")
        check("PKG-102", "Invalid weight doesn't freeze the packaging line", "hold" in pk.lower() and "OK" not in pk, pk)
        await pg.evaluate("(()=>{const c=document.getElementById('cw');c.value='u5';c.dispatchEvent(new Event('change'))})()")
        await a.check_ship(zip="60614", lows=[55, 55, 5, 5, 5, 5, 5], low=5, high=60); await a.setbuf("0"); pk = await a.txt("#pkg"); t = await a.tags()
        gl = pk.split("2nd Day Air")[0] if "2nd Day Air" in pk else pk; al = pk.split("2nd Day Air")[1] if "2nd Day Air" in pk else ""
        check("PKG-103", "Ground hold, Air fine -> packaging shown for each service", "hold" in gl.lower() and "OK" in al and "Hold" in t["GROUND"], pk + str(t))
        await a.check_ship(zip="60614", lows=[38, 38, 38, 20, 20, 20, 20], low=20, high=45); await pg.click("#cbtn button[data-b='M']"); await pg.wait_for_timeout(200); pk = await a.txt("#pkg")
        gl = pk.split("2nd Day Air")[0]; al = pk.split("2nd Day Air")[1] if "2nd Day Air" in pk else ""
        check("PKG-104", "Air's own pack count shown (M box: Ground 2, Air 1)", "2 heat packs" in gl and "1 heat pack" in al, pk)
        await a.reset(); await a.setm(low=55, high=65); await pg.select_option("#st", "AK"); await pg.click("button.go"); await pg.wait_for_timeout(800); pk = await a.txt("#pkg")
        check("PKG-105", "No UPS zone (Alaska) -> packaging still evaluated", "OK" in pk and "no heat packs" in pk.lower(), pk)
        if await pg.query_selector("#ptype"):
            await a.check_ship(zip="60614", low=26, high=45); await pg.click("#cbtn button[data-b='L']"); await pg.wait_for_timeout(200); v = await a.view()
            check("FIN-101", "Two 96-hour packs -> $3.82 after platform fees, 32% margin", "$3.82" in v["cdet"] and "after platform fees" in v["cdet"].lower() and "32%" in v["cdet"], v["cdet"][-500:])
            await pg.select_option("#ptype", "72"); await pg.wait_for_timeout(300); c72 = (await a.view())["cdet"]
            check("FIN-102", "Two 72-hour packs -> $4.42", "$4.42" in c72, c72[-400:])
            await pg.fill("#pcost", "2.8"); await pg.dispatch_event("#pcost", "change"); await pg.select_option("#ptype", "96"); await pg.wait_for_timeout(150)
            c96 = await pg.input_value("#pcost"); await pg.select_option("#ptype", "72"); await pg.wait_for_timeout(150); c72b = await pg.input_value("#pcost")
            check("FIN-103", "Each pack type keeps its own cost", c96 == "3.50" and c72b == "2.80", f"96={c96} 72={c72b}")
            await pg.fill("#pcost", "3.2"); await pg.dispatch_event("#pcost", "change"); await pg.select_option("#ptype", "96"); await pg.wait_for_timeout(150)
            await pg.fill("#pfee", "0"); await pg.dispatch_event("#pfee", "change"); await pg.wait_for_timeout(200); v = await a.view()
            check("FIN-104", "Zero platform fee -> full $12.00 kept, $5.00 profit", "$12.00" in v["cdet"] and "$5.00" in v["cdet"], v["cdet"][-400:])
            await pg.fill("#pfee", "9.8"); await pg.dispatch_event("#pfee", "change")
        got = {}
        for stc in ["VA", "IA"]:
            await a.reset(); await pg.select_option("#st", stc); await pg.click("button.go"); await pg.wait_for_timeout(700)
            got[stc] = await pg.eval_on_selector_all("#methods article:first-child dd", "e=>e.map(x=>x.textContent).join(' | ')")
        check("TRANSIT-002", "VA and IA back to 2 days, card shows her history (VA 1-4 days, 4 trips)", got["VA"].split(" | ")[2].startswith("2") and got["IA"].split(" | ")[2].startswith("2") and "4 trips" in got["VA"], str(got)[:300])

        # ---------- v2.3.2: reviewer round 6
        async def res_attr(k):
            return await pg.evaluate(f"(document.getElementById('res').dataset['{k}'])||''")
        await a.check_ship(zip="08108", low=55, high=65, ohigh=96); pk = await a.txt("#pkg"); gt = await res_attr("groundTag")
        check("PKG-106", "Service Review for heat -> packaging never says suggested", "SUGGESTED" not in pk and "REVIEW" in pk and gt == "REVIEW", pk + " | tag=" + gt)
        await a.check_ship(zip="08108", low=55, high=65, onws="fail"); pk = await a.txt("#pkg")
        check("PKG-107", "Clementon missing -> packaging pending, no suggestion", "SUGGESTED" not in pk and "pending" in pk.lower(), pk)
        await a.check_ship(zip="60614", low=5, high=20); pk = await a.txt("#pkg"); gt = await res_attr("groundTag")
        check("PKG-108", "Service on hold -> packaging says (hold), never suggested", "SUGGESTED" not in pk and "HOLD" in pk and gt == "HOLD", pk + " | tag=" + gt)
        await a.check_ship(zip="60614", low=55, high=70, alertList=ALERT); pk = await a.txt("#pkg")
        check("PKG-109", "Active weather alert -> packaging shows the service review", "SUGGESTED" not in pk and "REVIEW" in pk and "alert" in pk, pk)
        await a.check_ship(zip="60614", low=60, high=75, onws="fail"); v = await a.view()
        check("FIN-105", "Clementon missing, warm buyer -> heat pack cost pending", "pending" in v["cdet"].lower() and "none needed" not in v["cdet"].lower(), v["cdet"][:300])
        await a.check_ship(zip="60614", low=38, high=50, onws="fail"); v = await a.view()
        check("FIN-106", "Clementon missing, cold buyer -> minimum cost only (at least)", "at least" in v["cdet"].lower(), v["cdet"][:300])
        check("FIN-107", "Pack count not final -> no definitive profit", "profit after platform fees" not in v["cdet"].lower() or "pending" in v["cdet"].lower().split("profit after platform fees")[1][:40], v["cdet"][-300:])
        if await pg.query_selector("#pchg"):
            await a.check_ship(zip="60614", low=26, high=45); await pg.fill("#pchg", "0"); await pg.dispatch_event("#pchg", "change"); await pg.wait_for_timeout(200); v = await a.view()
            check("FIN-108", "Zero buyer charge -> no NaN/Infinity margin", not any(x in v["cdet"] for x in ("NaN", "Infinity")) and "-$" in v["cdet"], v["cdet"][-300:])
            await pg.fill("#pchg", "6"); await pg.dispatch_event("#pchg", "change")
        import re as _re, json as _json
        html = open(path, encoding="utf-8").read()
        mh = _re.search(r"const HIST=(\{.*?\});", html); mm = _re.search(r"const HIST_META=(\{.*?\});", html)
        if mh and mm:
            H = _json.loads(mh.group(1)); MT = _json.loads(mm.group(1)); ground = sum(v[0] for v in H.values())
            others = sum(v for k, v in MT.items() if k not in ("measured", "ground"))
            check("DATA-001", "History reconciles: Ground trips + other services = measured", ground == MT["ground"] and ground + others == MT["measured"], f"ground={ground} meta={MT}")
        else:
            check("DATA-001", "History reconciles: Ground trips + other services = measured", False, "no HIST_META in app")
        await a.reset(); await pg.select_option("#st", "GA"); await pg.click("button.go"); await pg.wait_for_timeout(700)
        gcard = await pg.eval_on_selector_all("#methods article:first-child", "e=>e.map(x=>x.innerText).join(' ')")
        check("DATA-002", "Estimate outside JSB Ground History Data -> flagged on the card", "outside jsb ground history data" in gcard.lower(), gcard[:300])
        import datetime as _dt
        UTC = _dt.timezone.utc
        async def frozen(when, width=1100, setup=None, zip_="60614", buf="12", day=0):
            ctx = await b.new_context(viewport={"width": width, "height": 1000}); pf = await ctx.new_page()
            await pf.clock.set_fixed_time(when); await pf.add_init_script(MOCK); await pf.goto(url); await pf.wait_for_timeout(300)
            if setup: await pf.evaluate("m=>Object.assign(window.__m,m)", setup)
            await pf.fill("#buf", buf); await pf.dispatch_event("#buf", "change")
            await pf.fill("#zip", zip_); await pf.select_option("#day", index=day); await pf.click("button.go"); await pf.wait_for_timeout(900)
            dd = " | ".join(await pf.eval_on_selector_all("#methods article:first-child dd", "e=>e.map(x=>x.textContent)"))
            opts = await pf.eval_on_selector_all("#day option", "o=>o.map(x=>x.textContent)")
            await ctx.close(); return dd, opts
        MON = _dt.datetime(2027, 3, 8, 15, 0, tzinfo=UTC)  # Mon Mar 8, 2027, 10 AM Eastern
        g12, _ = await frozen(MON, buf="12"); g24, _ = await frozen(MON, buf="24")
        check("BUF-005", "(= reviewer TIME-003) Frozen Monday, 12-hour buffer, 3-day Ground -> about 89 h", "about 89 h" in g12, g12[:220])
        check("BUF-006", "(= reviewer TIME-004) Frozen Monday, 24-hour buffer -> about 101 h", "about 101 h" in g24, g24[:220])
        gw, _ = await frozen(_dt.datetime(2027, 3, 3, 15, 0, tzinfo=UTC))
        check("TIME-003", "Wednesday ship crosses a weekend: Mon arrival, 5 calendar days, about 137 h", "Mar 8" in gw and "about 137 h" in gw, gw[:220])
        _, o9 = await frozen(_dt.datetime(2027, 3, 9, 2, 0, tzinfo=UTC))
        check("TIME-004", "9 PM Monday in Clementon (already Tuesday in UTC) still offers Monday", o9[0].startswith("Mon") and "Mar 8" in o9[0], str(o9[:2]))
        gt, _ = await frozen(_dt.datetime(2027, 11, 22, 15, 0, tzinfo=UTC))
        check("TIME-005", "Thanksgiving in the trip: Mon Nov 22 -> IL Ground skips Thu, arrives Fri Nov 26", "Nov 26" in gt, gt[:220])
        gd, _ = await frozen(_dt.datetime(2027, 3, 10, 15, 0, tzinfo=UTC))
        check("TIME-006", "Daylight saving (Mar 14) mid-trip: Wed -> Mon Mar 15, 5 calendar days, about 137 h", "Mar 15" in gd and "about 137 h" in gd, gd[:220])
        # phones: every width checked, hold + review tiles
        for w, ids in ((320, ("MOB-001", "MOB-002")), (390, ("MOB-003", "MOB-004")), (360, ("MOB-005", None)), (430, ("MOB-006", None))):
            ctxm = await b.new_context(viewport={"width": w, "height": 800}); pm = await ctxm.new_page(); await pm.clock.set_fixed_time(BASE_DAY); await pm.add_init_script(MOCK); await pm.goto(url); await pm.wait_for_timeout(300)
            over = []; clip = []
            for setup in ({"low": 5, "high": 20}, {"low": 35, "high": 96}):
                await pm.evaluate("m=>{Object.assign(window.__m,m);localStorage.removeItem('jsb-shipcheck-cache-v1')}", setup); await pm.fill("#zip", "60614"); await pm.click("button.go"); await pm.wait_for_timeout(900)
                over.append(await pm.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
                clip += await pm.eval_on_selector_all(".packs b, .tag, .prow", "e=>e.filter(x=>x.scrollWidth>x.clientWidth+1).map(x=>x.textContent)")
            await ctxm.close()
            if ids[1]:
                check(ids[0], f"{w} px phone: no sideways scrolling", max(over) <= 0, str(over))
                check(ids[1], f"{w} px: tile, tag and packaging text fully visible", not clip, str(clip[:5]))
            else:
                check(ids[0], f"{w} px phone: no sideways scrolling, nothing clipped", max(over) <= 0 and not clip, str(over) + str(clip[:5]))
        # fixed calendar: Mon Mar 8, 2027, 10 AM Eastern
        import datetime as _dt
        ctxt = await b.new_context(); pt = await ctxt.new_page(); await pt.clock.set_fixed_time(_dt.datetime(2027, 3, 8, 15, 0, tzinfo=_dt.timezone.utc))
        await pt.add_init_script(MOCK); await pt.goto(url); await pt.wait_for_timeout(300)
        d0 = (await pt.eval_on_selector_all("#day option", "o=>o.map(x=>x.textContent)"))[0]
        await pt.fill("#zip", "60614"); await pt.click("button.go"); await pt.wait_for_timeout(900)
        arr = (await pt.eval_on_selector_all("#methods article:first-child dd", "e=>e.map(x=>x.textContent)"))[1]
        await ctxt.close()
        check("TIME-002", "Fixed calendar (Mon Mar 8, 2027): ship Mon, IL Ground arrives Thu Mar 11", d0.startswith("Mon") and "Mar 8" in d0 and "Mar 11" in arr, f"{d0} -> {arr}")

        # ---------- v2.3.3: reviewer round 7 (money checked per card)
        async def cards():
            return await pg.eval_on_selector_all("#cdet article", "e=>e.map(x=>x.innerText)")
        def profit_pending(c): return "profit after platform fees" in c.lower() and "pending" in c.lower().split("profit after platform fees")[1][:30]
        def profit_number(c): return __import__("re").search(r"profit after platform fees\s*\$\d", c.lower()) is not None
        await a.check_ship(zip="60614", low=38, high=50, days=0); cs = await cards()
        check("FIN-109", "All nights known, daytime highs missing -> cost provisional, profit pending", len(cs) == 2 and all(profit_pending(c) and "provisional" in c.lower() for c in cs), str([c[-160:] for c in cs]))
        await a.check_ship(zip="60614", low=15, high=30); await pg.click("#cbtn button[data-b='L']"); await pg.wait_for_timeout(200); cs = await cards()
        check("FIN-110", "Box too small for the packs -> profit pending, says pick another box", profit_pending(cs[0]) and "box" in cs[0].lower().split("profit after platform fees")[1], cs[0][-220:])
        await pg.click("#cbtn button[data-b='M']"); await pg.wait_for_timeout(200); cs = await cards()
        check("FIN-111", "Switch to a box that works -> profit calculated", profit_number(cs[0]), cs[0][-200:])
        await a.check_ship(zip="60614", low=38, high=50, skipN=[3], skipD=[3]); cs = await cards(); t = await a.tags()
        check("FIN-112", "Ground incomplete, Air complete -> Ground profit pending, Air calculated", profit_pending(cs[0]) and profit_number(cs[1]), str([c[-140:] for c in cs]))
        await a.check_ship(zip="60614", low=35, high=96); cs = await cards()
        check("FIN-113", "Mixed risk -> both cards provisional, profit pending", all("provisional" in c.lower() and profit_pending(c) for c in cs), str([c[-160:] for c in cs]))
        await a.check_ship(zip="08108", low=55, high=65, ohigh=96); pk = await a.txt("#pkg"); gl = pk.split("2nd Day Air")[0]
        check("PKG-110", "Ground REVIEW for heat -> row gives the reason, no plain 'OK'", "REVIEW" in gl and "OK" not in gl and "96" in gl, gl)
        await a.check_ship(zip="60614", low=5, high=20); pk = await a.txt("#pkg"); gl = pk.split("2nd Day Air")[0]
        check("PKG-111", "Hold row says hold once (no 'hold: hold')", gl.lower().count("hold") == 1 and "too cold" in gl.lower(), gl)

        # ---------- v2.4: exposure timeline, typical vs protective transit, holiday refresh, caching, rate dates
        async def frozen2(when, zip_="75201", setup=None, buf="12", st=None, saved_hol=None, click_update=False):
            ctx = await b.new_context(viewport={"width": 1100, "height": 1000}); pf = await ctx.new_page()
            await pf.clock.set_fixed_time(when); await pf.add_init_script(MOCK)
            if saved_hol is not None:
                await pf.add_init_script("localStorage.setItem('jsb-shipcheck-holidays-v1', %s)" % _json.dumps(_json.dumps(saved_hol)))
            await pf.goto(url); await pf.wait_for_timeout(300)
            if setup: await pf.evaluate("m=>Object.assign(window.__m,m)", setup)
            await pf.fill("#buf", buf); await pf.dispatch_event("#buf", "change")
            if st: await pf.select_option("#st", st)
            else: await pf.fill("#zip", zip_)
            await pf.select_option("#day", index=0); await pf.click("button.go"); await pf.wait_for_timeout(900)
            out = {"opts": await pf.eval_on_selector_all("#day option", "o=>o.map(x=>x.textContent)"),
                   "g": (await pf.eval_on_selector_all("#methods article", "e=>e.map(x=>x.innerText)") or [""])[0],
                   "data": await pf.evaluate("Object.assign({}, document.getElementById('res').dataset)"),
                   "v": await pf.evaluate("(document.getElementById('verdict')||{}).innerText||''"),
                   "cost": await pf.evaluate("(document.getElementById('cost')||{}).innerText||''")}
            if click_update:
                await pf.click("#hupd"); await pf.wait_for_timeout(400)
                out["opts2"] = await pf.eval_on_selector_all("#day option", "o=>o.map(x=>x.textContent)")
                out["g2"] = (await pf.eval_on_selector_all("#methods article", "e=>e.map(x=>x.innerText)") or [""])[0]
            await ctx.close(); return out
        MON8 = _dt.datetime(2027, 3, 8, 15, 0, tzinfo=UTC)
        r = await frozen2(MON8, setup={"lows": [30, 60, 60, 60, 60, 60, 60], "low": 60, "high": 70})
        check("TL-001", "Long trip, cold only night 1 (inside pack life) -> green allowed, timeline shown", r["data"].get("groundTag") == "SUGGESTED" and "While the pack works" in r["g"] and "Covered" in r["g"], str(r["data"]) + " | " + r["g"][:300])
        check("TL-002", "Same trip keeps the conservative note: runs past pack life, but no cold night after it", "past" in r["g"].lower() and "96" in r["g"], r["g"][:400])
        r = await frozen2(MON8, setup={"lows": [60, 60, 60, 60, 30, 60, 60], "low": 60, "high": 70})
        check("TL-003", "Cold night after the pack runs out -> Ground not green (Air suggested instead)", r["data"].get("groundTag") != "SUGGESTED" and r["data"].get("preferred") in ("AIR", "HOLD"), str(r["data"]) + " | " + r["g"][:300])
        r = await frozen2(MON8, setup={"nights": 4, "low": 60, "lows": [30, 60, 60, 60], "high": 70})
        check("TL-004", "Night after pack life not in the forecast -> not green", r["data"].get("groundTag") != "SUGGESTED", str(r["data"]))
        r = await frozen2(MON8, setup={"low": 60, "high": 70})
        check("TR-001", "Texas: typical 3, protective 4, history 2-5 days, 8 trips, preliminary", all(x in r["g"] for x in ("3 typical", "4 protective", "8 trips")) and "preliminary" in r["g"].lower(), r["g"][:400])
        check("TR-002", "Typical sets the arrival, protective sets heat pack time (Mon Mar 8: arrives Thu Mar 11, plan for Fri Mar 12, about 113 h)", "Mar 11" in r["g"] and "Mar 12" in r["g"] and "about 113 h" in r["g"], r["g"][:400])
        r = await frozen2(MON8, zip_="89101", setup={"low": 60, "high": 70})
        check("TR-003", "Nevada: typical 3, protective 5 (no change until more data)", "3 typical" in r["g"] and "5 protective" in r["g"], r["g"][:300])
        r = await frozen2(MON8, st="GA", setup={"low": 60, "high": 70})
        check("TR-004", "Georgia (1 trip): reference estimate, 'very low' confidence", "very low" in r["g"].lower(), r["g"][:300])
        r = await frozen2(MON8, st="AZ", setup={"low": 60, "high": 70})
        check("TR-005", "Arizona (3 trips): 'low' confidence", "confidence: low" in r["g"].lower() or "\u00b7 low" in r["g"].lower(), r["g"][:300])
        stale_hol = {"holidays": [], "peaks": [], "valid_through": "2028-06-30", "updated": "2026-01-01"}
        r = await frozen2(_dt.datetime(2027, 11, 22, 15, 0, tzinfo=UTC), zip_="60614", setup={"low": 60, "high": 70}, saved_hol=stale_hol, click_update=True)
        check("HOL-001", "Outdated holiday list: Update fixes the trip without a reload (Thanksgiving: Nov 25 -> Nov 26)", "Nov 25" in r["g"] and "Nov 26" in r["g2"], r["g"][:150] + " -> " + r["g2"][:150])
        fake = {"holidays": [["2027-11-23", "Test closure", "closed", "x"]], "peaks": [], "valid_through": "2028-06-30", "updated": "2026-01-01"}
        r = await frozen2(_dt.datetime(2027, 11, 22, 15, 0, tzinfo=UTC), zip_="60614", setup={"low": 60, "high": 70}, saved_hol=fake)
        check("HOL-002", "Saved holiday list is used for the ship-day menu at startup", not any("Nov 23" in o for o in r["opts"]), str(r["opts"][:3]))
        r = await frozen2(MON8, zip_="60614", setup={"low": 60, "high": 70})
        check("RATE-001", "Cost section says which UPS rates it uses", "rates as of sep 7, 2026" in r["cost"].lower(), r["cost"][:200])
        r = await frozen2(_dt.datetime(2027, 2, 15, 15, 0, tzinfo=UTC), zip_="60614", setup={"low": 60, "high": 70})
        check("RATE-002", "After UPS's 2027 rates are out, it warns the tables may be out of date", "out of date" in r["cost"].lower(), r["cost"][:300])
        # caching (same page, no simulated-weather change between checks)
        await a.check_ship(zip="60614", low=60, high=70); n1 = len([c for c in await pg.evaluate("window.__calls") if c.endswith("/fc")])
        await pg.click("button.go"); await pg.wait_for_timeout(700); n2 = len([c for c in await pg.evaluate("window.__calls") if c.endswith("/fc")])
        sub = await a.txt("#placesub")
        check("CACHE-001", "Same buyer again within 30 min -> no new forecast lookup", n2 == n1, f"{n1} -> {n2}")
        check("CACHE-003", "Shows when the forecast was fetched", "forecast from" in sub.lower(), sub)
        if await pg.query_selector("#wxref"):
            await pg.click("#wxref"); await pg.wait_for_timeout(800); n3 = len([c for c in await pg.evaluate("window.__calls") if c.endswith("/fc")])
            check("CACHE-004", "Refresh forces a new forecast lookup", n3 > n2, f"{n2} -> {n3}")
        else:
            check("CACHE-004", "Refresh forces a new forecast lookup", False, "no refresh link (#wxref)")
        await pg.evaluate("(()=>{const k='jsb-shipcheck-cache-v1';const c=JSON.parse(localStorage.getItem(k)||'{}');for(const x of Object.values(c))x.t-=3*3600e3;localStorage.setItem(k,JSON.stringify(c));window.__m.nws='fail';window.__m.onws='fail'})()")
        await pg.click("button.go"); await pg.wait_for_timeout(800); sub = await a.txt("#placesub"); gt = await res_attr("groundTag"); v = await a.view()
        check("CACHE-002", "Refresh fails -> keeps last good forecast, says so, no green", "refresh failed" in (sub + v["verdict"]).lower() and gt != "SUGGESTED" and "Weather unavailable" not in v["flag"], sub + " | " + gt + " | " + v["flag"])
        await a.setm(nws="ok", onws="ok")

        # ---------- v2.4.1: stale data, delay-buffer exposure, peak season, rate by ship date, CI
        def age(prefix, secs):  # make cached entries older without changing the simulated weather
            return pg.evaluate("([p,s])=>{const k='jsb-shipcheck-cache-v1';const c=JSON.parse(localStorage.getItem(k)||'{}');for(const [n,x] of Object.entries(c))if(n.startsWith(p))x.t-=s*1000;localStorage.setItem(k,JSON.stringify(c))}", [prefix, secs])
        async def again(): await pg.click("button.go"); await pg.wait_for_timeout(800)
        await a.check_ship(zip="60614", low=60, high=70); gt0 = await res_attr("groundTag")
        await pg.evaluate("window.__m.alerts='fail'"); await age("al:", 6 * 60); await again()
        gt1 = await res_attr("groundTag"); al = await a.txt("#alist")
        check("CACHE-101", "No-alert check expires and the alert refresh fails -> Review, labeled, no 'no alerts right now'", gt0 == "SUGGESTED" and gt1 != "SUGGESTED" and "couldn't refresh weather alerts" in al.lower() and "No winter" not in al, f"{gt0} -> {gt1} | {al[:200]}")
        ws = [{"properties": {"event": "Winter Storm Warning", "headline": "Winter Storm Warning", "severity": "Severe", "ends": FUT}}]
        await a.check_ship(zip="60614", low=60, high=70, alertList=ws)
        await pg.evaluate("window.__m.alerts='fail'"); await age("al:", 6 * 60); await again(); al = await a.txt("#alist")
        check("CACHE-102", "Active alert, then refresh fails -> alert still shown, marked as from the last good check", "Winter Storm Warning" in al and "last good check" in al.lower(), al[:250])
        await a.check_ship(zip="60614", low=60, high=70)
        await pg.evaluate("window.__m.nws='fail'"); await pg.click("#wxref"); await pg.wait_for_timeout(800); await again()
        gt = await res_attr("groundTag"); sub = await a.txt("#placesub")
        check("CACHE-103", "Forecast refresh fails, same search again -> still Review (not green again)", gt != "SUGGESTED" and "refresh failed" in sub.lower(), gt + " | " + sub)
        await pg.evaluate("window.__m.nws='ok'"); await again(); gt = await res_attr("groundTag"); sub = await a.txt("#placesub")
        check("CACHE-104", "Weather service back -> successful refresh restores green", gt == "SUGGESTED" and "refresh failed" not in sub.lower(), gt + " | " + sub)
        await a.check_ship(zip="60614", low=60, high=70)
        await age("", 7 * 3600); await pg.evaluate("window.__m.nws='fail';window.__m.onws='fail'"); await again()
        st_ = await res_attr("status"); gt = await res_attr("groundTag"); sub = await a.txt("#placesub")
        check("CACHE-105", "Last good forecast over 6 hours old -> not used (no forecast), not green", st_ == "UNKNOWN" and gt != "SUGGESTED" and "last good forecast" not in sub.lower(), f"{st_} {gt} | {sub}")
        await a.check_ship(zip="60614", low=60, high=70)
        await age("fc:", 31 * 60); await pg.evaluate("window.__m.onws='fail'"); await again()
        gt = await res_attr("groundTag"); sub = await a.txt("#placesub")
        check("CACHE-106", "Clementon refresh fails while the buyer's works -> Review", gt != "SUGGESTED" and "refresh failed" in sub.lower(), gt + " | " + sub)
        await a.setm(nws="ok", onws="ok", alerts="ok")
        # delay-buffer exposure (reviewer's New Jersey case: 1-day trip, 12-hour buffer reaches the second night)
        await a.check_ship(zip="08108", lows=[55, 5, 55, 55, 55, 55, 55], low=55, high=60); await a.setbuf("12")
        v = await a.view(); gt = await res_attr("groundTag"); pk = await a.txt("#pkg"); gl = pk.split("2nd Day Air")[0]
        check("EXP-101", "Cold night only in the delay buffer -> Ground not green, verdict explains it", gt != "SUGGESTED" and "delay buffer" in v["verdict"] and "5\u00b0F" in v["verdict"] and "No heat pack needed" not in v["verdict"], gt + " | " + v["verdict"][:300])
        check("EXP-102", "Below 10\u00b0F only in the buffer -> Review (not Hold), packaging says why", gt == "REVIEW" and "runs late" in gl and "HOLD" not in gl, gt + " | " + gl)
        await a.check_ship(zip="08108", lows=[55, 30, 55, 55, 55, 55, 55], low=55, high=60); await a.setbuf("12")
        v = await a.view(); gt = await res_attr("groundTag")
        check("EXP-105", "10-49\u00b0F only in the buffer -> heat packs planned for it, green still allowed", gt == "SUGGESTED" and "delay buffer" in v["verdict"] and "No heat pack needed" not in v["verdict"], gt + " | " + v["verdict"][:300])
        r = await frozen2(MON8, setup={"lows": [55, 55, 55, 55, 30, 55, 55], "low": 55, "high": 70})
        r5 = await frozen2(MON8, setup={"lows": [55, 55, 55, 55, 5, 55, 55], "low": 55, "high": 70})
        check("EXP-103", "Warm trip, cold night after pack life (in the buffer) -> no 'no heat pack needed' contradiction", all("No heat pack needed" not in x["v"] and x["data"].get("groundTag") != "SUGGESTED" for x in (r, r5)) and "late night" in r["v"] and "runs late" in r5["v"], r["v"][:250] + " || " + r5["v"][:250])
        r = await frozen2(MON8, setup={"nights": 4, "lows": [55, 55, 55, 55], "low": 55, "high": 70})
        check("EXP-104", "Delay night past pack life not in the forecast -> not green", r["data"].get("groundTag") != "SUGGESTED", str(r["data"]))
        # forecast horizon wording
        r = await frozen2(MON8, setup={"nights": 3, "low": 55, "high": 70})
        check("HOR-001", "Trip runs past the 7-day forecast -> says how far the forecast reaches, not 'missing'", "weather service forecasts through" in r["v"].lower() and "Forecast is missing" not in r["v"], r["v"][:250])
        # peak season protective transit
        pk = await safe(pg, "(()=>{const o=transitFor('TX',new Date('2027-04-13T12:00:00')),p=transitFor('TX',new Date('2026-12-21T12:00:00')),j=transitFor('NJ',new Date('2026-12-21T12:00:00'));return [o.protective,o.peakUp,p.protective,p.peakUp,j.protective].join(',')})()")
        check("HIST-101", "Texas, ordinary season: typical 3, protective 4", str(pk).startswith("4,false"), str(pk))
        check("HIST-102", "Peak season counts Cyber Monday-week trips: Texas 5, New Jersey 3", str(pk).endswith("5,true,3"), str(pk))
        r = await frozen2(_dt.datetime(2026, 12, 17, 18, 0, tzinfo=UTC), setup={"low": 55, "high": 70})
        check("HIST-103", "Card shows the peak-season protective estimate", "5 protective (peak season)" in r["g"], r["g"][:300])
        check("RATE-101", "Ship date on/after the 2027 rate change (picked before it) -> estimated-rate warning", "on or after ups's 2027 rate change" in r["cost"].lower(), r["cost"][:300])
        # ---------- v2.4.2: one decision everywhere, two-temperature badge, afternoons after pack life, peak explanation
        async def gcard(): return ((await pg.eval_on_selector_all("#methods article", "e=>e.map(x=>x.innerText)")) or [""])[0]
        async def delay_case(dl):
            await a.check_ship(zip="08108", lows=[55, dl, 55, 55, 55, 55, 55], low=55, high=60); await a.setbuf("12")
            return await a.view(), await res_attr("groundTag"), await gcard(), await a.txt("#pkg"), await a.txt("#ctab")
        v, gt, gc, pk, ct = await delay_case(9); gl = pk.split("2nd Day Air")[0]
        tiles = gc.split("Night by night")[-1]
        check("DELAY-201", "On time 55\u00b0F, delayed 9\u00b0F -> Review everywhere (service, badge, packaging)", gt == "REVIEW" and v["flag"].startswith("Review") and "REVIEW" in gl, f"{gt} | {v['flag']} | {gl}")
        check("DELAY-205", "Delay-only extreme cold -> no Hold tile on the Ground card", "hold" not in tiles.lower() and "review" in tiles.lower(), tiles[-200:])
        check("DELAY-206", "No 'hold heat packs fit' wording in packaging, and the reason isn't repeated", "hold" not in gl.lower() and "heat packs fit" not in gl and gl.count("runs late") == 1, gl)
        gcol = await pg.evaluate("[...document.querySelectorAll('#ctab tr')].map(r=>r.cells).filter(c=>c&&c.length>=4&&c[0].tagName==='TD').map(c=>c[2].innerText)")
        check("FIN-201", "Delay-only extreme cold -> Ground pack cost pending, no 'hold' in the Ground column (Air's own trip can still hold)", bool(gcol) and all("+ packs" in c and "hold" not in c.lower() for c in gcol), str(gcol))
        check("UI-202", "Badge names both lows when the delay night is colder", "on time 55\u00b0F" in v["flag"] and "if delayed 9\u00b0F" in v["flag"], v["flag"])
        v, gt, gc, pk, ct = await delay_case(10)
        check("DELAY-202", "Delayed 10\u00b0F -> heat packs evaluated (counts, not Review/Hold tiles)", any(ch.isdigit() for ch in gc.split("Night by night")[-1]) and "No heat pack needed" not in v["verdict"] and not v["flag"].startswith("Review"), v["flag"] + " | " + v["verdict"][:200])
        v, gt, gc, pk, ct = await delay_case(49)
        check("DELAY-203", "Delayed 49\u00b0F -> heat pack required (1 per box), green allowed", gt == "SUGGESTED" and "1 heat pack" in pk.split("2nd Day Air")[0], gt + " | " + pk[:200])
        check("UI-201", "Delay night changes the picture -> badge shows on-time and delayed lows", "on time 55\u00b0F" in v["flag"] and "if delayed 49\u00b0F" in v["flag"], v["flag"])
        v, gt, gc, pk, ct = await delay_case(50)
        check("DELAY-204", "Delayed 50\u00b0F -> no heat pack needed", "No heat pack needed" in v["verdict"] and gt == "SUGGESTED", gt + " | " + v["verdict"][:200])
        await a.check_ship(zip="08108", lows=[55, 55, 55, 55, 55, 55, 55], low=55, high=60, skipN=[1]); await a.setbuf("12"); gt = await res_attr("groundTag")
        check("EXP-201", "Delay-buffer night not in the forecast -> Review", gt != "SUGGESTED", gt)
        # failed forecast refresh -> profit pending; recovery -> profit back
        await a.check_ship(zip="60614", low=35, high=55); cs0 = await cards()
        await pg.evaluate("window.__m.nws='fail'"); await pg.click("#wxref"); await pg.wait_for_timeout(800); cs1 = await cards()
        check("FIN-202", "Forecast refresh failed -> heat pack profit pending (says why)", profit_number(cs0[0]) and profit_pending(cs1[0]) and "refresh failed" in cs1[0].lower(), cs1[0][-220:])
        await pg.evaluate("window.__m.nws='ok'"); await pg.click("button.go"); await pg.wait_for_timeout(800); cs2 = await cards()
        check("FIN-203", "Forecast back -> profit calculated again", profit_number(cs2[0]), cs2[0][-200:])
        # cold afternoon after the pack runs out (reviewer's hour 86-100 case)
        r = await frozen2(MON8, setup={"lows": [55, 55, 55, 40, 55, 55, 55], "low": 55, "high": 45})
        check("EXP-202", "Cold night just before pack life, cold afternoon after it -> not green, afternoon shown", r["data"].get("groundTag") != "SUGGESTED" and "After the pack runs out" in r["g"] and "afternoon 45\u00b0" in r["g"], str(r["data"]) + " | " + r["g"][-300:])
        r = await frozen2(_dt.datetime(2026, 12, 17, 18, 0, tzinfo=UTC), zip_="08108", setup={"low": 55, "high": 60})
        check("PEAK-201", "New Jersey peak estimate explains itself (Cyber Monday week, planned through day 3)", "Cyber Monday week" in r["g"] and "through day 3" in r["g"], r["g"][:400])
        # ---------- v2.4.3: each service's cost card gives the real reason
        await delay_case(9); cs = await cards()
        check("FIN-204", "Delay-only 9\u00b0F: Ground cost card says pending, no '0 x' quantity", "pending" in cs[0].lower() and "0 x" not in cs[0], cs[0][-300:])
        check("FIN-205", "Delay-only 9\u00b0F: Ground cost card gives the delay reason, not 'hot and cold'", "if UPS runs late" in cs[0] and "hot and cold" not in cs[0].lower(), cs[0][-300:])
        check("FIN-206", "Delay-only 9\u00b0F: heat pack profit shown as pending", profit_pending(cs[0]), cs[0][-200:])
        check("FIN-211", "Ground Review, Air Hold -> each card has its own explanation", "hold" in cs[1].lower() and "hold" not in cs[0].lower() and "if UPS runs late" not in cs[1], cs[0][-120:] + " || " + cs[1][-120:])
        await a.check_ship(zip="60614", low=35, high=55)
        await pg.evaluate("window.__m.nws='fail'"); await pg.click("#wxref"); await pg.wait_for_timeout(800); cs = await cards()
        check("FIN-207", "Failed refresh: cost card says refresh failed, not 'hot and cold'", "refresh failed" in cs[0].lower() and "hot and cold" not in cs[0].lower(), cs[0][-300:])
        await a.check_ship(zip="60614", low=60, high=70)
        await pg.evaluate("window.__m.nws='fail'"); await pg.click("#wxref"); await pg.wait_for_timeout(800); cs = await cards()
        check("FIN-209", "Failed refresh with zero packs expected -> profit pending", profit_pending(cs[0]), cs[0][-250:])
        await a.setm(nws="ok")
        await a.check_ship(zip="60614", low=35, high=96); cs = await cards()
        check("FIN-208", "Real mixed temperatures: cost card says hot and cold", "hot and cold" in cs[0].lower(), cs[0][-250:])
        await a.check_ship(zip="60614", low=60, high=70); cs = await cards()
        check("FIN-210", "Normal shipment, no packs -> 'none needed', no profit line", "none needed" in cs[0].lower() and "profit after platform fees" not in cs[0].lower(), cs[0][-250:])
        # ---------- v2.4.4: night by night = three parts + chart, on every trip
        async def nb(i=0): return await pg.evaluate("i=>{const a=document.querySelectorAll('#methods article')[i];const t=a&&a.querySelector('.tline');const c=t&&t.querySelector('svg.nb-c');return {text:t?t.innerText:'',chart:!!c,label:c?c.getAttribute('aria-label'):'',legend:t&&t.querySelector('.nb-leg')?t.querySelector('.nb-leg').innerText:''}}", i)
        await a.check_ship(zip="08108", low=55, high=65); g0 = await nb(0); a0 = await nb(1)
        check("NBN-001", "Short trip (NJ): night by night shows, with 'Pack outlasts the trip' and a chart", "While the pack works" in g0["text"] and "Pack outlasts the trip" in g0["text"] and g0["chart"], g0["text"][:300])
        check("NBN-005", "Both service cards get the section; chart key lists only what's drawn", a0["chart"] and "While the pack works" in a0["text"] and "pack done" not in g0["legend"] and "afternoon" not in g0["legend"], g0["legend"] + " | " + a0["text"][:120])
        await a.check_ship(zip="08108", lows=[55, 9, 55, 55, 55, 55, 55], low=55, high=60); await a.setbuf("12"); g1 = await nb(0)
        check("NBN-004", "Delay-only 9\u00b0F night: first part says 'only if UPS runs late', pill marked '(if late)'", "only if UPS runs late" in g1["text"] and "9\u00b0 (if late)" in g1["text"] and "10\u00b0F limit" in g1["legend"], g1["text"][:300])
        r = await frozen2(MON8, setup={"lows": [36, 32, 32, 36, 35, 37, 39], "low": 35, "high": 45, "nights": 6, "days": 5})
        check("NBN-002", "Long trip, cold after the pack runs out -> 'Nothing is keeping the plants warm'", "After the pack runs out" in r["g"] and "Nothing is keeping the plants warm" in r["g"], r["g"][-400:])
        r = await frozen2(MON8, setup={"lows": [36, 32, 32, 36], "low": 35, "high": 45, "nights": 4, "days": 4})
        check("NBN-003", "Readings past the forecast -> 'Not forecast yet' part says check again", "Not forecast yet" in r["g"] and "Check again closer to ship day" in r["g"], r["g"][-300:])
        ctx6 = await b.new_context(viewport={"width": 320, "height": 900}); p6 = await ctx6.new_page(); await p6.clock.set_fixed_time(MON8); await p6.add_init_script(MOCK)
        await p6.goto(url); await p6.wait_for_timeout(300); await p6.evaluate("m=>Object.assign(window.__m,m)", {"lows": [36, 32, 32, 36, 35, 37, 39], "low": 35, "high": 45})
        await p6.fill("#zip", "75201"); await p6.click("button.go"); await p6.wait_for_timeout(1200)
        ov = await p6.evaluate("[document.documentElement.scrollWidth>innerWidth, [...document.querySelectorAll('.nb,.nb-c,.nb-leg')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).length]")
        await ctx6.close()
        check("NBN-006", "320px phone: the new section fits (no sideways scroll, nothing past the edge)", ov == [False, 0], str(ov))
        # ---------- v2.5: TL;DR box (ship-day strip + Ground vs 2nd Day Air) and Visual Crossing extended outlook
        async def tl(): return await pg.evaluate("(()=>{const t=document.getElementById('tldr');if(!t)return {hidden:true,days:[],lights:'',verdict:'',head:'',cards:[],text:'',day:document.getElementById('day').value,sub:''};return {hidden:t.hidden,days:[...t.querySelectorAll('.tl-day')].map(b=>[b.dataset.d,b.getAttribute('aria-pressed')]),lights:t.dataset.lights||'',verdict:t.dataset.verdict||'',head:(t.querySelector('.tl-v')||{}).innerText||'',cards:[...t.querySelectorAll('.tl-c')].map(c=>[c.dataset.svc,c.dataset.light,c.classList.contains('pref')]),text:t.innerText,day:document.getElementById('day').value,sub:document.getElementById('placesub').innerText}})()")
        await a.check_ship(zip="60614", low=60, high=70); t0 = await tl(); gt = await res_attr("groundTag")
        check("TLDR-001", "TL;DR shows at the top: three ship days, the picked one pressed", not t0["hidden"] and len(t0["days"]) == 3 and [d for d, p in t0["days"] if p == "true"] == [t0["day"]] and t0["lights"].count(":") == 3, str(t0["days"]) + " " + t0["lights"])
        check("TLDR-002", "Easy warm trip -> green verdict 'ship', the suggested service's card marked", t0["verdict"] == "go" and "ship" in t0["head"] and any(p and l == "go" for s_, l, p in t0["cards"]) and gt == "SUGGESTED", t0["head"] + " " + str(t0["cards"]))
        try: await pg.click(".tl-day >> nth=1", timeout=2000)
        except Exception: pass
        await pg.wait_for_timeout(500); t1 = await tl()
        d1 = t0["days"][1][0] if len(t0["days"]) > 1 else "none"
        check("TLDR-003", "Tap another ship day -> the whole result switches to it", t1["day"] == d1 and [d for d, p in t1["days"] if p == "true"] == [d1] and "Ship " in t1["sub"], f"{t1['day']} vs {d1} | {t1['sub'][:120]}")
        await a.check_ship(zip="60614", low=5, high=20); t2 = await tl()
        check("TLDR-004", "Too cold on the normal trip -> red 'Don't ship' and red lights", t2["verdict"] == "stop" and "Don't ship" in t2["head"] and "stop" in t2["lights"], t2["head"] + " | " + t2["lights"])
        await a.check_ship(zip="60614", low=38, high=50); t3 = await tl(); pk = await a.txt("#pkg")
        import re as _re5; bx = (_re5.search(r"Packaging \u00b7 (\S+) box", pk) or [None, "?"])[1]
        check("TLDR-005", "TL;DR heat pack line matches packaging for the picked box", f"1 heat pack ({bx} box)" in t3["text"] and "1 heat pack" in pk, bx + " | " + t3["head"] + " | " + pk[:160])
        ctx7 = await b.new_context(viewport={"width": 320, "height": 900}); p7 = await ctx7.new_page(); await p7.clock.set_fixed_time(MON8); await p7.add_init_script(MOCK)
        await p7.goto(url); await p7.wait_for_timeout(300); await p7.evaluate("m=>Object.assign(window.__m,m)", {"lows": [36, 32, 32, 36, 35, 37, 39], "low": 35, "high": 45, "vc": "ok", "vcLow": 30})
        await p7.fill("#zip", "75201"); await p7.click("button.go"); await p7.wait_for_timeout(1300)
        ov7 = await p7.evaluate("[document.documentElement.scrollWidth>innerWidth,[...document.querySelectorAll('#tldr *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).length,!document.getElementById('tldr')||document.getElementById('tldr').hidden]")
        await ctx7.close()
        check("TLDR-006", "320px phone: TL;DR fits (no sideways scroll, nothing past the edge)", ov7 == [False, 0, False], str(ov7))
        # ---------- v2.5.1: day-specific alerts, preferred ship day, JSB Ground History Data label, update bar
        dvals = await pg.eval_on_selector_all("#day option", "e=>e.map(x=>x.value)")
        early = [{"properties": {"event": "Winter Weather Advisory", "headline": "Winter Weather Advisory", "severity": "Moderate", "onset": dvals[0] + "T00:00:00-05:00", "ends": dvals[0] + "T06:00:00-05:00"}}]
        await a.check_ship(zip="60614", low=55, high=70, alertList=early); gt = await res_attr("groundTag"); al = await a.txt("#alist"); v = await a.view()
        check("WX-103", "Alert that ends before pickup -> not counted (green), listed as outside this trip", gt == "SUGGESTED" and "outside this trip" in al and "don't count" in v["verdict"], gt + " | " + al[:200] + " | " + v["verdict"][:200])
        mid = [{"properties": {"event": "Winter Storm Warning", "headline": "Winter Storm Warning", "severity": "Severe", "onset": dvals[0] + "T00:00:00-05:00", "ends": dvals[1] + "T06:00:00-05:00"}}]
        await a.check_ship(zip="60614", low=55, high=70, alertList=mid); t4 = await tl(); gt = await res_attr("groundTag")
        lt = dict(x.split(":") for x in t4["lights"].split(","))
        check("WX-104", "Alert ends early on day 2 -> day 1 yellow on both, day 2's 2nd Day Air green (per-day lights)", gt != "SUGGESTED" and lt.get(dvals[0], "") == "warn/warn" and lt.get(dvals[1], "").endswith("/go"), str(lt))
        best = await pg.evaluate("(document.getElementById('tldr').dataset.best||'')"); bt = await pg.evaluate("(document.querySelector('#tldr .tl-best')||{}).innerText||''")
        check("TLDR-007", "Picked day needs review, next day passes -> preferred = next day + method, with a jump button and a star", best.startswith(dvals[1] + ":") and "Preferred:" in bt and ("UPS Ground" in bt or "2nd Day Air" in bt) and await pg.locator("#tldr .tl-day.best .tl-star").count() == 1 and await pg.locator("#tldr .tl-bgo").count() == 1, best + " | " + bt)
        try: await pg.click("#tldr .tl-bgo", timeout=2000)
        except Exception: pass
        await pg.wait_for_timeout(500); t5 = await tl(); bt = await pg.evaluate("(document.querySelector('#tldr .tl-best')||{}).innerText||''")
        check("TLDR-008", "Tap 'Show' -> switches to the preferred day, which now says 'the day you picked'", t5["day"] == dvals[1] and "the day you picked" in bt and await pg.locator("#tldr .tl-bgo").count() == 0, t5["day"] + " | " + bt)
        await a.check_ship(zip="60614", low=60, high=70); best = await pg.evaluate("(document.getElementById('tldr').dataset.best||'')")
        check("TLDR-009", "All days green -> the picked day is the preferred day", best == dvals[0] + ":GROUND", best)
        await a.check_ship(zip="60614", low=5, high=20); bt = await pg.evaluate("(document.querySelector('#tldr .tl-best')||{}).innerText||''")
        check("TLDR-010", "Too cold every day -> no preferred day, says don't ship yet", "No good ship day" in bt or "Don't ship yet" in bt, bt)
        await a.check_ship(zip="60614", low=60, high=70); g = await pg.evaluate("document.querySelector('#methods article').innerText")
        check("UI-004", "Ground card label reads 'JSB Ground History Data'", "JSB Ground History Data" in g and "Her Ground history" not in g, g[:300])
        up = await pg.evaluate("(()=>{const {verNewer,showUpd}=window.__shipUpd;const r=[verNewer('2.5.2','2.5.1'),verNewer('2.6','2.5.1'),verNewer('2.5.1','2.5.1'),verNewer('2.5','2.5.1')];showUpd('9.9.9');const b=document.getElementById('updbar');r.push(!!b&&b.innerText.includes('Update now'));b.querySelector('.u2').click();r.push(!document.getElementById('updbar'));showUpd('9.9.9');r.push(!document.getElementById('updbar'));return r})()")
        check("UPD-001", "Newer version -> 'Update now' bar; 'Later' hides it for that version", up == [True, True, False, False, True, True, True], str(up))
        r = await frozen2(MON8, setup={"nights": 4, "lows": [36, 32, 32, 36], "low": 35, "high": 45, "vc": "ok", "vcLow": 30, "vcHigh": 42})
        check("VC-001", "Nights past the NWS forecast filled from Visual Crossing, marked 'outlook', credited, still Review", "outlook" in r["g"] and "Not forecast yet" not in r["g"] and "Weather Data Provided by Visual Crossing" in r["g"] and "extended outlook" in r["v"] and r["data"].get("groundTag") != "SUGGESTED", r["v"][:200] + " | " + str(r["data"]))
        r = await frozen2(MON8, setup={"nights": 4, "lows": [36, 32, 32, 36], "low": 35, "high": 45, "vc": "fail"})
        check("VC-002", "Visual Crossing down -> same as before ('Not forecast yet'), no credit line", "Not forecast yet" in r["g"] and "Visual Crossing" not in r["g"], r["g"][-200:])
        await a.check_ship(zip="60614", low=60, high=70, nws="fail", vc="ok", vcLow=60, vcHigh=70); v = await a.view(); st_ = await res_attr("status"); gt = await res_attr("groundTag"); sub = await a.txt("#placesub")
        check("VC-003", "NWS down, Visual Crossing up -> a forecast (not 'unknown'), but Review and credited", st_ != "UNKNOWN" and gt != "SUGGESTED" and "didn't load" in v["verdict"] and "Visual Crossing" in sub, f"{st_} {gt} | {v['verdict'][:150]} | {sub[:150]}")
        await a.check_ship(zip="08108", low=55, high=65, skipN=[1], vc="ok", vcLow=55, vcHigh=65); await a.setbuf("12"); gt = await res_attr("groundTag"); g4 = await nb(0)
        check("VC-004", "A night missing inside the NWS week is filled by Visual Crossing and counts (no 'outlook', green allowed)", gt == "SUGGESTED" and "outlook" not in g4["text"] and "Not forecast yet" not in g4["text"], gt + " | " + g4["text"][:200])
        await a.setm(nws="ok", vc="off")
        # ---------- v2.5.2: reviewer round (on 2.5.1)
        H = _dt.timedelta
        async def page_at(when, tz=None, width=1100):
            ctx_ = await b.new_context(viewport={"width": width, "height": 1100}, **({"timezone_id": tz} if tz else {})); pf = await ctx_.new_page()
            await pf.clock.set_fixed_time(when); await pf.add_init_script(MOCK); await pf.goto(url); await pf.wait_for_timeout(300)
            return ctx_, pf, App(pf)
        async def rd(pf, k): return await pf.evaluate(f"(document.getElementById('res').dataset['{k}'])||''")
        async def tld(pf, k): return await pf.evaluate(f"((document.getElementById('tldr')||{{dataset:{{}}}}).dataset['{k}'])||''")
        async def tltxt(pf, sel): return await pf.evaluate(f"(document.querySelector('{sel}')||{{}}).innerText||''")
        async def tap_day(pf, n):
            try: await pf.click(f"#tldr .tl-day >> nth={n}", timeout=2000)
            except Exception: pass
            await pf.wait_for_timeout(900)
        # Finding 1: re-checks after the weather has aged get new weather
        cx, pf, A = await page_at(BASE_DAY); dv = await pf.eval_on_selector_all("#day option", "e=>e.map(x=>x.value)")
        await A.check_ship(zip="60614", low=60, high=70); s1 = await A.txt("#placesub"); n1 = await A.calls()
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=2)); await tap_day(pf, 1); n2 = await A.calls()
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=33)); await tap_day(pf, 0); n3 = await A.calls(); s3 = await A.txt("#placesub"); d3 = await pf.input_value("#day")
        check("CACHE-201", "Tap a day 2 min later -> no new lookups; 33 min later -> new forecast (new time shown)", n2 == n1 and n3 > n2 and s1 != s3 and d3 == dv[0], f"calls {n1}/{n2}/{n3} | {s1[:90]} -> {s3[:90]} | day {d3}")
        await A.check_ship(zip="60614", low=60, high=70); g0 = await rd(pf, "groundTag")
        await pf.evaluate("Object.assign(window.__m,{nws:'fail'})"); await pf.clock.set_fixed_time(BASE_DAY + H(hours=8)); await tap_day(pf, 1); g1 = await rd(pf, "groundTag"); st1 = await rd(pf, "status")
        check("CACHE-202", "Tap a day 7+ hours later with the weather service down -> old forecast not used, no green", g0 == "SUGGESTED" and g1 != "SUGGESTED" and st1 == "UNKNOWN", f"{g0} -> {g1} ({st1})")
        await A.check_ship(zip="60614", low=60, high=70); await pf.clock.set_fixed_time(BASE_DAY + H(hours=8, minutes=40))
        await pf.evaluate("window.dispatchEvent(new Event('focus'))"); await pf.wait_for_timeout(300)
        sm = await pf.evaluate("(()=>{const e=document.getElementById('stalemsg');return (e.hidden?'':e.innerText)+'|'+document.getElementById('res').classList.contains('stale')})()")
        check("CACHE-203", "Back to the tab 40 minutes later -> results marked old ('tap Check shipping')", "minutes old" in sm and sm.endswith("|true"), sm)
        await A.check_ship(zip="60614", low=60, high=70); g0 = await rd(pf, "groundTag")
        await pf.evaluate("Object.assign(window.__m,{alertList:[{properties:{event:'Winter Storm Warning',headline:'Winter Storm Warning',severity:'Severe',ends:'2099-01-01T18:00:00-05:00'}}]})")
        await pf.clock.set_fixed_time(BASE_DAY + H(hours=8, minutes=47)); await A.setbuf("12"); await pf.wait_for_timeout(700); g1 = await rd(pf, "groundTag")
        check("CACHE-204", "Change the buffer 6 min later -> alerts checked again (a new alert now counts)", g0 == "SUGGESTED" and g1 == "REVIEW", f"{g0} -> {g1}")
        await cx.close()
        # Finding 2: a stale Visual Crossing copy can't make a trip green
        cx, pf, A = await page_at(BASE_DAY)
        await A.check_ship(zip="08108", low=55, high=65, skipN=[1], vc="ok", vcLow=55, vcHigh=65); await A.setbuf("12"); g0 = await rd(pf, "groundTag")
        await pf.evaluate("Object.assign(window.__m,{vc:'fail'})"); await pf.clock.set_fixed_time(BASE_DAY + H(hours=4))
        await pf.click("button.go"); await pf.wait_for_timeout(900); g1 = await rd(pf, "groundTag"); v1 = await A.view(); sub = await A.txt("#placesub")
        check("VC-101", "Visual Crossing refresh fails, its 4-hour-old copy fills a missing night -> Review, says why", g0 == "SUGGESTED" and g1 != "SUGGESTED" and "Visual Crossing" in v1["verdict"], f"{g0} -> {g1} | {v1['verdict'][:200]}")
        check("VC-103", "The older Visual Crossing copy shows its own time next to the NWS time", "Visual Crossing" in sub and "refresh failed" in sub.split("Visual Crossing", 1)[-1] + sub, sub[:260])
        await pf.clock.set_fixed_time(BASE_DAY + H(hours=7)); await pf.click("button.go"); await pf.wait_for_timeout(900); g2 = await rd(pf, "groundTag"); gc = await pf.evaluate("document.querySelector('#methods article').innerText")
        check("VC-102", "Visual Crossing copy over 6 hours old -> not used at all (night 'Not forecast yet', no green)", g2 != "SUGGESTED" and "Not forecast yet" in gc, g2 + " | " + gc[-200:])
        await pf.evaluate("Object.assign(window.__m,{vc:'ok'})"); await pf.click("button.go"); await pf.wait_for_timeout(900); g3 = await rd(pf, "groundTag")
        check("VC-104", "Visual Crossing back -> green again", g3 == "SUGGESTED", g3)
        await cx.close()
        # Finding 3 + 7: TL;DR checks the box picked, and marks a cost that isn't final
        await a.check_ship(zip="60614", low=11, high=70)
        await pg.click("#cbtn button[data-b=XL]"); await pg.wait_for_timeout(300)
        vx = await tld(pg, "verdict"); hx = await tltxt(pg, "#tldr .tl-v"); bx = await tltxt(pg, "#tldr .tl-best")
        check("TLDR-101", "Service OK but the XL box can't hold enough heat packs -> 'change the box first' (yellow), boxes that work named", vx == "warn" and "change the box" in hx.lower() and "XS" in hx, vx + " | " + hx)
        check("TLDR-104", "The Preferred line says to change the box too", "box" in bx.lower() and "XS" in bx, bx)
        await pg.click("#cbtn button[data-b=S]"); await pg.wait_for_timeout(300); vs = await tld(pg, "verdict"); hs = await tltxt(pg, "#tldr .tl-v")
        check("TLDR-102", "Switch to the S box -> green 'ship' again", vs == "go" and "ship" in hs.lower() and "change the box" not in hs.lower(), vs + " | " + hs)
        await a.check_ship(zip="60614", low=40, high=55, days=0); cg = await tltxt(pg, "#tldr .tl-c")
        check("TLDR-103", "Pack count not final (daytime highs missing) -> TL;DR cost says provisional", "provisional" in cg.lower(), cg)
        # Finding 6: preferred-day reason
        await a.check_ship(zip="60614", nights=12, low=55, high=65, lows=[55, 55, 55, 5, 55, 55, 55, 55, 55, 55, 55, 55])
        bk = await tld(pg, "best"); bt = await tltxt(pg, "#tldr .tl-best")
        check("BEST-101", "Earlier 2nd Day Air passes, later Ground passes -> Ground preferred as the lowest-cost option, not 'first day'", bk == dvals[2] + ":GROUND" and "lowest-cost" in bt.lower() and "first day" not in bt.lower(), bk + " | " + bt)
        # Finding 4: planner works out each row's own Ground days
        async def planner(when):
            c_, p_, A_ = await page_at(when); await A_.check_ship(zip="08108", low=60, high=70)
            rows = await p_.eval_on_selector_all("#ptab tbody tr", "e=>e.map(x=>x.innerText)"); await c_.close(); return rows
        rj = await planner(_dt.datetime(2027, 1, 6, 15, 0, tzinfo=UTC)); r6 = next((r for r in rj if r.startswith("Wed, Jan 6")), ""); r11 = next((r for r in rj if r.startswith("Mon, Jan 11")), "")
        check("PEAK-301", "Planner on Jan 6 (peak ends Jan 8): Jan 6 row plans for the slow trip, Jan 11 row doesn't", "plan for" in r6 and r11 and "plan for" not in r11, r6 + " || " + r11)
        rn = await planner(_dt.datetime(2026, 11, 11, 15, 0, tzinfo=UTC)); n11 = next((r for r in rn if r.startswith("Wed, Nov 11")), ""); n16 = next((r for r in rn if r.startswith("Mon, Nov 16")), "")
        check("PEAK-302", "Planner on Nov 11 (peak starts Nov 16): Nov 11 row normal, Nov 16 row plans for the slow trip", n11 and "plan for" not in n11 and "plan for" in n16, n11 + " || " + n16)
        # Finding 5: the alert window is set in Eastern time, whatever the computer's time zone
        async def tz_tag(tz, ends_et):
            c_, p_, A_ = await page_at(BASE_DAY, tz=tz); d_ = await p_.eval_on_selector_all("#day option", "e=>e.map(x=>x.value)")
            al_ = [{"properties": {"event": "Winter Storm Warning", "headline": "Winter Storm Warning", "severity": "Severe", "onset": d_[0] + "T08:00:00-04:00", "ends": d_[0] + "T" + ends_et + ":00-04:00"}}]
            await A_.check_ship(zip="08108", low=60, high=70, alertList=al_); t_ = await rd(p_, "groundTag"); await c_.close(); return t_
        ny, la = await tz_tag("America/New_York", "14:30"), await tz_tag("America/Los_Angeles", "14:30")
        check("TIME-101", "Alert ends 2:30 PM Eastern on pickup day -> Review in both an Eastern and a Pacific browser", ny == la == "REVIEW", f"NY {ny} | LA {la}")
        ny, la = await tz_tag("America/New_York", "11:00"), await tz_tag("America/Los_Angeles", "11:00")
        check("TIME-102", "Alert ends 11 AM Eastern (before the noon pickup) -> not counted in either browser", ny == la == "SUGGESTED", f"NY {ny} | LA {la}")
        ny = await tz_tag("America/New_York", "12:30")
        check("ALERT-101", "Alert ends during the pickup afternoon (12:30 PM Eastern) -> Review", ny == "REVIEW", ny)
        # ---------- v2.5.3: reviewer round (on 2.5.2): real fetch times, a new day, 'works' only when everything else passes
        STORM = [{"properties": {"event": "Winter Storm Warning", "headline": "Winter Storm Warning", "severity": "Severe", "ends": "2099-01-01T18:00:00-05:00"}}]
        async def dimmed(pf): return await pf.evaluate("(()=>{const e=document.getElementById('stalemsg');return (e.hidden?'':e.innerText)+'|'+document.getElementById('res').classList.contains('stale')})()")
        async def focus(pf): await pf.evaluate("window.dispatchEvent(new Event('focus'))"); await pf.wait_for_timeout(300)
        cx, pf, A = await page_at(BASE_DAY)
        await A.check_ship(zip="60614", day=1, low=60, high=70)
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=4)); await pf.click("button.go"); await pf.wait_for_timeout(900)
        al = await rd(pf, "alAt"); fc = await rd(pf, "fcAt")
        check("CACHE-207", "Check again 4 min later from saved copies -> the results keep the real fetch times (not the re-check time)", al.startswith("2027-04-13T14:00") and fc.startswith("2027-04-13T14:00"), f"alerts {al} | forecast {fc}")
        await pf.evaluate("Object.assign(window.__m,{alertList:" + __import__("json").dumps(STORM) + "})")
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=6)); await tap_day(pf, 0); g1 = await rd(pf, "groundTag")
        check("CACHE-205", "Check at 0 and 4 min, storm warning at 5, tap a day at 6 -> alerts fetched again, Review", g1 == "REVIEW", g1)
        await cx.close()
        cx, pf, A = await page_at(BASE_DAY)
        await A.check_ship(zip="60614", low=60, high=70)
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=29)); await pf.click("button.go"); await pf.wait_for_timeout(900)
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=31)); await focus(pf); d1 = await dimmed(pf)
        check("CACHE-206", "Check again at 29 min (forecast from the saved copy) -> still dimmed at 31 min", "minutes old" in d1 and d1.endswith("|true"), d1)
        await cx.close()
        cx, pf, A = await page_at(BASE_DAY)
        await A.check_ship(zip="60614", low=60, high=70)
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=20)); await pf.fill("#zip", "08108"); await pf.click("button.go"); await pf.wait_for_timeout(900)
        await pf.clock.set_fixed_time(BASE_DAY + H(minutes=31)); await focus(pf); d2 = await dimmed(pf)
        check("CACHE-208", "New buyer at 20 min, Clementon forecast still from minute 0 -> dimmed at 31 min (oldest source counts)", "minutes old" in d2 and d2.endswith("|true"), d2)
        await cx.close()
        # a new day
        LATE = _dt.datetime(2027, 1, 7, 4, 58, tzinfo=UTC)  # Wed Jan 6, 11:58 PM Eastern
        cx, pf, A = await page_at(LATE)
        await A.check_ship(zip="08108", low=60, high=70); o0 = await pf.input_value("#day")
        await pf.clock.set_fixed_time(LATE + H(minutes=12)); await pf.click("button.go"); await pf.wait_for_timeout(900)
        dv1 = await pf.input_value("#day"); op1 = await pf.eval_on_selector_all("#day option", "e=>e.map(x=>x.value)"); sub1 = await A.txt("#placesub"); hd1 = await tltxt(pf, "#tldr .tl-v")
        check("DATE-101", "Open across midnight (Eastern) -> Check shipping drops Wed Jan 6 from the menu", o0 == "2027-01-06" and "2027-01-06" not in op1 and dv1 == op1[0], f"{o0} -> {dv1} | {op1[:3]}")
        check("DATE-102", "No result for the past day: summary and TL;DR are for a future day", "Jan 6" not in sub1 and "Jan 6" not in hd1, sub1[:120] + " | " + hd1[:120])
        await cx.close()
        cx, pf, A = await page_at(LATE)
        await A.check_ship(zip="08108", day=1, low=60, high=70); o0 = await pf.input_value("#day")
        await pf.clock.set_fixed_time(LATE + H(minutes=12)); await pf.click("button.go"); await pf.wait_for_timeout(900); dv1 = await pf.input_value("#day")
        check("DATE-103", "A future day she picked (Mon Jan 11) is kept across midnight", o0 == "2027-01-11" and dv1 == "2027-01-11", f"{o0} -> {dv1}")
        await cx.close()
        W6 = _dt.datetime(2027, 1, 6, 15, 0, tzinfo=UTC)
        cx, pf, A = await page_at(W6)
        await A.check_ship(zip="08108", low=60, high=70)
        await pf.clock.set_fixed_time(W6 + H(days=6)); await focus(pf)
        op1 = await pf.eval_on_selector_all("#day option", "e=>e.map(x=>x.value)"); d3 = await dimmed(pf)
        check("DATE-104", "Back after several days -> menu starts today (Tue Jan 12), results dimmed", op1[:1] == ["2027-01-12"] and d3.endswith("|true"), f"{op1[:2]} | {d3}")
        await cx.close()
        # 'works' only when everything else passes
        await a.check_ship(zip="60614", low=11, high=70, alertList=STORM)
        await pg.click("#cbtn button[data-b=XL]"); await pg.wait_for_timeout(300); h1 = await tltxt(pg, "#tldr .tl-v"); w1 = await tltxt(pg, "#tldr .tl-why")
        check("BOX-201", "Box too small plus a storm warning -> 'review before shipping', never 'works'; both reasons shown", "review" in h1.lower() and "works" not in h1 and "box" in h1.lower() and "alert" in w1.lower(), h1 + " | " + w1)
        await a.check_ship(zip="60614", low=11, high=40)
        gcard = await tltxt(pg, "#tldr .tl-c[data-svc=GROUND]")
        check("BOX-202", "Box too small plus a trip past the pack's life (Ground) -> Ground card names both", "change the box" in gcard.lower() and "heat pack's life" in gcard.lower(), gcard)
        await pg.click("#cbtn button[data-b=S]"); await pg.wait_for_timeout(300)
        # CI: the GitHub workflow must turn red when a test fails
        wf_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".github", "workflows", "tests.yml")
        wf = open(wf_path).read() if os.path.exists(wf_path) else ""
        check("CI-101", "GitHub workflow passes a failed test run through (bash with pipefail) and keeps the results", "pipefail" in wf and "shell: bash" in wf and "if: always()" in wf, "workflow not found" if not wf else wf[-200:])

        # ---------- v2.3: transit table from her 98 deliveries
        got = {}
        for stc in ["AZ", "CA", "MA", "VA", "MO", "NJ"]:
            await a.reset(); await pg.select_option("#st", stc); await pg.click("button.go"); await pg.wait_for_timeout(700)
            dd = await pg.eval_on_selector_all("#methods article:first-child dd", "e=>e.map(x=>x.textContent)")
            got[stc] = dd[2] if len(dd) > 2 else "?"
        exp = {"AZ": "3", "CA": "5", "MA": "2", "VA": "2", "MO": "2", "NJ": "1"}
        check("TRANSIT-001", "Ground days updated from her deliveries", all(got[k].startswith(v) for k, v in exp.items()), str(got))

        # ---------- v2.2.3: buffer default 12 h, one-time switch from a saved 24
        ctx = await b.new_context(); p2 = await ctx.new_page(); await p2.clock.set_fixed_time(BASE_DAY); await p2.add_init_script(MOCK); await p2.goto(url); await p2.wait_for_timeout(300)
        fresh = await p2.input_value("#buf")
        await p2.evaluate("localStorage.setItem('jsb-shipcheck-buffer-v1','24');localStorage.removeItem('jsb-shipcheck-buf12-v1')"); await p2.reload(); await p2.wait_for_timeout(300)
        moved = await p2.input_value("#buf")
        await p2.fill("#buf", "24"); await p2.dispatch_event("#buf", "change"); await p2.reload(); await p2.wait_for_timeout(300)
        kept = await p2.input_value("#buf"); await ctx.close()
        check("BUF-004", "Buffer starts at 12 h; saved 24 switches once; her later choice is kept", fresh == "12" and moved == "12" and kept == "24", f"fresh={fresh} moved={moved} kept={kept}")

        # ---------- alerts, time, version
        await a.check_ship(zip="60614", alerts="fail"); v = await a.view()
        check("ALR-001", "Failed alert checks say 'Couldn't check'", "Couldn't check weather alerts" in v["alerts"], v["alerts"][:120])
        et = await safe(pg, "(()=>{const d=todayET();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')})()===new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York'}).format(new Date())")
        check("TIME-001", "Ship days follow Eastern time", et is True, str(et))
        ver = await pg.inner_text("#ver"); await pg.click("#ver"); await pg.wait_for_timeout(200)
        op = await pg.evaluate("document.getElementById('vnotes').open"); await pg.keyboard.press("Escape")
        check("UI-003", "Version label + notes window", "Version" in ver and op, ver)
        check("JS-001", "No JavaScript errors", not errs, "; ".join(errs))
        await b.close()

    w = max(len(r[1]) for r in RESULTS)
    print(f"\nShip Check regression suite: {os.path.basename(path)} ({ver.split(' \u00b7 ')[0]})")
    for tid, name, ok, det in RESULTS:
        print(f"  {'PASS' if ok else 'FAIL'}  {tid:9} {name}" + ("" if ok else f"\n        got: {det}"))
    npass = sum(r[2] for r in RESULTS)
    print(f"\n{npass} of {len(RESULTS)} passed")
    return npass == len(RESULTS)

if __name__ == "__main__":
    sys.exit(0 if asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "index.html")) else 1)
