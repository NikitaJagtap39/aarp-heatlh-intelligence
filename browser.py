#browser.py
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, TimeoutError
import asyncio
import random


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.1 Safari/605.1.15",
]


class Browser:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None

    async def start(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=True)
        self.page = await self.browser.new_page(user_agent=random.choice(USER_AGENTS))

    async def get_soup(self, url):
        await self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
        await self.page.wait_for_timeout(5000)

        await self.page.evaluate("""
            async () => {
                await new Promise(resolve => {
                    let lastHeight = 0;
                    let sameHeightCount = 0;

                    const timer = setInterval(() => {
                        window.scrollBy(0, 700);

                        const currentHeight = document.body.scrollHeight;

                        if (currentHeight === lastHeight) {
                            sameHeightCount++;
                        } else {
                            sameHeightCount = 0;
                            lastHeight = currentHeight;
                        }

                        if (sameHeightCount >= 6) {
                            clearInterval(timer);
                            resolve();
                        }
                    }, 700);
                });
            }
        """)

        try:
            await self.page.wait_for_selector(
                ".js-mvc-offer-recommended-article-pack-title",
                timeout=30000
            )
            await self.page.wait_for_timeout(2000)
        except TimeoutError:
            await self.page.wait_for_timeout(10000)

        html = await self.page.content()
        return BeautifulSoup(html, "lxml")

    async def close(self):
        await self.browser.close()
        await self.playwright.stop()


async def fetch_article_body(browser, url, base_url):
    if not url or url == "N/A":
        return "N/A"

    if url.startswith("/"):
        url = base_url + url

    page = None
    try:
        page = await browser.new_page(user_agent=random.choice(USER_AGENTS))

        # Block unnecessary resources to speed up load
        await page.route("**/*", lambda route: (
            route.abort()
            if route.request.resource_type in ["image", "media", "font", "stylesheet"]
            else route.continue_()
        ))

        await page.goto(url, wait_until="domcontentloaded", timeout=60000)

        # Wait for actual paragraphs to appear
        try:
            await page.wait_for_selector(
                ".uxdia-o-article-rail p",
                timeout=15000
            )
        except TimeoutError:
            pass

        await page.wait_for_timeout(1500)

        html = await page.content()
        await page.close()

        soup = BeautifulSoup(html, "lxml")

        # Remove all noise blocks before extracting text
        noise_selectors = [
            "nav", "header", "footer", "script", "style",
            ".uxdia-o-right-rail",
            ".uxdiaCacheableXF",
            ".recommendationSection",
            ".mvc-inline-mbo-container",
            ".advertisement",
            ".microForm",
            "[class*='newsletter']",
            "[class*='social']",
            "section",
        ]

        for selector in noise_selectors:
            for el in soup.select(selector):
                el.decompose()

        content_tags = soup.select(
            ".uxdia-o-article-rail p, .uxdia-o-article-rail h2, "
            ".uxdia-o-article-rail h3, .uxdia-o-article-rail h4, "
            ".uxdia-o-article-rail ul, .uxdia-o-article-rail ol"
        )

        if not content_tags:
            content_tags = soup.select("p, h2, h3, h4, ul, ol")

        lines = []
        for tag in content_tags:
            text = tag.get_text(" ", strip=True)
            if text and len(text) > 10:
                lines.append(text)

        return " ".join(lines) if lines else "N/A"

    except Exception as e:
        if page:
            await page.close()
        return f"Failed to fetch: {e}"


async def fetch_all_articles(browser, articles, base_url, max_concurrent=5):
    semaphore = asyncio.Semaphore(max_concurrent)

    async def fetch_with_semaphore(article):
        async with semaphore:
            body = await fetch_article_body(browser, article["link"], base_url)
            return {**article, "body": body}

    return await asyncio.gather(*[fetch_with_semaphore(a) for a in articles])


async def fetch_event_details(browser, url):
    """
    Scrape an event detail page for structured fields.
    The page uses a label/value grid: pairs of .cmp-text--font-large sibling divs
    where the first contains a <b>Label</b> and the second contains the value.
    """
    page = None
    try:
        page = await browser.new_page(user_agent=random.choice(USER_AGENTS))

        await page.route("**/*", lambda route: (
            route.abort()
            if route.request.resource_type in ["image", "media", "font", "stylesheet"]
            else route.continue_()
        ))

        await page.goto(url, wait_until="domcontentloaded", timeout=60000)

        try:
            await page.wait_for_selector(".cmp-text--font-large", timeout=15000)
        except TimeoutError:
            pass

        await page.wait_for_timeout(1500)

        html = await page.content()
        await page.close()

        soup = BeautifulSoup(html, "lxml")

        # ── Build a label→value map from .cmp-text--font-large sibling pairs ──
        # Structure: a label div contains a <b>Label</b> inside its .cmp-text,
        # and the immediately following sibling div (no <b>) holds the value.
        label_map = {}
        font_large_divs = soup.select(".cmp-text--font-large")

        for div in font_large_divs:
            cmp = div.select_one(".cmp-text")
            if not cmp:
                continue
            b_tag = cmp.find("b")
            if b_tag:
                # This is a label div — find the next sibling for the value
                label_text = b_tag.get_text(strip=True).lower()
                next_sib = div.find_next_sibling("div")
                while next_sib:
                    next_cmp = next_sib.select_one(".cmp-text")
                    if next_cmp and not next_cmp.find("b"):
                        value = next_cmp.get_text(" ", strip=True)
                        if value:
                            label_map[label_text] = value
                        break
                    next_sib = next_sib.find_next_sibling("div")

        date_val     = label_map.get("date")
        time_val     = label_map.get("time")
        location_val = label_map.get("location")

        # ── Full description from the cvent rich-text container ──────────────
        desc_div = soup.select_one(".css-vsf5of")
        if desc_div:
            paras = [
                p.get_text(" ", strip=True)
                for p in desc_div.find_all(
                    ["p", "h2", "h3", "h4", "li"], recursive=True
                )
                if len(p.get_text(strip=True)) > 5
            ]
            full_description = " ".join(paras) if paras else None
        else:
            full_description = None

        return {
            "date":             date_val,
            "time":             time_val,
            "location":         location_val,
            "full_description": full_description,
        }

    except Exception as e:
        if page:
            await page.close()
        return {
            "date":             None,
            "time":             None,
            "location":         None,
            "full_description": f"Failed to fetch: {e}",
        }


async def fetch_all_event_details(browser, events, base_url, max_concurrent=5):
    semaphore = asyncio.Semaphore(max_concurrent)

    async def fetch_one(event):
        async with semaphore:
            url = event["link"]
            if url and url != "N/A" and not url.startswith("http"):
                url = base_url + url
            details = await fetch_event_details(browser, url)
            # Use card-level date_range as fallback if detail page returned nothing
            if not details.get("date") and event.get("date_range"):
                details["date"] = event["date_range"]
            return {**event, **details}

    return await asyncio.gather(*[fetch_one(e) for e in events])