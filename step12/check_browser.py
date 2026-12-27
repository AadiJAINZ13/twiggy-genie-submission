"""Optional headless-browser smoke on disposable local commerce data.

Developer-only: requires Playwright and a Chromium installation. No live provider.
"""
import asyncio
import logging
import os
from pathlib import Path
import shutil
import socket
from tempfile import TemporaryDirectory
import secrets
import uvicorn

async def exercise(url):
    from playwright.async_api import async_playwright, expect
    async with async_playwright() as p:
        exe=os.getenv("TWIGGY_CHROMIUM") or shutil.which("chromium") or shutil.which("google-chrome")
        browser=await p.chromium.launch(executable_path=exe,headless=True,args=["--no-sandbox"])
        page=await browser.new_page(viewport={"width":1440,"height":900},color_scheme="light")
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        try:
            await page.goto(url+"/account")
            await expect(page.locator("#accountTitle")).to_have_text("Sign in to Genie")
            await page.locator("#username").fill("demo@example.com")
            await page.locator("#password").fill("fixture-password-only")
            await page.locator("#signIn").click()
            await expect(page.locator("#accountError")).to_contain_text("do not use an email")
            await page.locator("#showPassword").click()
            await expect(page.locator("#password")).to_have_attribute("type","text")
            await page.locator("#showPassword").click()
            await expect(page.locator("#password")).to_have_attribute("type","password")
            await page.locator("#register").click()
            await expect(page.locator("#profileFields")).to_be_visible()
            await page.locator("#cancelRegister").click()
            await expect(page.locator("#profileFields")).to_be_hidden()
            await page.locator("#register").click()
            username="browser_"+secrets.token_hex(5)
            password=secrets.token_urlsafe(20)
            await page.locator("#username").fill(username)
            await page.locator("#password").fill(password)
            await page.locator("#budget").fill("299")
            await page.locator('input[value="peanut"]').check()
            await page.locator("#register").click()
            await expect(page.locator("#accountTitle")).to_have_text("Account created. Sign in")
            await page.locator("#password").fill("short")
            await page.locator("#signIn").click()
            await expect(page.locator("#accountError")).to_contain_text("12–128")
            await page.locator("#password").fill(password)
            await page.locator("#password").press("Enter")
            await expect(page.locator("#chatMain")).to_be_visible()
            # Exercise the new guide in the real browser before normal smoke.
            await page.locator("#demoGuide summary").click()
            await page.locator("#text").fill("unsent draft")
            await page.locator("#demoHinglish").click()
            await expect(page.locator("#text")).to_have_value("unsent draft")
            await page.locator("#text").fill("")
            await page.locator("#demoPair").click()
            await expect(page.locator("#text")).to_have_value("veg up to 1 within 1 minute no peanut")
            await page.locator("#text").fill("")
            await page.locator("#demoHinglish").click()
            await expect(page.locator("#text")).to_have_value("mujhe ek veg dosa chahiye 300 rupaye tak 30 minute ke andar bina peanut")
            await expect(page.locator("#history .me")).to_have_count(0)
            await page.locator("#text").fill("")
            await page.locator("#demoDecision").click()
            await expect(page.locator("#panelDecision")).to_be_visible()
            await page.locator("#tabCart").click()
            await page.locator("#demoGuide summary").click()
            await page.locator("#featureSelect").select_option("graph")
            await page.locator("#prepareFeature").click()
            await expect(page.locator("#text")).to_have_value("graph nashta | veg | under 300 | no peanut")
            await page.locator("#text").fill("")
            await page.locator("#orderHistory").click()
            await expect(page.locator("#orderHistoryList")).to_contain_text("No simulated orders yet.")
            if os.getenv("TWIGGY_SCREEN_DIR"):
                await page.screenshot(path=str(Path(os.environ["TWIGGY_SCREEN_DIR"])/"desktop.png"))
            await page.locator("#themeToggle").click()
            await expect(page.locator("html")).to_have_attribute("data-theme","dark")
            await page.locator("#themeToggle").click()
            await expect(page.locator("html")).to_have_attribute("data-theme","light")
            await page.get_by_text("Something spicy",exact=True).click()
            await expect(page.locator(".dish").first).to_be_visible()
            await expect(page.locator(".dish").first.locator(".dish-meta")).to_contain_text("min")
            await page.locator(".dish").first.get_by_text("Why this dish?").click()
            await expect(page.locator(".dish").first.locator("details")).to_have_attribute("open","")
            await page.locator(".dish").first.get_by_role("button",name="Add +").click()
            await expect(page.locator("#cartCount")).to_have_text("1")
            await page.get_by_role("button",name="Review order").click()
            await expect(page.locator(".review")).to_be_visible()
            await page.locator(".review").get_by_role("button",name="Cancel").click()
            await expect(page.locator(".review")).to_be_hidden()
            await page.get_by_role("button",name="Review order").click()
            await page.locator(".review").get_by_role("button",name="Confirm",exact=False).click()
            await expect(page.locator(".receipt")).to_be_visible()
            await expect(page.locator("#cartCount")).to_have_text("0")
            await page.locator("#orderHistory").click()
            await expect(page.locator("#orderHistoryList")).to_contain_text("placed")
            await page.locator("#tabActivity").click()
            await expect(page.locator("#panelActivity")).to_be_visible()
            await expect(page.locator("#panelCart")).to_be_hidden()
            await page.locator("#tabActivity").press("ArrowRight")
            await expect(page.locator("#panelAnalytics")).to_be_visible()
            await expect(page.locator("#analytics")).to_contain_text("Observed simulated orders")
            if os.getenv("TWIGGY_SCREEN_DIR"):
                await page.screenshot(path=str(Path(os.environ["TWIGGY_SCREEN_DIR"])/"analytics.png"))
            await page.set_viewport_size({"width":390,"height":844})
            await page.locator("#basket").click()
            await expect(page.locator("#panelCart")).to_be_visible()
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"mobile horizontal overflow"
            await page.set_viewport_size({"width":320,"height":720})
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"),"narrow mobile horizontal overflow"
            await page.locator("#themeToggle").click()
            await expect(page.locator("html")).to_have_attribute("data-theme","dark")
            if os.getenv("TWIGGY_SCREEN_DIR"):
                await page.screenshot(path=str(Path(os.environ["TWIGGY_SCREEN_DIR"])/"mobile.png"),full_page=True)
            await page.locator("#logout").click()
            await expect(page.locator("#accountTitle")).to_have_text("Sign in to Genie")
            await expect(page.locator("html")).to_have_attribute("data-theme","dark")
            assert not errors,errors
        finally:
            await browser.close()
    print("PASS: real Chromium desktop/mobile, invalid username and password, password visibility, keyboard login, nested prompt click, authentication, theme persistence, cart review/cancel/confirm, tabs and analytics")

async def main():
    logging.getLogger("mcp").setLevel(logging.WARNING)
    with TemporaryDirectory() as temp,socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        os.environ.update(PORT=str(port),GENIE_USE_LLM="0",TWIGGY_PUBLIC_ORIGIN="",GENIE_API_KEY="",WEB_CONCURRENCY="1",TWIGGY_CONTAINER="0",
                          TWIGGY_USER_DB=str(Path(temp)/"users.sqlite3"))
        from twiggy_catalog.__main__ import read_source,prepare,build,DEFAULT_DB
        build(DEFAULT_DB,prepare(*read_source()))
        from main import app
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            for _ in range(200):
                if server.started:break
                if task.done():await task;raise RuntimeError("Startup failed")
                await asyncio.sleep(.05)
            else:raise RuntimeError("Startup timeout")
            await exercise(f"http://127.0.0.1:{port}")
        finally:
            server.should_exit=True
            await task
    print("PREMIUM_UI_BROWSER_OK")

if __name__=="__main__":
    asyncio.run(main())
