import asyncio
from pyppeteer import launch

async def fetch_page(url: str):
    browser = await launch(
        headless=True,
        args=['--no-sandbox', '--disable-setuid-sandbox']
    )
    page = await browser.newPage()

    try:
        await page.goto(url, waitUntil='networkidle2', timeout=60000)
        html = await page.content()
        text = await page.evaluate("""() => document.body.innerText""")
    finally:
        await browser.close()

    return text, html
 
