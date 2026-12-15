"""Compare original and optimized game at a project-style subpath."""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")
out = Path(sys.argv[2])
def exercise(browser, variant, mobile, lite):
    ctx = browser.new_context(viewport={"width": 390 if mobile else 1280, "height": 844 if mobile else 800}, is_mobile=mobile, has_touch=mobile, device_scale_factor=1)
    page = ctx.new_page()
    errors, failed = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("requestfailed", lambda r: failed.append(r.url) if "/assets/game/" in r.url and "ERR_ABORTED" not in (r.failure or "") else None)
    page.on("response", lambda r: failed.append(r.url) if r.status >= 400 and "/assets/game/" in r.url else None)
    url = f"{base}/{variant}/" + ("?lite" if lite else "")
    def ready():
        page.goto(url, wait_until="domcontentloaded", timeout=180000)
        page.locator(".notice").wait_for(state="detached", timeout=180000)
        page.locator("#choices button").first.wait_for(state="visible")
    ready()
    timing = page.evaluate("() => ({readyMs: performance.now(), htmlTransfer:performance.getEntriesByType('navigation')[0].transferSize, resourceBytes:performance.getEntriesByType('resource').reduce((s,x)=>s+x.transferSize,0), resources:performance.getEntriesByType('resource').length})")
    menu = page.locator("#choices button").all_text_contents()
    assert len(menu) == 5
    page.locator("#swapHero").click()
    hero = page.locator("#swapHero").inner_text()
    page.locator("#showCredits").evaluate("(el) => el.click()")
    page.locator("#credits").wait_for(state="visible")
    assert "ASHKAN FEKRI" in page.locator("#credits").inner_text()
    page.locator("#closeCredits").click()
    modes = []
    for game in range(1,6):
        ready()
        page.locator(f'#choices button[data-game="{game}"]').click()
        page.wait_for_function("() => !document.querySelector('#chapters').hidden || document.querySelector('#edition') && !document.querySelector('#edition').hidden", timeout=30000)
        if page.locator(".browseQuest").is_visible():
            page.locator(".browseQuest").click()
        page.wait_for_timeout(700)
        chapters = page.locator("#chapters")
        modes.append({"title": chapters.get_attribute("aria-label"),
                      "episodes": chapters.locator("[data-episode]").count(),
                      "heroes": chapters.locator("[data-hero]").count(),
                      "buttons": chapters.locator("button:visible").all_text_contents()})
    # Let the browser finish background loads; record failures rather than hiding them.
    page.wait_for_timeout(2500)
    ctx.close()
    return {"menu":menu, "hero":hero, "modes":modes, "errors":errors, "failedAssets":failed, "timing":timing}
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    report = {}
    for name,mobile,lite in [("desktop",False,False),("mobile-lite",True,True)]:
        old = exercise(browser,"original",mobile,lite)
        new = exercise(browser,"optimized",mobile,lite)
        report[name] = {"original":old,"optimized":new}
        out.write_text(json.dumps(report,indent=2))
        for key in ["menu","hero","modes"]:
            assert old[key] == new[key], f"{name}: changed {key}"
        assert not new["failedAssets"], f"{name}: missing assets"
        assert set(new["errors"]) <= set(old["errors"]), f"{name}: new browser exceptions"
    browser.close()
print("Browser smoke checks passed: both modes, hero switch, credits, all five game menus.")
