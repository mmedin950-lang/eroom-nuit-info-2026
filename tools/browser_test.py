"""Real-browser EROOM test.

Chrome (headless), cache disabled through the DevTools protocol, follows random
paths through the site by clicking real links. For every page it records every
network response: bytes on the wire (encodedDataLength, gzip included) and
decoded body size. It fails if any page change is not a reduction of at least
one third (until the 10 KB floor), or if any request fails / is unexpected.

Usage: python3 tools/browser_test.py http://localhost:8080/ [walks] [steps]
"""
import json, random, sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1]
WALKS = int(sys.argv[2]) if len(sys.argv) > 2 else 20
STEPS = int(sys.argv[3]) if len(sys.argv) > 3 else 11
LIMIT, FLOOR = 2 / 3, 10 * 1024
random.seed(2026)

def main():
    fails, rows, worst = [], [], {"wire": 0, "body": 0}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--disable-background-networking", "--disable-component-update"])
        for walk in range(WALKS):
            ctx = browser.new_context()
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)
            cdp.send("Network.enable")
            cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
            reqs = {}
            cdp.on("Network.responseReceived", lambda e: reqs.setdefault(e["requestId"], {}).update(
                url=e["response"]["url"], status=e["response"]["status"]))
            cdp.on("Network.dataReceived", lambda e: reqs.setdefault(e["requestId"], {}).__setitem__(
                "body", reqs.get(e["requestId"], {}).get("body", 0) + e["dataLength"]))
            cdp.on("Network.loadingFinished", lambda e: reqs.setdefault(e["requestId"], {}).__setitem__(
                "wire", e["encodedDataLength"]))
            cdp.on("Network.loadingFailed", lambda e: fails.append(f"request failed: {e.get('errorText')}"))

            def visit(action):
                reqs.clear()
                action()
                page.wait_for_load_state("load")
                page.wait_for_timeout(150)
                for r in reqs.values():
                    if r.get("status", 200) >= 400:
                        fails.append(f"HTTP {r['status']} {r.get('url')}")
                    if r.get("url", "").startswith("http") and not r["url"].startswith(BASE):
                        fails.append(f"third-party request {r['url']}")
                return {"url": page.url.replace(BASE, "/"), "n": len(reqs),
                        "wire": sum(r.get("wire", 0) for r in reqs.values()),
                        "body": sum(r.get("body", 0) for r in reqs.values()),
                        "live": page.locator("#live").inner_text() if page.locator("#live").count() else ""}

            path = [visit(lambda: page.goto(BASE))]
            for _ in range(STEPS):
                links = page.locator("a[href$='.html']")
                target = links.nth(random.randrange(links.count()))
                def click():
                    with page.expect_navigation(wait_until="load"):
                        target.click()
                path.append(visit(click))
            for a, b in zip(path, path[1:]):
                for m in ("wire", "body"):
                    if a[m] > FLOOR:
                        r = b[m] / a[m]
                        worst[m] = max(worst[m], r)
                        if r > LIMIT:
                            fails.append(f"walk {walk} [{m}] {a['url']} {a[m]} -> {b['url']} {b[m]} ratio {r:.3f}")
                    elif b[m] > FLOOR:
                        fails.append(f"walk {walk} [{m}] above floor after floor: {b['url']} {b[m]}")
            rows.append(path)
            ctx.close()
        browser.close()

    print("example walk (bytes on the wire / decoded / requests):")
    for s in rows[0]:
        print(f"  {s['url']:<24} {s['wire']:>8} {s['body']:>8} {s['n']:>3}")
    print(f"live meter text seen on step 2: {rows[0][1]['live']!r}")
    print(f"walks: {WALKS} x {STEPS} clicks   worst ratio wire: {worst['wire']:.3f}   decoded: {worst['body']:.3f}")
    json.dump(rows, open("browser-walks.json", "w"), indent=1)
    if fails:
        print("FAIL"); [print("  " + f) for f in fails[:30]]; sys.exit(1)
    print("PASS — real Chrome, cache disabled: every click cut the page weight by at least a third.")

main()
