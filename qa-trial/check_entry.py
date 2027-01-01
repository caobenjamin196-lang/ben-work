"""Check rendered masks and meal disclosure in a disposable local Streamlit server."""
import shutil
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright, expect

URL = "http://127.0.0.1:8697"
ICONS = ("camera", "text", "repeat", "book", "bowl", "pen")


def check(page, lang):
    page.goto(URL + "/?lang=" + lang, wait_until="domcontentloaded")
    buttons = page.locator(".st-key-recmode button")
    expect(buttons).to_have_count(6, timeout=25000)
    for width in (360, 393, 1280):
        page.set_viewport_size({"width": width, "height": 850})
        icons = buttons.evaluate_all("""async nodes => {
            await document.fonts.ready;
            return Promise.all(nodes.map(async b => {
                const style = getComputedStyle(b, '::before');
                const url = style.maskImage.split('"')[1];
                if (!url || style.width === '0px' || style.height === '0px' ||
                    style.backgroundColor === 'rgba(0, 0, 0, 0)') return 'no mask';
                const image = new Image();
                image.src = url;
                await image.decode();
                const box = b.getBoundingClientRect();
                if (box.left < 0 || box.right > innerWidth + 1) return 'off screen';
                return url.split('/').pop();
            }));
        }""")
        assert icons == [i + ".svg" for i in ICONS], (lang, width, icons)
        detail = page.locator("details").filter(has_text="Ver detalle" if lang == "es" else "查看明细")
        second = detail.locator(":scope > div")
        expect(second).to_contain_text("Tomate" if lang == "es" else "西红柿")
        expect(second).to_be_hidden()
        detail.locator("summary").click()
        expect(second).to_be_visible()
        detail.locator("summary").click()
        expect(second).to_be_hidden()
        print("PASS", lang, width, "six icons and meal details", flush=True)
    page.set_viewport_size({"width": 360, "height": 850})
    buttons.last.click()
    expect(page.get_by_text("selected-manual", exact=True)).to_be_visible()
    print("PASS", lang, "manual selection", flush=True)


if __name__ == "__main__":
    chrome = shutil.which("google-chrome")
    assert chrome, "Chrome unavailable"
    server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "qa_entry_fixture.py",
                               "--server.headless=true", "--server.address=127.0.0.1", "--server.port=8697"])
    try:
        for _ in range(60):
            if server.poll() is not None:
                raise RuntimeError("Streamlit exited")
            try:
                with urllib.request.urlopen(URL + "/_stcore/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            time.sleep(.5)
        else:
            raise RuntimeError("Streamlit startup timed out")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome)
            for language in ("zh", "es"):
                page = browser.new_page(viewport={"width": 360, "height": 850}, has_touch=True)
                try:
                    check(page, language)
                finally:
                    page.close()
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=15)
