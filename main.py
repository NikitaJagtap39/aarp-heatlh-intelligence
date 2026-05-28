#main.py

import asyncio
import os
import json
from datetime import datetime
from dotenv import load_dotenv
from browser import Browser, fetch_all_articles, fetch_all_event_details
from extractors import (
    find_article_by_category,
    extract_recommended_article_cards,
    extract_legal_article_cards,
    extract_trending_health_articles,
    extract_recalls_articles,
    extract_you_may_also_like_articles,
    extract_membership_articles,
    extract_event_cards,
)
from utils import clean_text, extract_base_url
from playwright.async_api import async_playwright
from groq import Groq
import asyncpg

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT")),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))


async def get_db_connection():
    return await asyncpg.connect(**DB_CONFIG)


async def setup_tables(conn):
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS page_info (
            id SERIAL PRIMARY KEY,
            url TEXT UNIQUE,
            heading TEXT,
            description TEXT,
            last_updated TIMESTAMP
        )
    """)

    await conn.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id SERIAL PRIMARY KEY,
            section TEXT,
            category TEXT,
            title TEXT,
            description TEXT,
            link TEXT,
            body TEXT,
            appearance_count INTEGER DEFAULT 1,
            first_seen TIMESTAMP,
            last_seen TIMESTAMP,
            UNIQUE (link, section)
        )
    """)

    await conn.execute("""
        CREATE TABLE IF NOT EXISTS article_events (
            id               SERIAL PRIMARY KEY,
            article_id       INTEGER REFERENCES articles(id),
            link             TEXT UNIQUE,
            date             TEXT,
            time             TEXT,
            location         TEXT,
            full_description TEXT,
            summary          TEXT,
            scraped_at       TIMESTAMP
        )
    """)

    # Non-destructive migration — add summary column if upgrading from old schema
    await conn.execute("""
        ALTER TABLE article_events
        ADD COLUMN IF NOT EXISTS summary TEXT
    """)


async def load_fetched_links(conn):
    rows = await conn.fetch("SELECT link FROM articles")
    return set(row["link"] for row in rows)


async def save_page_info(conn, url, heading, description):
    await conn.execute("""
        INSERT INTO page_info (url, heading, description, last_updated)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (url) DO UPDATE
        SET heading = $2,
            description = $3,
            last_updated = $4
    """, url, heading, description, datetime.now())


async def save_articles(conn, section, articles):
    now = datetime.now()
    for article in articles:
        existing = await conn.fetchrow(
            "SELECT id, appearance_count FROM articles WHERE link = $1 AND section = $2",
            article.get("link", "N/A"),
            section
        )

        if existing:
            await conn.execute("""
                UPDATE articles
                SET appearance_count = appearance_count + 1,
                    last_seen = $1,
                    body = $2
                WHERE link = $3 AND section = $4
            """, now, article.get("body", "N/A"), article.get("link", "N/A"), section)
        else:
            await conn.execute("""
                INSERT INTO articles (section, category, title, description, link, body, appearance_count, first_seen, last_seen)
                VALUES ($1, $2, $3, $4, $5, $6, 1, $7, $7)
            """,
                section,
                article.get("category", "N/A"),
                article.get("title", "N/A"),
                article.get("description", "N/A"),
                article.get("link", "N/A"),
                article.get("body", "N/A"),
                now
            )


def summarize_event(title, category, date, time, location, full_description):
    """Call Groq to produce a clean 2-3 sentence summary of an event."""
    context_parts = [f"Event Title: {title}"]
    if category and category != "N/A":
        context_parts.append(f"Category: {category}")
    if date:
        context_parts.append(f"Date: {date}")
    if time:
        context_parts.append(f"Time: {time}")
    if location:
        context_parts.append(f"Location: {location}")
    if full_description:
        context_parts.append(f"Description:\n{full_description[:2000]}")

    context = "\n".join(context_parts)

    prompt = f"""You are summarizing an AARP event listing.

{context}

Write a clear, friendly 2-3 sentence summary of this event that tells someone:
- What the event is about
- Who it is for
- Any important practical details (cost, format, requirements)

Return ONLY the summary text, no labels, no markdown, no extra text.
"""

    try:
        response = groq_client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=[
                {
                    "role": "system",
                    "content": "You are a concise, friendly event summarizer. Return plain text only."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            max_tokens=200,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"  [GROQ ERROR] Could not summarize event: {e}")
        return None


async def save_event(conn, event, now):
    """Upsert an event into articles + article_events tables."""

    # ── articles table ──────────────────────────────────────────────────────
    existing = await conn.fetchrow(
        "SELECT id FROM articles WHERE link = $1 AND section = $2",
        event["link"], "memberships_and_events"
    )

    if existing:
        article_id = existing["id"]
        await conn.execute("""
            UPDATE articles
            SET appearance_count = appearance_count + 1,
                last_seen = $1,
                body = $2
            WHERE id = $3
        """, now, event.get("full_description") or "N/A", article_id)
    else:
        article_id = await conn.fetchval("""
            INSERT INTO articles
                (section, category, title, description, link, body,
                 appearance_count, first_seen, last_seen)
            VALUES ($1, $2, $3, $4, $5, $6, 1, $7, $7)
            RETURNING id
        """,
            "memberships_and_events",
            event.get("category", "N/A"),
            event.get("title", "N/A"),
            event.get("description", "N/A"),
            event["link"],
            event.get("full_description") or "N/A",
            now,
        )

    # ── article_events table ────────────────────────────────────────────────
    await conn.execute("""
        INSERT INTO article_events
            (article_id, link, date, time, location, full_description, summary, scraped_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        ON CONFLICT (link) DO UPDATE
        SET date             = $3,
            time             = $4,
            location         = $5,
            full_description = $6,
            summary          = $7,
            scraped_at       = $8
    """,
        article_id,
        event["link"],
        event.get("date"),
        event.get("time"),
        event.get("location"),
        event.get("full_description"),
        event.get("summary"),
        now,
    )


async def get_page_info(conn, url):
    return await conn.fetchrow("SELECT * FROM page_info WHERE url = $1", url)


def get_new_articles(current_articles, fetched_links):
    return [a for a in current_articles if a["link"] not in fetched_links]


async def main():
    url = input("Enter the AARP page URL: ")
    base_url = extract_base_url(url)

    # --- connect to database ---
    conn = await get_db_connection()
    await setup_tables(conn)

    fetched_links = await load_fetched_links(conn)
    first_run = not bool(fetched_links)

    # --- start browser for main page ---
    browser = Browser()
    await browser.start()

    soup = await browser.get_soup(url)
    await browser.close()

    # --- extract page info ---
    heading = soup.find("h1", class_="cmp-title__text")

    description = None
    if heading:
        description_block = heading.find_next("div", class_="cmp-text")
        if description_block:
            paragraph = description_block.find("p")
            if paragraph:
                description = clean_text(paragraph)

    current_heading = clean_text(heading)
    current_description = description if description else "N/A"

    # --- check for page info changes ---
    existing_page_info = await get_page_info(conn, url)
    if existing_page_info:
        if existing_page_info["heading"] != current_heading:
            print(f"Heading changed: '{existing_page_info['heading']}' → '{current_heading}'")
        if existing_page_info["description"] != current_description:
            print("Description changed — updating...")

    await save_page_info(conn, url, current_heading, current_description)

    # --- always extract dynamic sections ---
    recommended_articles = extract_recommended_article_cards(soup)
    you_may_also_like_articles = extract_you_may_also_like_articles(soup)

    # --- extract membership articles from you_may_also_like ---
    membership_articles = extract_membership_articles(soup)
    if membership_articles:
        print(f"Found {len(membership_articles)} membership/offer article(s).")

    # --- extract event cards from main page ---
    event_cards = extract_event_cards(soup)
    if event_cards:
        print(f"Found {len(event_cards)} event card(s) on main page.")

    # --- extract recurring sections ---
    conditions_article = find_article_by_category(soup, "Conditions and Treatments")
    legal_articles = extract_legal_article_cards(soup)
    trending_health_articles = extract_trending_health_articles(soup)
    recalls_articles = extract_recalls_articles(soup)

    if first_run:
        print("First run detected — fetching all sections...")
        new_conditions = [conditions_article] if conditions_article else []
        new_legal = legal_articles
        new_trending = trending_health_articles
        new_recalls = recalls_articles
    else:
        print("Checking for new articles in recurring sections...")
        new_conditions = get_new_articles(
            [conditions_article] if conditions_article else [], fetched_links
        )
        new_legal = get_new_articles(legal_articles, fetched_links)
        new_trending = get_new_articles(trending_health_articles, fetched_links)
        new_recalls = get_new_articles(recalls_articles, fetched_links)

        if not any([new_conditions, new_legal, new_trending, new_recalls]):
            print("No new articles found in recurring sections.")
        else:
            print(
                f"Found new articles — conditions: {len(new_conditions)}, "
                f"legal: {len(new_legal)}, trending: {len(new_trending)}, "
                f"recalls: {len(new_recalls)}"
            )

    # --- collect all articles into one flat list for parallel fetching ---
    # Events are handled separately below — excluded from article body fetching.
    all_sections = [
        ("conditions_and_treatments",  new_conditions),
        ("recommended_articles",        recommended_articles),
        ("legal_articles",              new_legal),
        ("trending_health_articles",    new_trending),
        ("recalls_articles",            new_recalls),
        ("you_may_also_like_articles",  you_may_also_like_articles),
        ("memberships_and_events",      membership_articles),
    ]

    # Deduplicate articles by link before fetching bodies
    seen_links = set()
    flat_articles = []
    for _, group in all_sections:
        for a in group:
            if a["link"] not in seen_links:
                seen_links.add(a["link"])
                flat_articles.append(a)

    # --- open browser for parallel article body fetching ---
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        results = await fetch_all_articles(browser, flat_articles, base_url, max_concurrent=10)
        await browser.close()

    # --- map results back by link ---
    result_map = {a["link"]: a for a in results}

    def enrich(articles):
        return [result_map.get(a["link"], {**a, "body": "N/A"}) for a in articles]

    # --- save all article sections to database ---
    for section, articles in all_sections:
        enriched = enrich(articles)
        await save_articles(conn, section, enriched)

    # --- scrape event detail pages, summarize with Groq, and save ---
    if event_cards:
        print("Scraping event detail pages...")
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            enriched_events = await fetch_all_event_details(
                browser, event_cards, base_url, max_concurrent=5
            )
            await browser.close()

        print("Summarizing events with Groq...")
        now = datetime.now()

        for event in enriched_events:
            title = event.get("title", "N/A")
            print(f"  Summarizing: {title}")

            summary = summarize_event(
                title            = title,
                category         = event.get("category"),
                date             = event.get("date"),
                time             = event.get("time"),
                location         = event.get("location"),
                full_description = event.get("full_description"),
            )

            event["summary"] = summary

            if summary:
                print(f"  [OK] {summary[:80]}...")
            else:
                print(f"  [SKIP] No summary generated.")

            await save_event(conn, event, now)

        print(f"Saved {len(enriched_events)} event(s) with summaries.")
    else:
        print("No event cards found on this page.")

    await conn.close()
    print(f"Done. Data saved to PostgreSQL database '{DB_CONFIG['database']}'")


asyncio.run(main())