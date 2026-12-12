#!/usr/bin/env python3
import json, os
from playwright.sync_api import sync_playwright
BASE=os.environ.get("PORTAL_BASE","http://127.0.0.1:8088"); API=os.environ.get("API_BASE","http://127.0.0.1:8099")
TOKEN=os.environ["KRSYS_PILOT_PORTAL_TOKEN"]; CHROME="/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME,args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":900})
    logs=[]
    pg.on("console", lambda m: logs.append((m.type, m.text[:300])))
    pg.on("pageerror", lambda e: logs.append(("pageerror", str(e)[:400])))
    pg.on("response", lambda r: logs.append(("http", f"{r.status} {r.url}")) if "/bpo" in r.url else None)
    pg.goto(f"{BASE}/portal/", wait_until="domcontentloaded")
    pg.evaluate(f"localStorage.setItem('krx.portal.api', {json.dumps(API)})")
    pg.goto(f"{BASE}/portal/", wait_until="domcontentloaded")
    pg.fill("#tokenInput", TOKEN); pg.click("#loginBtn")
    pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
    pg.click("button[data-view=bpo]"); pg.wait_for_selector("#bpoCards .bpo-card", timeout=30000)
    pg.click("#bpoCards [data-bpo-service=finance_assist]"); pg.wait_for_timeout(500)
    print("form fields", pg.locator("#bpoFormFields .field").count())
    pg.click("#bpoSampleBtn"); pg.wait_for_timeout(1200)
    print("sales sample len", len(pg.input_value("#bpf_sales_csv")))
    pg.click("#bpoRunBtn"); pg.wait_for_timeout(6000)
    print("alert:", pg.inner_text("#alertBox")[:300])
    print("toast:", pg.inner_text("#toast")[:200])
    print("result hidden:", pg.get_attribute("#bpoResultPanel","hidden"))
    print("btn label:", pg.inner_text("#bpoRunBtn"))
    pg.screenshot(path="/workspace/work/kr-ax-cloud/screenshots/bpo/debug.png", full_page=True)
    for l in logs[-30:]: print(l)
    b.close()
