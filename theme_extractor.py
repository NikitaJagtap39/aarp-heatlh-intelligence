#theme_extractor.py

import asyncio
import os
import json
from datetime import datetime
from dotenv import load_dotenv
import asyncpg
from groq import Groq

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT")),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

client = Groq(api_key=os.getenv("GROQ_API_KEY"))


async def get_db_connection():
    return await asyncpg.connect(**DB_CONFIG)


async def setup_themes_table(conn):
    # Create table if it doesn't exist
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS article_themes (
            id SERIAL PRIMARY KEY,
            article_id INTEGER REFERENCES articles(id),
            link TEXT UNIQUE,
            summary TEXT,
            proposed_theme TEXT,
            key_topics TEXT[],
            sentiment TEXT,
            analyzed_at TIMESTAMP
        )
    """)

    # Migrate: add new columns if they don't exist yet
    for col, col_type in [
        ("core_premise", "TEXT"),
        ("sub_themes",   "TEXT[]"),
    ]:
        await conn.execute(f"""
            ALTER TABLE article_themes
            ADD COLUMN IF NOT EXISTS {col} {col_type}
        """)


async def get_unanalyzed_articles(conn):
    rows = await conn.fetch("""
        SELECT a.id, a.link, a.title, a.category, a.section, a.body
        FROM articles a
        LEFT JOIN article_themes t ON a.link = t.link
        WHERE t.link IS NULL
        AND a.body != 'N/A'
        AND a.body NOT LIKE 'Failed%'
    """)
    return rows


def extract_themes(title, category, section, body):
    prompt = f"""
You are analyzing a health article from AARP. Extract structured insights from it.

Title: {title}
Category: {category}
Section: {section}
Article Body:
{body[:3000]}

Return ONLY a JSON object with exactly these fields, no other text, no markdown:
{{
    "summary": "One clear sentence summarizing what this article covers.",
    "proposed_theme": "A meaningful insight or takeaway written as a full sentence, capturing the deeper message rather than just describing the content.",
    "core_premise": "The overarching message of this article — what is the single most important idea it is trying to communicate? Write as one strong, direct sentence.",
    "sub_themes": [
        "Sub-theme 1: a specific supporting topic that reinforces the core premise",
        "Sub-theme 2: another supporting topic",
        "Sub-theme 3: a third supporting topic"
    ],
    "key_topics": ["topic1", "topic2", "topic3", "topic4", "topic5"],
    "sentiment": "informative or warning or positive or negative"
}}
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {
                "role": "system",
                "content": "You are a precise JSON extractor. Always return valid JSON only, no markdown, no extra text."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.1,
        max_tokens=1200,
    )

    response_text = response.choices[0].message.content.strip()

    # Strip markdown fences if present
    if response_text.startswith("```"):
        response_text = response_text.split("```")[1]
        if response_text.startswith("json"):
            response_text = response_text[4:]

    return json.loads(response_text)


async def save_themes(conn, article_id, link, themes_data):
    await conn.execute("""
        INSERT INTO article_themes (
            article_id, link, summary, proposed_theme,
            core_premise, sub_themes, key_topics,
            sentiment, analyzed_at
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        ON CONFLICT (link) DO UPDATE
        SET summary        = $3,
            proposed_theme = $4,
            core_premise   = $5,
            sub_themes     = $6,
            key_topics     = $7,
            sentiment      = $8,
            analyzed_at    = $9
    """,
        article_id,
        link,
        themes_data.get("summary"),
        themes_data.get("proposed_theme"),
        themes_data.get("core_premise"),
        themes_data.get("sub_themes", []),
        themes_data.get("key_topics", []),
        themes_data.get("sentiment"),
        datetime.now()
    )


async def main():
    conn = await get_db_connection()
    await setup_themes_table(conn)

    articles = await get_unanalyzed_articles(conn)

    if not articles:
        print("No new articles to analyze.")
        await conn.close()
        return

    print(f"Analyzing {len(articles)} articles...")

    success = 0
    failed = 0

    for article in articles:
        try:
            print(f"Analyzing: {article['title']}")

            themes_data = extract_themes(
                article["title"],
                article["category"],
                article["section"],
                article["body"],
            )

            await save_themes(conn, article["id"], article["link"], themes_data)
            success += 1
            print(f"  [OK] Core premise: {themes_data.get('core_premise', '')[:80]}...")

        except Exception as e:
            print(f"  [FAILED]: {e}")
            failed += 1

        # Small delay to respect Groq rate limits
        await asyncio.sleep(1)

    await conn.close()
    print(f"\nDone. {success} analyzed, {failed} failed.")


asyncio.run(main())