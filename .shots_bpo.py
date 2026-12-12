#!/usr/bin/env python3
import json, os
from playwright.sync_api import sync_playwright
BASE=os.environ.get("PORTAL_BASE","http://127.0.0.1:8088"); API=os.environ.get("API_BASE","http://127.0.0.1:8099")
TOKEN=os.environ["KRSYS_PILOT_PORTAL_TOKEN"]; CHROME="/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT="/workspace/work/kr-ax-cloud/screenshots/bpo"
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME,args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":900})
    pg.goto(f"{BASE}/portal/", wait_until="domcontentloaded")
    pg.evaluate(f"localStorage.setItem('krx.portal.api', {json.dumps(API)})")
    pg.goto(f"{BASE}/portal/", wait_until="domcontentloaded")
    pg.fill("#tokenInput", TOKEN); pg.click("#loginBtn"); pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
    pg.click("button[data-view=bpo]"); pg.wait_for_selector("#bpoCards .bpo-card", timeout=30000)
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(500)
    pg.screenshot(path=f"{OUT}/vp-1440-01-top.png")
    pg.click("#bpoCards [data-bpo-service=trade_docs]"); pg.wait_for_timeout(600)
    pg.evaluate("document.querySelector('#view-bpo').scrollIntoView({block:'start'})"); pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/vp-1440-02-form.png")
    pg.evaluate("document.querySelector('#bpoFormPanel').scrollIntoView({block:'start'})"); pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/vp-1440-03-form-top.png")
    b.close()
