import multiprocessing
from playwright.sync_api import sync_playwright
import asyncio

def _scrape_worker(url, return_dict):
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, wait_until="networkidle")

            text = page.evaluate("() => document.body.innerText")
            html = page.content()

            browser.close()

        return_dict["text"] = text
        return_dict["html"] = html
        return_dict["error"] = None
    except Exception as e:
        return_dict["error"] = str(e)


async def scrape_page(url: str):
    """
    ASYNC wrapper:
    Internally runs sync Playwright in a worker process.
    Returns (text, html)
    """
    print(f"Loading JS page (worker): {url}")

    loop = asyncio.get_running_loop()
    manager = multiprocessing.Manager()
    return_dict = manager.dict()

    # Run worker process in executor to avoid blocking event loop
    def run_worker():
        p = multiprocessing.Process(target=_scrape_worker, args=(url, return_dict))
        p.start()
        p.join(45)
        if p.is_alive():
            p.kill()
            raise Exception("Scraper timeout")

    # Run synchronous worker using async wrapper
    await loop.run_in_executor(None, run_worker)

    if return_dict.get("error"):
        raise Exception("Scraper failed: " + return_dict["error"])

    return return_dict["text"], return_dict["html"]
