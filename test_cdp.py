import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(
            "http://127.0.0.1:9222"
        )

        print("Connected successfully!")

        for context in browser.contexts:
            for page in context.pages:
                print("URL:", page.url)
                print("Closed:", page.is_closed())

        # Disconnect without closing your Chrome
        await browser.close()

asyncio.run(main())