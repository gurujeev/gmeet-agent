import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(
            "http://127.0.0.1:9222"
        )

        page = None

        for context in browser.contexts:
            for tab in context.pages:
                if "meet.google.com" in tab.url:
                    page = tab
                    break

        if page is None:
            print("Google Meet tab not found.")
            await browser.close()
            return

        print("Connected:", page.url)
        print("Turn captions ON and ask someone to speak.")

        for i in range(15):
            result = await page.evaluate("""
            () => {
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 &&
                           s.display !== "none" &&
                           s.visibility !== "hidden";
                };

                const candidates = [
                    ...document.querySelectorAll(
                        '[aria-live], [role="region"], ' +
                        '[role="log"], [role="status"]'
                    )
                ].filter(visible);

                const buttons = [
                    ...document.querySelectorAll('button')
                ].filter(b => /caption|subtitle/i.test(
                    b.getAttribute('aria-label') || ''
                )).map(b => ({
                    label: b.getAttribute('aria-label'),
                    pressed: b.getAttribute('aria-pressed'),
                    text: b.innerText
                }));

                return {
                    regions: candidates.slice(0, 25).map(el => ({
                        tag: el.tagName,
                        role: el.getAttribute('role'),
                        ariaLabel: el.getAttribute('aria-label'),
                        ariaLive: el.getAttribute('aria-live'),
                        className: String(el.className),
                        text: (el.innerText || '').trim().slice(0, 500)
                    })),
                    captionButtons: buttons,
                    bodyText: (document.body.innerText || '')
                        .slice(-1500)
                };
            }
            """)

            print(f"\\n--- CHECK {i + 1} ---")
            print(result)

            await asyncio.sleep(1)

        await browser.close()

asyncio.run(main())
