"""
topic_modeler.py
Reads core_premise + proposed_theme from article_themes, clusters them
into topic groups via Groq, and saves results to the article_topics table.
"""

import asyncio
import sys
import asyncpg
import os
import json
import re
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

# Windows CP1252 fix -- force stdout to UTF-8
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT")),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
BATCH_SIZE = 60  # articles per Groq call


# ── DB helpers ────────────────────────────────────────────────────────────────

async def ensure_table(conn):
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS article_topics (
            id              SERIAL PRIMARY KEY,
            topic_label     TEXT NOT NULL,
            topic_summary   TEXT,
            article_links   TEXT[],
            article_titles  TEXT[],
            article_count   INTEGER DEFAULT 0,
            created_at      TIMESTAMP DEFAULT NOW()
        )
    """)


async def fetch_articles(conn):
    rows = await conn.fetch("""
        SELECT a.link, a.title, t.core_premise, t.proposed_theme
        FROM articles a
        JOIN article_themes t ON a.link = t.link
        WHERE t.core_premise IS NOT NULL OR t.proposed_theme IS NOT NULL
        ORDER BY a.first_seen DESC
    """)
    return [dict(r) for r in rows]


async def save_clusters(conn, clusters):
    await conn.execute("DELETE FROM article_topics")
    for cluster in clusters:
        await conn.execute("""
            INSERT INTO article_topics
                (topic_label, topic_summary, article_links, article_titles, article_count)
            VALUES ($1, $2, $3, $4, $5)
        """,
            cluster["topic_label"],
            cluster.get("topic_summary", ""),
            cluster.get("article_links", []),
            cluster.get("article_titles", []),
            len(cluster.get("article_links", [])),
        )


# ── Groq clustering ───────────────────────────────────────────────────────────

def build_prompt(articles):
    lines = []
    for i, a in enumerate(articles):
        premise = a.get("core_premise") or a.get("proposed_theme") or ""
        lines.append(f'{i}|{a["link"]}|{a["title"]}|{premise[:200]}')

    articles_text = "\n".join(lines)

    return f"""You are a health content analyst. Below is a list of health articles, each on its own line.
Format: index|link|title|core_premise

{articles_text}

Group these articles into 6–14 thematic clusters based on their core premise and title.
Each cluster should represent a meaningful health topic (e.g. "Heart Disease & Cardiovascular Health", "Mental Health & Aging", "Medicare & Insurance", "Cancer Screening", etc.).

Respond ONLY with a valid JSON array. No markdown, no explanation, no code fences.
Each element must have exactly these keys:
- "topic_label": short descriptive name (3–6 words)
- "topic_summary": 1–2 sentence description of what unites these articles
- "article_links": array of article link strings that belong to this cluster
- "article_titles": array of corresponding article titles (same order as article_links)

Every article must appear in exactly one cluster. Do not drop any articles.
"""


def call_groq(prompt):
    client = Groq(api_key=GROQ_API_KEY)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=8000,
    )
    return response.choices[0].message.content.strip()


def parse_clusters(raw_json: str):
    # Strip any accidental markdown fences
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw_json.strip())
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def run_clustering(articles):
    """
    Split articles into batches, cluster each batch, then merge clusters
    that share the same topic_label across batches.
    """
    all_clusters: dict[str, dict] = {}

    for start in range(0, len(articles), BATCH_SIZE):
        batch = articles[start: start + BATCH_SIZE]
        print(f"  -> Clustering articles {start}-{start + len(batch) - 1} ...")
        prompt = build_prompt(batch)
        raw = call_groq(prompt)
        try:
            batch_clusters = parse_clusters(raw)
        except json.JSONDecodeError as e:
            print(f"  [ERROR] JSON parse error on batch {start}: {e}")
            print("  Raw response snippet:", raw[:400])
            continue

        for cluster in batch_clusters:
            label = cluster["topic_label"]
            if label in all_clusters:
                all_clusters[label]["article_links"].extend(cluster.get("article_links", []))
                all_clusters[label]["article_titles"].extend(cluster.get("article_titles", []))
            else:
                all_clusters[label] = {
                    "topic_label": label,
                    "topic_summary": cluster.get("topic_summary", ""),
                    "article_links": list(cluster.get("article_links", [])),
                    "article_titles": list(cluster.get("article_titles", [])),
                }

    return list(all_clusters.values())


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    print("Connecting to database ...")
    conn = await asyncpg.connect(**DB_CONFIG)

    try:
        await ensure_table(conn)
        articles = await fetch_articles(conn)
        print(f"  {len(articles)} articles with themes found.")

        if not articles:
            print("Nothing to cluster. Run the theme extractor first.")
            return

        print("Sending to Groq for clustering ...")
        clusters = run_clustering(articles)
        print(f"  {len(clusters)} topic clusters identified.")

        print("Saving clusters to database ...")
        await save_clusters(conn, clusters)
        print("Done!")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())