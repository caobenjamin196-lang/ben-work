"""Optional Playwright check. Start run_qa.py separately. Synthetic account only."""
import json
import secrets
import time
import urllib.request
import uuid

import auth
import qa_local
from run_qa import configure

URL = "http://127.0.0.1:8512/"


def sweep(pg):
    nav = pg.locator(".st-key-bottomnav")
    for label, target in (("计划", '[class*="st-key-card_plan_"]'), ("记录", ".st-key-card_log"),
                          ("趋势", ".st-key-card_review"), ("我的", ".st-key-me_logout"),
                          ("今日", ".st-key-quick_water")):
        before = time.monotonic()
        nav.locator("button").filter(has=pg.get_by_text(label, exact=True)).click()
        pg.locator(target).first.wait_for(state="visible")
        print(label, round((time.monotonic()-before)*1000), "ms")


def main():
    configure()
    from playwright.sync_api import sync_playwright
    from tempfile import TemporaryDirectory
    email = uuid.uuid4().hex + "@example.test"
    password = secrets.token_urlsafe(24)
    auth.sign_up("demo-key", email, password)
    url = f"http://{qa_local.AUTH}/emulator/v1/projects/{qa_local.PROJECT}/oobCodes"
    with qa_local.local_open(urllib.request.Request(url), 5) as resp:
        code = next(x["oobCode"] for x in json.load(resp)["oobCodes"] if x["email"] == email)
    auth.call("demo-key", "update", {"oobCode":code})
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        for stage in ("login", "reopen", "signed_out"):
            ctx = pw.chromium.launch_persistent_context(folder, viewport={"width":393,"height":852}, locale="zh-CN")
            try:
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                pg.set_default_timeout(15000)
                pg.goto(URL, wait_until="domcontentloaded")
                pg.get_by_text("本地模拟测试", exact=False).first.wait_for()
                if stage == "login":
                    pg.locator(".st-key-in_email input").fill(email)
                    pg.locator(".st-key-in_pw input").fill(password)
                    pg.locator(".st-key-remember_login label").first.click()
                    pg.get_by_role("button", name="登录", exact=True).click()
                    pg.get_by_role("button", name="生成我的专属方案").click()
                    pg.locator(".st-key-quick_water").wait_for()
                    sweep(pg)
                elif stage == "reopen":
                    pg.locator(".st-key-quick_water").wait_for()
                    pg.locator(".st-key-bottomnav").get_by_text("我的", exact=True).click()
                    pg.locator(".st-key-me_logout button").click()
                    pg.locator(".st-key-in_email input").wait_for()
                else:
                    pg.locator(".st-key-in_email input").wait_for()
                print("PASS",stage)
            finally:
                ctx.close()


if __name__ == "__main__":
    main()
